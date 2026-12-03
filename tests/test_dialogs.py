import os
from unittest.mock import Mock, patch

from tig_rebasing.dialogs import SHORTCUTS, render_pause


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
