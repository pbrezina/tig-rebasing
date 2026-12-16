"""Temporary prompts and the original help and paused-rebase visual layout."""

import contextlib
import os
import select
import textwrap
import tty
from collections.abc import Generator
from typing import BinaryIO

from tig_rebasing.rebase import PauseInfo
from tig_rebasing.terminal import capability, cooked_terminal, fit, inline_terminal, safe

SHORTCUTS = [
    "R       Reword commit message",
    "E       Stop at commit for editing/amending",
    "D       Drop commit (confirms in place)",
    "F / S   Select fixup / squash source",
    "          Enter       Apply to target",
    "M       Select commit to move",
    "          Enter / B   Place below target",
    "          U           Place above target",
    "Esc     Cancel selection",
    "+ / -   Add / remove Signed-off-by",
    "Alt+d   Toggle date display",
    "F5      Refresh",
]
PAUSE_SHORTCUTS = [
    "c       Continue (git rebase --continue)",
    "s       Add-all and continue (git add -A, then continue)",
    "a       Abort (asks for confirmation)",
    "r       Open a shell in this checkout; exit to return",
    "F1      Show this help",
    "",
    "Resolve file contents before staging.",
    "Add-all includes untracked files and deletions.",
    "At an edit stop, amend with git commit --amend.",
]


def read_key(terminal: BinaryIO) -> str:
    first = os.read(terminal.fileno(), 1)

    if not first:
        raise EOFError("Terminal closed; the rebase is still available in its checkout.")

    if first != b"\x1b":
        return first.decode("utf-8", "replace").lower()

    sequence = first
    help_keys = (b"\x1bOP", b"\x1b[11~", b"\x1b[[A")

    while any(key.startswith(sequence) for key in help_keys):
        if sequence in help_keys:
            return "help"

        if not select.select([terminal], [], [], 0.01)[0]:
            break

        sequence += os.read(terminal.fileno(), 1)

    return "escape"


def confirm_inline(question: str) -> bool:
    """Ask on the bottom line while native Tig waits, leaving its views visible."""
    # Native Tig prompts consume the active script's keys, not the user's answer.
    with inline_terminal() as terminal:
        previous = None

        try:
            while True:
                size = os.get_terminal_size(terminal.fileno())

                if size != previous:
                    width = max(0, size.columns - 1)
                    suffix = fit("[y/N]", width)
                    text = fit(safe(question), width - len(suffix) - 1)
                    line = f"{text} {suffix}" if text else suffix
                    terminal.write(f"\x1b[{max(1, size.lines)};1H\x1b[0m\x1b[2K{line}".encode())
                    previous = size

                if select.select([terminal], [], [], 0.1)[0]:
                    return read_key(terminal) == "y"
        finally:
            if previous is not None:
                terminal.write(b"\x1b[0m\x1b[2K")


@contextlib.contextmanager
def screen() -> Generator[BinaryIO, None, None]:
    with cooked_terminal() as terminal:
        capability(terminal, "smcup")
        capability(terminal, "civis")
        tty.setcbreak(terminal.fileno())

        try:
            yield terminal
        finally:
            capability(terminal, "rmcup")


def show_help(terminal: BinaryIO, *, paused: bool = False) -> None:
    lines = PAUSE_SHORTCUTS if paused else SHORTCUTS
    size = os.get_terminal_size(terminal.fileno())
    top = max(1, (size.lines - len(lines) - 4) // 2)
    left = max(1, (size.columns - 64) // 2)
    output = "\x1b[H\x1b[2J"

    for index, line in enumerate(["Shortcuts", "", *lines, "", "Esc / q / Enter: close"]):
        color = "\x1b[1;36m" if index == 0 else "\x1b[0m"
        output += f"\x1b[{top + index};{left}H{color}{line[: max(1, size.columns - left)]}"

    terminal.write((output + "\x1b[0m").encode())

    while read_key(terminal) not in ("escape", "q", "\r", "\n", "help"):
        pass


def render_pause(terminal: BinaryIO, info: PauseInfo, files: list[str], editing: bool, error: str = "") -> None:
    size = os.get_terminal_size(terminal.fileno())
    width = max(12, size.columns - 4)
    title = "REBASE PAUSED — edit commit" if editing else "REBASE PAUSED — resolve conflicts"
    lines = [(title, "1;33"), ("", "0")]

    for label, value in (
        ("Checkout", info["checkout"]),
        ("Branch", info["branch"]),
        ("Worktree", info["worktree"]),
    ):
        parts = textwrap.wrap(safe(value), max(8, width - 12)) or [""]
        lines.append((f"{label + ':':12}{parts[0]}", "1;36"))
        lines.extend((" " * 12 + part, "1;36") for part in parts[1:])

    lines.append(("", "0"))

    if error:
        lines.extend((part, "1;31") for part in textwrap.wrap(safe(error), width)[:3])

    lines.append(("Conflicting files:" if files else "No unmerged files.", "1"))
    available = max(1, size.lines - len(lines) - 9)
    lines.extend((safe(file), "31") for file in files[:available])

    if len(files) > available:
        lines.append((f"... {len(files) - available} more; use the resolution shell's git status", "31"))

    lines.extend(
        [
            ("", "0"),
            ("Resolve contents first; add-all includes untracked files and deletions.", "0"),
            ("Edit stop: amend with git commit --amend, then continue." if editing else "", "0"),
            ("[c] Continue   [s] Add-all + continue   [a] Abort", "1"),
            ("[r] Resolution shell   [F1] Help", "1"),
        ]
    )
    output = "\x1b[H\x1b[2J"

    for number, (line, color) in enumerate(lines[: max(1, size.lines - 1)], 1):
        output += f"\x1b[{number};2H\x1b[{color}m{line[:width]}\x1b[0m"

    terminal.write(output.encode())
