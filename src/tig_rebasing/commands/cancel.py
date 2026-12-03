"""Cancel a source selection without touching Git or acquiring a Git lock."""

import argparse
from pathlib import Path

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
    _, message = cancel(session, args.commit)
    (session / "result").write_text(message + "\n")
    return 0
