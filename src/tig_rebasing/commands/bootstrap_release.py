"""Acknowledge that Tig has loaded its private bindings."""

import argparse
from pathlib import Path

from tig_rebasing.git import output
from tig_rebasing.handoff import release
from tig_rebasing.sessions import session_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    pass


def run(args: argparse.Namespace) -> int:
    release(Path(output("rev-parse", "--absolute-git-dir")), session_dir())
    return 0
