"""Continue a retained rebase, optionally staging all checkout changes first."""

import argparse
import sys
from pathlib import Path

from tig_rebasing.git import git, worktree_env
from tig_rebasing.progress import run_with_progress
from tig_rebasing.rebase import REBASE_PREFIX


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--stage-all", action="store_true", help="git add -A before continuing")


def stage_all(checkout: Path) -> None:
    """Stage contents as they are; do not pretend staging resolves conflicts."""
    git("add", "-A", cwd=checkout)


def run(args: argparse.Namespace) -> int:
    if args.stage_all:
        stage_all(args.checkout)

    status, log = run_with_progress(
        [*REBASE_PREFIX, "rebase", "--continue"],
        cwd=args.checkout,
        env={**worktree_env(), "GIT_EDITOR": "true", "LC_ALL": "C"},
    )
    sys.stdout.buffer.write(log)
    return status if status >= 0 else 128 - status
