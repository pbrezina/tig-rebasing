from tig_rebasing.cli import main


def test_shell_command_exposes_checkout_argument(capsys) -> None:
    # Help must not require a repository, Tig process, or controlling terminal.
    try:
        main(["shell", "--help"])
    except SystemExit as result:
        assert result.code == 0

    assert "checkout" in capsys.readouterr().out
