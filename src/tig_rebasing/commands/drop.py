"""Drop a selected commit and replay its descendants after confirmation."""

import argparse
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.dialogs import confirm_inline
from tig_rebasing.errors import Cancelled, HistoryError
from tig_rebasing.git import output
from tig_rebasing.models import pending
from tig_rebasing.planning import RewritePlan, linear_range
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.terminal import safe
from tig_rebasing.worktrees import branch_worktree


def confirm(commit: str, ref: str) -> bool:
    subject = output("show", "-s", "--format=%s", commit)
    branch = ref.removeprefix("refs/heads/")

    return confirm_inline(f"Drop commit {commit[:12]} on {safe(branch)}: {safe(subject)}?")


def drop(session: Path, commit: str, head: str) -> tuple[str, str]:
    if pending(session) is not None:
        raise HistoryError("Cancel the history selection with Esc first.")

    state = create_state("drop", commit, head)
    owner = branch_worktree(state["ref"])
    base, commits = linear_range(state["source"], state["tip"])

    if base is None and len(commits) == 1:
        raise HistoryError("Cannot drop the branch's only commit.")

    lines = tuple(f"{'drop' if oid == state['source'] else 'pick'} {oid}" for oid in commits)
    todo = RewritePlan(base, lines, 0, len(commits) - 1)

    if not confirm(state["source"], state["ref"]):
        raise Cancelled("Drop cancelled; branch unchanged")

    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Commit dropped"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit")
    parser.add_argument("head")


def run(args: argparse.Namespace) -> int:
    return run_action(args, lambda session, commit, head, reverse: drop(session, commit, head))
