"""Command-line entry point for Tig's external commands."""

import argparse
from collections.abc import Sequence

from tig_rebasing import __version__
from tig_rebasing.commands import (
    abort,
    apply,
    bootstrap,
    bootstrap_release,
    cancel,
    edit,
    fixup,
    help,
    move,
    refs,
    report,
    resume,
    reword,
    select,
    sequence,
    shell,
    signoff_add,
    signoff_remove,
    squash,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Parse a helper command; Tig itself is never launched here."""
    parser = argparse.ArgumentParser(prog="tig-rebasing")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    handlers = {
        "sequence": sequence,
        "select": select,
        "cancel": cancel,
        "refs": refs,
        "fixup": fixup,
        "squash": squash,
        "move": move,
        "reword": reword,
        "edit": edit,
        "signoff-add": signoff_add,
        "signoff-remove": signoff_remove,
        "apply": apply,
        "bootstrap": bootstrap,
        "bootstrap-release": bootstrap_release,
        "report": report,
        "help": help,
        "continue": resume,
        "abort": abort,
        "shell": shell,
    }

    for name, handler in handlers.items():
        handler.add_arguments(commands.add_parser(name, help=handler.__doc__))

    args = parser.parse_args(argv)

    if args.command in handlers:
        return handlers[args.command].run(args)

    parser.print_help()
    return 0
