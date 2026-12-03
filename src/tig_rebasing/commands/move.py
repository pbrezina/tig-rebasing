"""Move a source above or below a target in the displayed commit order."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.git import commit_id
from tig_rebasing.models import Direction, Selection
from tig_rebasing.planning import plan
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.worktrees import branch_worktree


def apply(
    session: Path, state: Selection, target: str, direction: Direction = "below"
) -> tuple[str, str]:
    owner = branch_worktree(state["ref"])
    todo = plan(state, target, direction=direction)
    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Move completed (local branch only; original tip is in git reflog)"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit", help="source commit")
    parser.add_argument("target")
    parser.add_argument("head", help="viewed local branch")
    parser.add_argument("--direction", choices=("below", "above"), default="below")
    parser.add_argument("--reverse", action="store_true")


def run(args: argparse.Namespace) -> int:
    return run_action(
        args,
        lambda session, commit, head, reverse: apply(
            session,
            create_state("move", commit, head, args.reverse),
            commit_id(args.target),
            args.direction,
        ),
    )
