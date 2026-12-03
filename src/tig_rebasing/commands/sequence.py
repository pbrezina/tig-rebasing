"""Install a prevalidated rebase todo; independent of any live Tig session."""

import argparse
from pathlib import Path


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)


def run(args: argparse.Namespace) -> int:
    args.destination.write_bytes(args.source.read_bytes())
    return 0
