import os
import termios
import tty
from contextlib import nullcontext
from unittest.mock import patch

import pytest

from tig_rebasing.terminal import inline_terminal


@pytest.mark.parametrize("raw", [False, True])
@pytest.mark.parametrize("error", [None, EOFError, KeyboardInterrupt, OSError])
def test_inline_terminal_preserves_screen_and_restores_input(raw: bool, error) -> None:
    master, slave = os.openpty()

    try:
        if raw:
            tty.setraw(slave)

        original = termios.tcgetattr(slave)
        stream = os.fdopen(os.dup(slave), "r+b", buffering=0)

        with (
            patch("builtins.open", return_value=stream),
            pytest.raises(error) if error else nullcontext(),
            inline_terminal() as terminal,
        ):
            flags = termios.tcgetattr(slave)[3]
            assert not flags & (termios.ICANON | termios.ECHO)
            terminal.write(b"prompt")

            if error:
                raise error()

        assert termios.tcgetattr(slave) == original
        assert os.read(master, 1024) == b"\x1b7\x1b(Bprompt\x1b[0m\x1b8"
    finally:
        os.close(master)
        os.close(slave)
