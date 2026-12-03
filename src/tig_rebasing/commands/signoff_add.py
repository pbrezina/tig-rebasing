"""Add the configured user's Signed-off-by trailer to a selected commit."""

import argparse
import shlex
from pathlib import Path

from tig_rebasing.actions import run_action
from tig_rebasing.git import git
from tig_rebasing.paths import helper_argv
from tig_rebasing.planning import RewritePlan, linear_range
from tig_rebasing.rebase import rewrite
from tig_rebasing.selection import create_state
from tig_rebasing.worktrees import branch_worktree


def add(session: Path, commit: str, head: str) -> tuple[str, str]:
    state = create_state("add", commit, head)
    owner = branch_worktree(state["ref"])
    base, commits = linear_range(state["source"], state["tip"])
    lines = []

    for oid in commits:
        lines.append(f"pick {oid}")

        if oid == state["source"]:
            lines.append("exec " + shlex.join([*helper_argv(), "signoff-add", "--amend"]))

    todo = RewritePlan(base, tuple(lines), commits.index(state["source"]), len(commits))
    _, selected = rewrite(session, state, todo, owner=owner)
    return selected, "Commit rewrite completed"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("commit", nargs="?")
    parser.add_argument("head", nargs="?")
    parser.add_argument("--amend", action="store_true", help=argparse.SUPPRESS)


def run(args: argparse.Namespace) -> int:
    if args.amend:
        git(
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "notes.rewrite.amend=false",
            "commit",
            "--amend",
            "--allow-empty",
            "--signoff",
            "--no-edit",
        )
        return 0

    if args.commit is None or args.head is None:
        raise ValueError("signoff-add requires a commit and local branch")

    return run_action(args, lambda session, commit, head, reverse: add(session, commit, head))
