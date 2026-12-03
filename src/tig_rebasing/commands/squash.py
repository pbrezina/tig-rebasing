"""Combine two commits using an explicitly saved, nonempty message."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.git import commit_id
from tig_rebasing.messages import edit_message
from tig_rebasing.models import Selection
from tig_rebasing.planning import plan
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.worktrees import branch_worktree


def apply(session: Path, state: Selection, target: str) -> tuple[str, str]:
    owner = branch_worktree(state["ref"])
    plan(state, target)  # Refuse unsafe histories before opening the editor.
    message = edit_message(session, target, state["source"])
    todo = plan(state, target, message)
    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Squash completed (local branch only; original tip is in git reflog)"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit", help="source commit")
    parser.add_argument("target")
    parser.add_argument("head", help="viewed local branch")


def run(args: argparse.Namespace) -> int:
    return run_action(
        args,
        lambda session, commit, head, reverse: apply(
            session, create_state("squash", commit, head, reverse), commit_id(args.target)
        ),
    )
