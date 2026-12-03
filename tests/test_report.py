from pathlib import Path

import pytest

from tig_rebasing.cli import main


def test_report_prints_the_action_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setenv("TIG_REBASING_SESSION", str(tmp_path))
    (tmp_path / "result").write_text("Fixup completed\n")
    assert main(["report"]) == 0
    assert capsys.readouterr().out == "Fixup completed\n"
