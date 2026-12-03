from tig_rebasing.cli import main


def test_help(capsys) -> None:
    assert main([]) == 0
    assert "tig-rebasing" in capsys.readouterr().out
