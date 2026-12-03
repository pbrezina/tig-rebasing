import os
import sys
import tty
from unittest.mock import patch

import pytest

from tig_rebasing.progress import frame, run_with_progress
from tig_rebasing.terminal import cooked_terminal, fit, safe


def test_original_progress_layout_is_preserved() -> None:
    assert frame(36, 120, 1.0, "Rebase in progress", 2, 4) == (
        b"\x1b7\x1b(B\x1b[17;1H\x1b[0m\x1b[2K\x1b[48G"
        b"\x1b[1;36m| Rebase in progress...\x1b[0m\x1b8"
        b"\x1b7\x1b(B\x1b[18;1H\x1b[0m\x1b[2K\x1b[47G"
        b"\x1b[1;36mStep 2 of 4 | 1.0s elapsed\x1b[0m\x1b8"
    )


def test_output_and_exit_status_are_retained() -> None:
    status, log = run_with_progress(
        [sys.executable, "-c", "import sys; print('Rebasing (2/3)'); sys.exit(7)"]
    )
    assert status == 7
    assert log == b"Rebasing (2/3)\n"


def test_progress_label_cannot_inject_terminal_controls() -> None:
    value = frame(24, 80, 0, "failure\x1b[2J\nnext")
    assert b"\x1b[2J" not in value
    assert b"\n" not in value


def test_unicode_clipping_uses_terminal_cells() -> None:
    assert fit("界ab", 3) == "界a"
    assert safe("path\nnext") == "path?next"


@pytest.mark.parametrize("raw", [False, True])
def test_terminal_restoration_distinguishes_shell_from_tig(raw: bool) -> None:
    master, slave = os.openpty()

    try:
        if raw:
            tty.setraw(slave)

        stream = os.fdopen(os.dup(slave), "r+b", buffering=0)

        with (
            patch("builtins.open", return_value=stream),
            patch("tig_rebasing.terminal.capability") as capability,
            cooked_terminal(),
        ):
            pass

        names = [call.args[1] for call in capability.call_args_list]
        assert names[-3:] == (["smcup", "smkx", "civis"] if raw else ["rmcup", "rmkx", "cnorm"])
    finally:
        os.close(master)
        os.close(slave)
