"""Locate a durable helper entry point for Git's editor and exec callbacks."""

import sys
from pathlib import Path


def helper_argv() -> list[str]:
    entry = Path(__file__).resolve().parents[2] / "bin/tig-rebasing"

    if entry.is_file():
        return [sys.executable, str(entry)]

    return [sys.executable, "-m", "tig_rebasing"]
