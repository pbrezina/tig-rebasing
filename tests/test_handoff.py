from pathlib import Path

import pytest

from tig_rebasing.errors import HistoryError
from tig_rebasing.handoff import acquire, release


def test_lease_can_be_retried_and_released(repo: Path, tmp_path: Path) -> None:
    acquire(repo / ".git", tmp_path)
    acquire(repo / ".git", tmp_path)
    release(repo / ".git", tmp_path)
    assert not (repo / ".git/tig-rebasing-bootstrap.lock").is_symlink()


def test_dead_session_does_not_block_initialization(repo: Path, tmp_path: Path) -> None:
    lock = repo / ".git/tig-rebasing-bootstrap.lock"
    lock.symlink_to(tmp_path / "dead-session")
    acquire(repo / ".git", tmp_path)
    assert lock.readlink() == tmp_path


def test_unexpected_file_is_not_overwritten(repo: Path, tmp_path: Path) -> None:
    lock = repo / ".git/tig-rebasing-bootstrap.lock"
    lock.write_text("user data")

    with pytest.raises(HistoryError, match="Not overwriting"):
        acquire(repo / ".git", tmp_path)

    assert lock.read_text() == "user data"
