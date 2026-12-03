from pathlib import Path

import pytest

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import ancestor, commit_id, git, local_branch, repository, worktree_env
from tig_rebasing.storage import operation_lock, write_json


def test_repository_and_branch(repo: Path) -> None:
    assert repository() == str(repo / ".git")
    assert local_branch("topic") == "refs/heads/topic"
    assert ancestor(commit_id("topic~2"), commit_id("topic"))


def test_revision_cannot_be_an_option(repo: Path) -> None:
    with pytest.raises(HistoryError):
        commit_id("--help")


def test_detached_commit_is_not_a_branch(repo: Path) -> None:
    with pytest.raises(HistoryError, match="single local branch"):
        local_branch(commit_id("HEAD"))


def test_explicit_checkout_discards_repository_overrides(repo: Path) -> None:
    result = git("rev-parse", "--absolute-git-dir", cwd=repo, env={"GIT_DIR": "/nonexistent"})
    assert result.stdout.strip() == str(repo / ".git")
    assert "GIT_DIR" not in worktree_env({"GIT_DIR": "/wrong"})


def test_writes_are_private_and_complete(tmp_path: Path) -> None:
    path = tmp_path / "record.json"
    write_json(path, {"status": "paused"})
    assert path.stat().st_mode & 0o777 == 0o600
    assert '"paused"' in path.read_text()
    assert list(tmp_path.iterdir()) == [path]


def test_repository_lock_is_exclusive(repo: Path) -> None:
    with (
        operation_lock(repo / ".git"),
        pytest.raises(HistoryError, match="Another Tig"),
        operation_lock(repo / ".git"),
    ):
        pytest.fail("The second operation acquired the lock")
