"""Real-worktree conflict, edit-stop, and after-exit recovery regressions."""

import json
from pathlib import Path

import pytest

from tests.tui import Tig, environment
from tig_rebasing.git import commit_id, output


def start_conflict(
    repo: Path,
    root: Path,
    *,
    other_branch: bool = False,
    existing: Path | None = None,
    squash: bool = False,
) -> tuple[Tig, Path, dict]:
    (repo / "B").write_text("dependent edit\n")
    output("add", "B")
    output("commit", "-m", "dependent")
    tip = commit_id("topic")
    target = commit_id("topic~5" if squash else "topic~4")

    if existing is not None:
        output("checkout", "untouched")
        output("worktree", "add", existing, "topic")
    elif other_branch:
        output("checkout", "-b", "current")
        (repo / "D").write_text("original checkout edits\n")

    env = environment(root)

    if squash:
        editor = root / "editor.py"
        editor.write_text(
            "from pathlib import Path\nimport sys\n"
            "Path(sys.argv[1]).write_text('Recovered squash message\\n')\n"
        )
        import shlex
        import sys

        env["GIT_EDITOR"] = shlex.join([sys.executable, str(editor)])

    tig = Tig(repo, root, env=env)
    tig.goto(tip)
    tig.child.send("S" if squash else "M")
    tig.snapshot()
    tig.goto(target)
    tig.child.send("\r")
    tig.child.expect("REBASE PAUSED")
    tig.child.expect(r"\[c\] Continue")
    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
    return tig, Path(record["checkout"]), record


def abort(tig: Tig) -> None:
    tig.child.send("a")
    tig.child.expect("Abort rebase and discard resolution changes")
    tig.child.send("y")
    tig.snapshot()


@pytest.mark.parametrize("stage_all", [False, True])
def test_resolve_then_continue(repo: Path, tmp_path: Path, stage_all: bool) -> None:
    tig, owner, record = start_conflict(repo, tmp_path)

    try:
        assert owner == repo
        (owner / "B").write_text("B\n")

        if stage_all:
            (owner / "new-file").write_text("resolved and added\n")
            tig.child.send("s")
        else:
            tig.child.send("c")
            tig.child.expect("Unmerged files remain")
            tig.child.expect(r"\[c\] Continue")
            assert (repo / ".git/rebase-merge").is_dir()
            output("add", "B", cwd=owner)
            tig.child.send("c")

        tig.snapshot()
        assert not (repo / ".git/rebase-merge").exists()
        assert output("symbolic-ref", "--short", "HEAD") == "topic"
        assert output("status", "--porcelain") == ""
        assert commit_id("untouched") != commit_id("topic")

        if stage_all:
            assert output("show", "topic:new-file") == "resolved and added"

        assert not Path(record["operation"]).exists()
        tig.quit()
    finally:
        tig.close()


def test_conflicts_repeat_until_all_are_resolved(repo: Path, tmp_path: Path) -> None:
    tig, owner, _ = start_conflict(repo, tmp_path)

    try:
        for number in range(2):
            (owner / "B").write_text("chosen resolution\n")
            tig.child.send("s")

            if number == 0:
                tig.child.expect("REBASE PAUSED")
                tig.child.expect(r"\[c\] Continue")
                assert output("ls-files", "-u")

        tig.snapshot()
        assert output("show", "topic:B") == "chosen resolution"
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("existing_worktree", [False, True])
def test_other_branch_worktree_is_retained(
    repo: Path, tmp_path: Path, existing_worktree: bool
) -> None:
    existing = tmp_path / "existing-worktree" if existing_worktree else None
    tig, owner, record = start_conflict(repo, tmp_path, other_branch=True, existing=existing)

    try:
        assert owner != repo

        if existing is not None:
            assert owner == existing
        else:
            assert (repo / "D").read_text() == "original checkout edits\n"

        git_dir = Path(output("rev-parse", "--absolute-git-dir", cwd=owner))
        assert (git_dir / "rebase-merge/head-name").read_text().strip() == record["ref"]
        abort(tig)
        assert owner.is_dir()
        assert output("symbolic-ref", "--short", "HEAD", cwd=owner) == "topic"
        assert output("symbolic-ref", "--short", "HEAD") == (
            "untouched" if existing is not None else "current"
        )
        assert output("worktree", "list", "--porcelain").count("worktree ") == 2
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("squash", [False, True])
def test_closing_tig_retains_resolution_and_planned_message(
    repo: Path, tmp_path: Path, squash: bool
) -> None:
    tig, owner, record = start_conflict(repo, tmp_path, other_branch=True, squash=squash)
    (owner / "B").write_text("human work must survive\n")
    tig.close()
    git_dir = Path(output("rev-parse", "--absolute-git-dir", cwd=owner))
    assert (git_dir / "rebase-merge").is_dir()
    assert (Path(record["operation"]) / "todo").is_file()
    assert (owner / "B").read_text() == "human work must survive\n"

    if squash:
        assert (Path(record["operation"]) / "message").read_text() == "Recovered squash message\n"
        (owner / "B").write_text("B\n")
        output("add", "B", cwd=owner)
        output("rebase", "--continue", cwd=owner)
        assert "Recovered squash message" in output("log", "--format=%s", "topic")
    else:
        output("rebase", "--abort", cwd=owner)

    assert output("symbolic-ref", "--short", "HEAD", cwd=owner) == "topic"
    assert (repo / "D").read_text() == "original checkout edits\n"


def test_edit_resolution_shell_can_amend(repo: Path, tmp_path: Path) -> None:
    env = environment(tmp_path)
    env["SHELL"] = "/bin/sh"
    tig = Tig(repo, tmp_path, args=[], env=env)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("E")
        tig.child.expect("REBASE PAUSED")
        tig.child.expect(r"\[c\] Continue")
        tig.child.send("r")
        tig.child.expect("Exit this shell to return")
        tig.child.send("printf 'from shell\\n' > shell-file\n")
        tig.child.send("git add shell-file && git commit --amend --no-edit\n")
        tig.child.expect("shell-file")
        tig.child.send("exit\n")
        tig.child.expect("REBASE PAUSED")
        tig.child.expect(r"\[c\] Continue")
        tig.child.send("c")
        tig.snapshot()
        assert output("show", "topic~1:shell-file") == "from shell"
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


def test_paused_help_is_contextual(repo: Path, tmp_path: Path) -> None:
    tig, _, _ = start_conflict(repo, tmp_path)

    try:
        tig.child.send("\x1bOP")
        tig.child.expect("Shortcuts")
        tig.child.expect(r"Continue \(git rebase --continue\)")
        tig.child.expect("git add -A")
        tig.child.send("q")
        tig.child.expect(r"\[c\] Continue")
        abort(tig)
        tig.quit()
    finally:
        tig.close()
