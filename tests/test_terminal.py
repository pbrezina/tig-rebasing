import os
import select
import termios
import tty
from contextlib import nullcontext
from unittest.mock import patch

import pytest

from tig_rebasing.terminal import inline_terminal


@pytest.mark.parametrize("raw", [False, True])
@pytest.mark.parametrize("error", [None, EOFError, KeyboardInterrupt, OSError])
@pytest.mark.parametrize("read_size", [1, 1024])
def test_inline_terminal_preserves_screen_and_restores_input(raw: bool, error, read_size: int) -> None:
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
        expected = b"\x1b7\x1b(Bprompt\x1b[0m\x1b8"
        actual = b""

        # PTY reads may split the output even after every write has returned.
        while len(actual) < len(expected):
            assert select.select([master], [], [], 1)[0], f"Incomplete terminal output: {actual!r}"
            actual += os.read(master, read_size)

        assert actual == expected
    finally:
        os.close(master)
        os.close(slave)
