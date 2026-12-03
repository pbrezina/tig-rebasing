"""Select or toggle a display-only fixup, squash, or move source."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.models import MODES, Mode, pending
from tig_rebasing.selection import create_state
from tig_rebasing.storage import write_json


def select(
    session: Path, mode: Mode, commit: str, head: str, reverse: bool = False
) -> tuple[str, str]:
    state = create_state(mode, commit, head, reverse)

    if pending(session) == state:
        (session / "pending.json").unlink()
        return state["source"], "History selection cancelled"

    write_json(session / "pending.json", state)
    return state["source"], f"{MODES[mode]} selected; choose B, then Enter (Esc cancels)"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("commit")
    parser.add_argument("head")
    parser.add_argument("view", nargs="?", choices=("main", "diff"))


def run(args: argparse.Namespace) -> int:
    return run_action(
        args,
        lambda session, commit, head, reverse: select(session, args.mode, commit, head, reverse),
    )
