from pathlib import Path

import pytest

from tig_rebasing.cli import main
from tig_rebasing.commands.select import select
from tig_rebasing.git import commit_id, output


def test_badges_do_not_create_refs(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd
) -> None:
    session = tmp_path / "session"
    session.mkdir()
    monkeypatch.setenv("TIG_REBASING_SESSION", str(session))
    before = output("show-ref")
    select(session, "fixup", commit_id("topic~1"), "topic")
    assert main(["refs"]) == 0
    assert "\t[FIXUP]" in capfd.readouterr().out
    assert output("show-ref") == before

    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.setenv("TIG_REBASING_SESSION", str(other))
    assert main(["refs"]) == 0
    assert "[FIXUP]" not in capfd.readouterr().out
