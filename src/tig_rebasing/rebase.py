"""Native rebase execution that never implicitly aborts a user's work."""

import contextlib
import datetime
import shlex
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from tig_rebasing.errors import Cancelled, HistoryError
from tig_rebasing.git import commit_id, output, worktree_env
from tig_rebasing.models import Selection
from tig_rebasing.paths import helper_argv
from tig_rebasing.planning import RewritePlan, amend_command
from tig_rebasing.progress import run_with_progress
from tig_rebasing.storage import write_json
from tig_rebasing.worktrees import (
    check_worktree,
    conflicting_files,
    operation_worktree,
    rebase_directory,
)


class PauseInfo(TypedDict):
    checkout: str
    branch: str
    worktree: str


PauseResult = Literal["continue", "aborted", "finished"]
PauseHandler = Callable[[PauseInfo, str], PauseResult]

REBASE_PREFIX = (
    "git",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "rebase.updateRefs=false",
    "-c",
    "notes.rewrite.rebase=false",
    "-c",
    "notes.rewrite.amend=false",
)


def rewrite(
    session: Path,
    state: Selection,
    plan: RewritePlan,
    *,
    owner: Path | None = None,
    pause_handler: PauseHandler | None = None,
) -> tuple[str, str]:
    """Keep todos/messages in Git's directory so native Git can resume later."""
    owner = owner if owner is not None else operation_worktree(state)
    check_worktree(owner)

    if (
        output("symbolic-ref", "-q", "HEAD", cwd=owner) != state["ref"]
        or commit_id(state["ref"]) != state["tip"]
    ):
        raise HistoryError("The branch changed before rebase; select again.")

    git_dir = Path(output("rev-parse", "--absolute-git-dir", cwd=owner))
    operation = Path(tempfile.mkdtemp(prefix="tig-rebasing-operation-", dir=git_dir))
    lines = list(plan.lines)
    message = session / "message"

    if message.exists():
        (operation / "message").write_bytes(message.read_bytes())
        lines = [
            amend_command(operation / "message") if line == amend_command(message) else line
            for line in lines
        ]

    (operation / "todo").write_text("\n".join(lines) + "\n")
    record: dict[str, object] = {
        **state,
        "checkout": str(owner),
        "operation": str(operation),
        "base": plan.base,
        "status": "running",
    }
    journal = Path(state["repository"]) / "tig-rebasing-last.json"

    def save_record() -> None:
        write_json(operation / "operation.json", record)
        write_json(journal, record)

    save_record()
    env = worktree_env()
    env.update(
        GIT_SEQUENCE_EDITOR=shlex.join([*helper_argv(), "sequence", str(operation / "todo")]),
        GIT_EDITOR="true",
        LC_ALL="C",
        GIT_REFLOG_ACTION=f"tig: {state['mode']}",
    )
    command = [
        *REBASE_PREFIX,
        "rebase",
        "-i",
        "--no-autosquash",
        "--no-rebase-merges",
        "--no-autostash",
        "--no-update-refs",
        "--no-fork-point",
        "--reapply-cherry-picks",
        "--empty=keep",
        "--keep-empty",
        "--force-rebase",
        *(["--onto", plan.base, plan.base] if plan.base else ["--root"]),
    ]
    info: PauseInfo = {
        "checkout": str(owner),
        "branch": state["ref"].removeprefix("refs/heads/"),
        "worktree": "main" if git_dir == Path(state["repository"]) else git_dir.name,
    }
    log = bytearray()

    try:
        while True:
            label = (
                "Rebase in progress: updating commit message"
                if state["mode"] == "reword"
                else "Rebase in progress"
            )
            status, part = run_with_progress(command, cwd=owner, env=env, label=label)
            log.extend(part)
            (session / "rebase.log").write_bytes(log)
            (operation / "rebase.log").write_bytes(log)
            directory = rebase_directory(owner)

            if directory is None:
                if status:
                    raise HistoryError(
                        f"Rebase failed; inspect {owner}.\n" + part.decode(errors="replace")
                    )

                break

            head_name = directory / "head-name"

            if not head_name.exists() or head_name.read_text().strip() != state["ref"]:
                raise HistoryError(f"The active rebase changed; inspect {owner}.")

            record["status"] = "paused"
            save_record()
            error = " ".join(part.decode(errors="replace").strip().splitlines()[-3:])

            while rebase_directory(owner) is not None:
                try:
                    if pause_handler is None:
                        from tig_rebasing.paused import pause

                        outcome = pause(info, error if status else "")
                    else:
                        outcome = pause_handler(info, error if status else "")
                except (OSError, EOFError) as cause:
                    raise HistoryError(
                        f"Rebase paused in {owner}; use git rebase --continue or --abort there."
                    ) from cause

                if outcome == "aborted":
                    record["status"] = "aborted"
                    save_record()
                    raise Cancelled("Rebase aborted; branch restored")

                if outcome == "finished":
                    if commit_id(state["ref"]) == state["tip"]:
                        record["status"] = "finished"
                        save_record()
                        raise Cancelled(
                            "Rebase finished outside the controls; branch tip unchanged"
                        )

                    break

                if conflicting_files(owner):
                    error = (
                        "Unmerged files remain. Resolve and stage them, "
                        "or use Add-all after editing."
                    )
                    status = 1
                    continue

                break

            if rebase_directory(owner) is None:
                break

            command = [*REBASE_PREFIX, "rebase", "--continue"]

        if output("symbolic-ref", "-q", "HEAD", cwd=owner) != state["ref"]:
            raise HistoryError(f"Checkout changed during rebase; inspect {owner}.")

        new_tip = commit_id(state["ref"])
        record.update(
            status="completed",
            new_tip=new_tip,
            time=datetime.datetime.now(datetime.UTC).isoformat(),
        )
        save_record()
        revision = f"{plan.base}..{new_tip}" if plan.base else new_tip
        rewritten = output("rev-list", "--reverse", revision, cwd=owner).splitlines()
        selected = rewritten[plan.target_index] if len(rewritten) == plan.count else new_tip
        return new_tip, selected
    finally:
        # Never remove a checkout, its index, resolution edits, or native state.
        active = rebase_directory(owner)

        if record["status"] in ("running", "paused"):
            record["status"] = "paused" if active else "failed"

            with contextlib.suppress(OSError):
                save_record()

        if active is None:
            for name in ("message", "todo", "operation.json", "rebase.log"):
                (operation / name).unlink(missing_ok=True)

            with contextlib.suppress(OSError):
                operation.rmdir()
