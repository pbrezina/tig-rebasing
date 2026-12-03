import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tig_rebasing.errors import HistoryError
from tig_rebasing.sessions import (
    Process,
    cleanup_sessions,
    live_session,
    process,
    runtime_root,
    session_dir,
)
from tig_rebasing.storage import write_json


def test_current_process_has_stable_identity() -> None:
    identity = process(os.getpid())
    assert identity is not None
    assert identity.pid == os.getpid()
    assert identity == process(os.getpid())


def test_pid_reuse_does_not_reuse_selection(tmp_path: Path) -> None:
    identity = process(os.getpid())
    assert identity is not None
    write_json(tmp_path / "owner.json", {"pid": identity.pid, "key": "a different start"})
    assert not live_session(tmp_path)


def test_native_sessions_are_process_scoped(repo: Path) -> None:
    first = Process(os.getpid(), 1, "111", "00000000-0000-0000-0000-000000000000")
    second = Process(os.getpid(), 1, "222", first.boot)

    with patch("tig_rebasing.sessions.owning_tig", return_value=first):
        a = session_dir()

    with patch("tig_rebasing.sessions.owning_tig", return_value=second):
        b = session_dir()

    assert a != b
    assert b.stat().st_mode & 0o777 == 0o700


def test_cleanup_does_not_touch_unrecognized_directories(repo: Path) -> None:
    root = runtime_root()
    unrelated = root / "user-work"
    unrelated.mkdir()
    (unrelated / "important").write_text("keep")
    cleanup_sessions(root, keep=root / "unused")
    assert (unrelated / "important").read_text() == "keep"


def test_runtime_symlink_is_refused(repo: Path, tmp_path: Path) -> None:
    (tmp_path / "runtime/tig-rebasing").symlink_to(repo, target_is_directory=True)

    with pytest.raises(HistoryError, match="private"):
        runtime_root()
