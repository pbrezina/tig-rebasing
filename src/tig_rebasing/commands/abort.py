"""Abort only after explicit confirmation; never invoked during cleanup."""

import argparse
import subprocess
from pathlib import Path
from typing import BinaryIO

from tig_rebasing.dialogs import read_key
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import git
from tig_rebasing.terminal import cooked_terminal


def confirm(terminal: BinaryIO) -> bool:
    terminal.write(b"\nAbort rebase and discard resolution changes? [y/N] ")
    return read_key(terminal) == "y"


def abort(checkout: Path, *, confirmed: bool) -> subprocess.CompletedProcess[str]:
    if not confirmed:
        raise HistoryError("Abort requires explicit confirmation.")

    return git("-c", "core.hooksPath=/dev/null", "rebase", "--abort", cwd=checkout, check=False)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("checkout", type=Path)


def run(args: argparse.Namespace) -> int:
    with cooked_terminal() as terminal:
        if not confirm(terminal):
            return 0

    result = abort(args.checkout, confirmed=True)

    if result.returncode:
        raise HistoryError(result.stderr.strip() or "Abort failed.")

    return 0
