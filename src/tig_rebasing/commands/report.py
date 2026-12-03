"""Present an acknowledged error and return control to native Tig."""

import argparse

from tig_rebasing.integration import show_notice
from tig_rebasing.sessions import session_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    pass


def run(args: argparse.Namespace) -> int:
    session = session_dir()
    show_notice(session / "notice")
    result = session / "result"

    if result.exists():
        print(result.read_text().strip())

    return 0
