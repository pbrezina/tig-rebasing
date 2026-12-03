"""Rewrite a selected commit's message, then replay its descendants."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.messages import edit_message
from tig_rebasing.planning import RewritePlan, amend_command, linear_range
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.worktrees import branch_worktree


def reword(session: Path, commit: str, head: str) -> tuple[str, str]:
    state = create_state("reword", commit, head)
    owner = branch_worktree(state["ref"])
    base, commits = linear_range(state["source"], state["tip"])
    message = edit_message(session, state["source"])
    lines = []

    for oid in commits:
        lines.append(f"pick {oid}")

        if oid == state["source"]:
            lines.append(amend_command(message))

    todo = RewritePlan(base, tuple(lines), commits.index(state["source"]), len(commits))
    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Commit message updated"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit")
    parser.add_argument("head")


def run(args: argparse.Namespace) -> int:
    return run_action(args, lambda session, commit, head, reverse: reword(session, commit, head))
