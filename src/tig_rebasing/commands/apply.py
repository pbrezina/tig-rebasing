"""Apply the selected operation to the current target."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.commands import fixup, move, squash
from tig_rebasing.models import Direction
from tig_rebasing.selection import selected_target


def apply(
    session: Path,
    commit: str,
    head: str,
    direction: Direction = "below",
    reverse: bool | None = None,
) -> tuple[str, str]:
    state, target = selected_target(session, commit, head, reverse)

    if state["mode"] == "move":
        result = move.apply(session, state, target, direction)
    elif state["mode"] == "squash":
        result = squash.apply(session, state, target)
    else:
        result = fixup.apply(session, state, target)

    (session / "pending.json").unlink(missing_ok=True)
    return result


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit")
    parser.add_argument("head")
    parser.add_argument("direction", nargs="?", choices=("below", "above"), default="below")


def run(args: argparse.Namespace) -> int:
    return run_action(
        args,
        lambda session, commit, head, reverse: apply(
            session, commit, head, args.direction, reverse
        ),
    )
