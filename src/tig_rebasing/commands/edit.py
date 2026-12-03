"""Stop native interactive rebase at the selected commit for manual editing."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.planning import RewritePlan, linear_range
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.worktrees import branch_worktree


def edit(session: Path, commit: str, head: str) -> tuple[str, str]:
    state = create_state("edit", commit, head)
    owner = branch_worktree(state["ref"])
    base, commits = linear_range(state["source"], state["tip"])
    lines = tuple(f"{'edit' if oid == state['source'] else 'pick'} {oid}" for oid in commits)
    todo = RewritePlan(base, lines, commits.index(state["source"]), len(commits))
    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Commit rewrite completed"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit")
    parser.add_argument("head")


def run(args: argparse.Namespace) -> int:
    return run_action(args, lambda session, commit, head, reverse: edit(session, commit, head))
