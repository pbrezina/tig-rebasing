"""Command-line entry point for Tig's external commands."""

import argparse
from collections.abc import Sequence

from tig_rebasing import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Parse a helper command; Tig itself is never launched here."""
    parser = argparse.ArgumentParser(prog="tig-rebasing")
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args(argv)
    parser.print_help()
    return 0
