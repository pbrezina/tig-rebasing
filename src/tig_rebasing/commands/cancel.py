"""Cancel a source selection without touching Git or acquiring a Git lock."""

import argparse
from pathlib import Path

from tig_rebasing.integration import (
    restore_action,
    saved_options,
    selected_commit,
    write_bindings,
)
from tig_rebasing.sessions import session_dir


def cancel(session: Path, commit: str = "") -> tuple[str, str]:
    (session / "pending.json").unlink(missing_ok=True)
    return commit, "History selection cancelled"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit", nargs="?", default="")
    parser.add_argument("head", nargs="?", default="")
    parser.add_argument("view", nargs="?", choices=("main", "diff"))


def run(args: argparse.Namespace) -> int:
    session = session_dir()
    saved_options(session)
    commit = selected_commit(session, args.commit)
    restore = "view-main" if args.view == "main" else restore_action(session)
    _, message = cancel(session, commit)
    (session / "result").write_text(message + "\n")
    write_bindings(session, commit, restore, args.view)
    return 0
