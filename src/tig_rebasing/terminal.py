"""Temporary terminal ownership; native Tig remains responsible for its UI."""

import contextlib
import curses
import termios
import tty
import unicodedata
from collections.abc import Generator
from typing import BinaryIO


def safe(text: object) -> str:
    return "".join(char if not unicodedata.category(char).startswith("C") else "?" for char in str(text))


def fit(text: str, width: int) -> str:
    """Clip to terminal cells and remove control characters from untrusted text."""
    result, cells = [], 0

    for char in text:
        if unicodedata.category(char).startswith("C"):
            continue

        size = 0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1

        if cells + size > max(0, width):
            break

        result.append(char)
        cells += size

    return "".join(result)


def capability(terminal: BinaryIO, name: str) -> None:
    curses.setupterm(fd=terminal.fileno())
    value = curses.tigetstr(name)

    if value is not None:
        terminal.write(value)


def sane(terminal: BinaryIO) -> None:
    """Restore canonical input for editors and resolution shells using termios."""
    attrs = termios.tcgetattr(terminal)
    attrs[0] = termios.BRKINT | termios.ICRNL | termios.IXON
    attrs[1] = termios.OPOST | termios.ONLCR
    attrs[2] = (attrs[2] & ~(termios.CSIZE | termios.PARENB)) | termios.CS8 | termios.CREAD
    attrs[3] = termios.ISIG | termios.ICANON | termios.ECHO | termios.ECHOE | termios.ECHOK | termios.IEXTEN
    attrs[6][termios.VMIN] = 1
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(terminal, termios.TCSADRAIN, attrs)


@contextlib.contextmanager
def inline_terminal() -> Generator[BinaryIO, None, None]:
    """Borrow input and cursor state without switching or clearing Tig's screen."""
    with open("/dev/tty", "r+b", buffering=0) as terminal:
        original = termios.tcgetattr(terminal)
        terminal.write(b"\x1b7\x1b(B")

        try:
            tty.setcbreak(terminal.fileno(), termios.TCSANOW)
            yield terminal
        finally:
            try:
                terminal.write(b"\x1b[0m\x1b8")
            finally:
                termios.tcsetattr(terminal, termios.TCSADRAIN, original)


@contextlib.contextmanager
def cooked_terminal() -> Generator[BinaryIO, None, None]:
    """Leave Tig's alternate screen, then restore its exact input attributes."""
    with open("/dev/tty", "r+b", buffering=0) as terminal:
        original = termios.tcgetattr(terminal)

        try:
            sane(terminal)

            for name in ("rmkx", "rmcup", "cnorm"):
                capability(terminal, name)

            yield terminal
        finally:
            termios.tcsetattr(terminal, termios.TCSADRAIN, original)

            # Recovery commands also work from a normal shell. Do not leave
            # that shell in Tig's alternate screen or with a hidden cursor.
            restoring_tig = not original[3] & termios.ICANON
            names = ("smcup", "smkx", "civis") if restoring_tig else ("rmcup", "rmkx", "cnorm")

            for name in names:
                capability(terminal, name)
