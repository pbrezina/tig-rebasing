from pathlib import Path

import pytest

from tig_rebasing.cli import main


def test_bootstrap_prepares_private_scripts(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = tmp_path / "session"
    session.mkdir()
    monkeypatch.setenv("TIG_REBASING_SESSION", str(session))
    assert main(["bootstrap", "select", "HEAD", "topic", "main", "--mode", "fixup"]) == 0
    assert (session / "fixup-main.tig").is_file()
    text = (repo / ".git/tig-rebasing-bootstrap.tigrc").read_text()
    assert str(session / "options") in text
    assert "select fixup" in text
