"""Prepare private scripts before Tig executes its first custom shortcut."""

import argparse
from pathlib import Path

from tig_rebasing.git import output
from tig_rebasing.handoff import acquire, release, write_config
from tig_rebasing.integration import (
    SINGLE_COMMANDS,
    helper_command,
    quoted,
    write_bindings,
    write_session_scripts,
)
from tig_rebasing.models import MODES
from tig_rebasing.sessions import session_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("action", choices=("select", "help", *(c for _, c in SINGLE_COMMANDS)))
    parser.add_argument("commit")
    parser.add_argument("head")
    parser.add_argument("view", choices=("main", "diff"))
    parser.add_argument("--mode", choices=MODES)


def run(args: argparse.Namespace) -> int:
    session = session_dir()
    git_dir = Path(output("rev-parse", "--absolute-git-dir"))
    write_session_scripts(session)
    write_bindings(session)
    helper = helper_command()
    task = args.action

    if task == "select":
        if args.mode is None:
            raise ValueError("Source selection requires a mode")

        task += f" {args.mode}"

    if args.action != "help":
        task += f" {quoted(args.commit)} {quoted(args.head)}"

        if args.action == "select":
            task += f" {args.view}"

    lines = (session / "bindings.tigrc").read_text().splitlines()
    lines.extend(
        [
            f"bind generic <F17> :save-options {quoted(session / 'options')}",
            f"bind generic <F18> :save-view {quoted(session / 'view')}",
            f"bind generic <F19> :exec +{helper} {task}",
            f"bind generic <F20> :source {quoted(session / 'bindings.tigrc')}",
            f"bind generic <F21> :source {quoted(session / 'restore-options.tigrc')}",
            f"bind generic <F22> :exec +{helper} report",
        ]
    )
    acquire(git_dir, session)

    try:
        write_config(git_dir, "\n".join(lines) + "\n")
    except BaseException:
        release(git_dir, session)
        raise

    return 0
