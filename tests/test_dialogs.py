import os
from unittest.mock import Mock, patch

import pytest

from tig_rebasing.dialogs import SHORTCUTS, confirm_inline, render_pause
from tig_rebasing.terminal import fit


def test_help_retains_grouped_indentation() -> None:
    assert "          Enter       Apply to target" in SHORTCUTS
    assert "          Enter / B   Place below target" in SHORTCUTS
    assert "          U           Place above target" in SHORTCUTS


def test_pause_screen_retains_highlighted_checkout_and_controls() -> None:
    terminal = Mock()
    info = {"checkout": "/checkout", "branch": "topic", "worktree": "main"}

    with patch("os.get_terminal_size", return_value=os.terminal_size((120, 36))):
        render_pause(terminal, info, ["UU  example.py"], False)

    text = terminal.write.call_args.args[0].decode()
    assert "\x1b[1;36mCheckout:   /checkout" in text
    assert "\x1b[31mUU  example.py" in text
    assert "[c] Continue   [s] Add-all + continue   [a] Abort" in text


@pytest.mark.parametrize("key", ["y", "n", "\r", "\n", "escape", "q"])
def test_inline_confirmation_uses_one_key_without_clearing_views(key: str) -> None:
    terminal = Mock()

    with (
        patch("tig_rebasing.dialogs.inline_terminal") as inline,
        patch("tig_rebasing.dialogs.os.get_terminal_size", return_value=os.terminal_size((80, 24))),
        patch("tig_rebasing.dialogs.select.select", return_value=([terminal], [], [])),
        patch("tig_rebasing.dialogs.read_key", return_value=key),
    ):
        inline.return_value.__enter__.return_value = terminal
        assert confirm_inline("Drop this commit?") == (key == "y")

    assert [call.args[0] for call in terminal.write.call_args_list] == [
        b"\x1b[24;1H\x1b[0m\x1b[2KDrop this commit? [y/N]",
        b"\x1b[0m\x1b[2K",
    ]


@pytest.mark.parametrize("columns", [1, 6, 12, 40, 80])
def test_inline_confirmation_sanitizes_and_clips_without_wrapping(columns: int) -> None:
    terminal = Mock()

    with (
        patch("tig_rebasing.dialogs.inline_terminal") as inline,
        patch("tig_rebasing.dialogs.os.get_terminal_size", return_value=os.terminal_size((columns, 24))),
        patch("tig_rebasing.dialogs.select.select", return_value=([terminal], [], [])),
        patch("tig_rebasing.dialogs.read_key", return_value="n"),
    ):
        inline.return_value.__enter__.return_value = terminal
        assert not confirm_inline("Drop \x1b[2J\ncommit " + "界" * 80)

    frame = terminal.write.call_args_list[0].args[0]
    line = frame.removeprefix(b"\x1b[24;1H\x1b[0m\x1b[2K").decode()
    assert "\x1b" not in line
    assert "\n" not in line
    assert fit(line, columns - 1) == line

    if columns >= 6:
        assert line.endswith("[y/N]")


def test_inline_confirmation_redraws_on_resize() -> None:
    terminal = Mock()

    with (
        patch("tig_rebasing.dialogs.inline_terminal") as inline,
        patch(
            "tig_rebasing.dialogs.os.get_terminal_size",
            side_effect=[os.terminal_size((120, 36)), os.terminal_size((40, 24))],
        ),
        patch("tig_rebasing.dialogs.select.select", side_effect=[([], [], []), ([terminal], [], [])]),
        patch("tig_rebasing.dialogs.read_key", return_value="n"),
    ):
        inline.return_value.__enter__.return_value = terminal
        assert not confirm_inline("Drop this commit?")

    frames = [call.args[0] for call in terminal.write.call_args_list]
    assert frames[0].startswith(b"\x1b[36;1H")
    assert frames[1].startswith(b"\x1b[24;1H")
    assert frames[2] == b"\x1b[0m\x1b[2K"


@pytest.mark.parametrize("error", [EOFError, KeyboardInterrupt, OSError])
def test_inline_confirmation_cleans_up_on_interruption(error) -> None:
    terminal = Mock()

    with (
        patch("tig_rebasing.dialogs.inline_terminal") as inline,
        patch("tig_rebasing.dialogs.os.get_terminal_size", return_value=os.terminal_size((80, 24))),
        patch("tig_rebasing.dialogs.select.select", return_value=([terminal], [], [])),
        patch("tig_rebasing.dialogs.read_key", side_effect=error),
        pytest.raises(error),
    ):
        inline.return_value.__enter__.return_value = terminal
        confirm_inline("Drop this commit?")

    assert terminal.write.call_args.args[0] == b"\x1b[0m\x1b[2K"
    inline.return_value.__exit__.assert_called_once()
