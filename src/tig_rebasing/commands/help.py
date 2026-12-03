"""Show the brief, grouped shortcut help without altering selection state."""

import argparse

from tig_rebasing.dialogs import screen, show_help
from tig_rebasing.integration import saved_options
from tig_rebasing.sessions import session_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    pass


def run(args: argparse.Namespace) -> int:
    saved_options(session_dir())

    with screen() as terminal:
        show_help(terminal)

    return 0
