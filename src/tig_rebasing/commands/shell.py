"""Open a resolution shell in the actual checkout, never the caller's cwd."""

import argparse
import os
import subprocess
import tty
from collections.abc import Mapping
from pathlib import Path
from typing import BinaryIO

from tig_rebasing.git import worktree_env
from tig_rebasing.terminal import capability, cooked_terminal, safe, sane


def resolution_shell(
    terminal: BinaryIO, checkout: Path, env: Mapping[str, str] | None = None
) -> None:
    env = worktree_env(env)
    sane(terminal)
    capability(terminal, "cnorm")
    terminal.write(
        (
            "\nResolution shell in "
            + safe(checkout)
            + "\nEdit files, git add, and (at an edit stop) git commit --amend."
            + "\nExit this shell to return to the rebase controls.\n"
        ).encode()
    )

    try:
        subprocess.call(
            [env.get("SHELL") or "/bin/sh", "-i"],
            cwd=checkout,
            env=env,
            stdin=terminal,
            stdout=terminal,
            stderr=terminal,
        )
    finally:
        tty.setcbreak(terminal.fileno())
        capability(terminal, "civis")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("checkout", type=Path)


def run(args: argparse.Namespace) -> int:
    with cooked_terminal() as terminal:
        resolution_shell(terminal, args.checkout, os.environ)

    return 0
