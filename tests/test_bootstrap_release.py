from pathlib import Path

import pytest

from tig_rebasing.cli import main
from tig_rebasing.handoff import acquire


def test_tig_can_acknowledge_configuration_loading(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TIG_REBASING_SESSION", str(tmp_path))
    acquire(repo / ".git", tmp_path)
    assert main(["bootstrap-release"]) == 0
    assert not (repo / ".git/tig-rebasing-bootstrap.lock").is_symlink()
