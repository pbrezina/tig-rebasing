"""Route rewrites to real checkouts without switching the caller's branch."""

import hashlib
import os
import re
from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import git, output
from tig_rebasing.models import Selection


def git_path(owner: Path, name: str) -> Path:
    return Path(output("rev-parse", "--path-format=absolute", "--git-path", name, cwd=owner))


def rebase_directory(owner: Path) -> Path | None:
    for name in ("rebase-merge", "rebase-apply"):
        path = git_path(owner, name)

        if path.is_dir():
            return path

    return None


def check_worktree(path: Path) -> None:
    for name in (
        "rebase-merge",
        "rebase-apply",
        "sequencer",
        "MERGE_HEAD",
        "CHERRY_PICK_HEAD",
        "REVERT_HEAD",
        "BISECT_LOG",
    ):
        if git_path(path, name).exists():
            raise HistoryError("Finish or abort the worktree's existing Git operation first.")

    if output("status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none", cwd=path):
        raise HistoryError("The branch's worktree must be clean (including untracked files).")


def branch_worktree(ref: str) -> Path | None:
    owner = None

    for record in output("worktree", "list", "--porcelain", "-z").split("\0\0"):
        fields = record.split("\0")

        if not fields[0].startswith("worktree "):
            continue

        path = Path(fields[0].removeprefix("worktree "))

        try:
            symbolic = git("symbolic-ref", "-q", "HEAD", cwd=path, check=False)
        except FileNotFoundError as error:
            if error.filename != path:
                raise

            if f"branch {ref}" in fields:
                raise HistoryError(
                    f"The branch's registered worktree is missing: {path}. "
                    "Restore it or repair its Git worktree registration before retrying."
                ) from error

            continue

        if symbolic.stdout.rstrip("\n") == ref:
            check_worktree(path)
            owner = path
            continue

        # Rebase detaches HEAD, but the worktree still owns the named branch.
        for name in ("rebase-merge/head-name", "rebase-apply/head-name"):
            file = git_path(path, name)

            if file.is_file() and file.read_text().strip() == ref:
                raise HistoryError(
                    f"The branch is already being rebased in {path}; use git rebase --continue or --abort there."
                )

    return owner


def operation_worktree(state: Selection) -> Path:
    owner = branch_worktree(state["ref"])

    if owner is not None:
        return owner

    common = Path(state["repository"])
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    root = Path(os.environ.get("TIG_REBASING_WORKTREE_ROOT") or data / "tig/worktrees")
    repo_name = _slug(common.parent.name, "repository")
    branch = state["ref"].removeprefix("refs/heads/")
    repo_id = hashlib.sha256(str(common).encode()).hexdigest()[:8]
    branch_id = hashlib.sha256(state["ref"].encode()).hexdigest()[:8]
    owner = root / f"{repo_name}-{repo_id}" / f"{_slug(branch, 'branch')}-{branch_id}"
    owner.parent.mkdir(parents=True, exist_ok=True)

    if owner.exists():
        raise HistoryError(f"Worktree destination already exists; not overwriting: {owner}")

    git("-c", "core.hooksPath=/dev/null", "worktree", "add", "--", owner, branch)

    if output("symbolic-ref", "-q", "HEAD", cwd=owner) != state["ref"]:
        raise HistoryError(f"New worktree did not check out {branch}; inspect {owner}.")

    return owner


def _slug(value: str, fallback: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip(".-")[:64] or fallback


def conflicting_files(owner: Path) -> list[str]:
    fields = output("status", "--porcelain=v1", "-z", cwd=owner).split("\0")
    files = []
    index = 0

    while index < len(fields):
        field = fields[index]
        code = field[:2]

        if code in ("DD", "AU", "UD", "UA", "DU", "AA", "UU"):
            files.append(f"{code}  {field[3:]}")

        index += 2 if "R" in code or "C" in code else 1

    return files
