from pathlib import Path

import pytest

from tests.test_planning import selection
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output
from tig_rebasing.worktrees import branch_worktree, check_worktree, operation_worktree


def test_current_checkout_is_reused(repo: Path) -> None:
    assert operation_worktree(selection()) == repo


def test_existing_linked_checkout_is_reused(repo: Path, tmp_path: Path) -> None:
    output("checkout", "untouched")
    other = tmp_path / "existing worktree"
    output("worktree", "add", other, "topic")
    assert branch_worktree("refs/heads/topic") == other
    assert output("symbolic-ref", "--short", "HEAD") == "untouched"


@pytest.mark.parametrize("detached", [False, True])
@pytest.mark.parametrize("locked", [False, True])
def test_missing_unrelated_checkout_is_ignored(repo: Path, tmp_path: Path, detached: bool, locked: bool) -> None:
    other = tmp_path / "missing worktree\nwith newline"
    output("worktree", "add", *(["--detach"] if detached else []), other, "untouched")

    if locked:
        output("worktree", "lock", other)

    moved = other.rename(tmp_path / "moved worktree")
    registrations = output("worktree", "list", "--porcelain", "-z")
    refs = output("show-ref")

    assert branch_worktree("refs/heads/topic") == repo
    assert output("worktree", "list", "--porcelain", "-z") == registrations
    assert output("show-ref") == refs
    assert (moved / "D").read_text() == "D\n"
    assert not other.exists()


@pytest.mark.parametrize("locked", [False, True])
def test_missing_branch_checkout_is_refused(repo: Path, tmp_path: Path, locked: bool) -> None:
    state = selection()
    output("checkout", "untouched")
    other = tmp_path / "missing worktree"
    output("worktree", "add", other, "topic")

    if locked:
        output("worktree", "lock", other)

    moved = other.rename(tmp_path / "moved worktree")
    registrations = output("worktree", "list", "--porcelain", "-z")
    refs = output("show-ref")

    with pytest.raises(HistoryError, match="registered worktree is missing") as error:
        operation_worktree(state)

    assert str(other) in str(error.value)
    assert output("worktree", "list", "--porcelain", "-z") == registrations
    assert output("show-ref") == refs
    assert (moved / "D").read_text() == "D\n"
    assert not (tmp_path / "data").exists()


def test_new_checkout_preserves_unrelated_dirty_tree(repo: Path) -> None:
    state = selection()
    tip = commit_id("topic")
    output("checkout", "-b", "current")
    (repo / "D").write_text("user edits\n")
    owner = operation_worktree(state)
    assert owner != repo
    assert owner.is_dir()
    assert output("symbolic-ref", "--short", "HEAD", cwd=owner) == "topic"
    assert output("symbolic-ref", "--short", "HEAD") == "current"
    assert commit_id("current") == tip
    assert (repo / "D").read_text() == "user edits\n"


@pytest.mark.parametrize("name", ["D", "untracked"])
def test_dirty_checkout_is_refused(repo: Path, name: str) -> None:
    (repo / name).write_text("keep this")

    with pytest.raises(HistoryError, match="must be clean"):
        check_worktree(repo)

    assert (repo / name).read_text() == "keep this"
