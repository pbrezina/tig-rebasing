"""Command-line entry point for Tig's external commands."""

import argparse
import contextlib
import os
import signal
import sys
from collections.abc import Sequence
from types import FrameType

from tig_rebasing import __version__
from tig_rebasing.commands import (
    abort,
    apply,
    bootstrap,
    bootstrap_release,
    cancel,
    drop,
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
from tig_rebasing.errors import HistoryError
from tig_rebasing.sessions import owning_tig
from tig_rebasing.terminal import safe


def interrupted(signum: int, frame: FrameType | None) -> None:
    raise KeyboardInterrupt("Interrupted; any active rebase and checkout have been retained.")


def stop_failed_bootstrap() -> None:
    """Never let a failed handoff source a different Tig session's bindings."""
    with contextlib.suppress(HistoryError, OSError):
        os.kill(owning_tig().pid, signal.SIGTERM)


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
        "drop": drop,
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
        previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGHUP, signal.SIGTERM)}

        try:
            return handlers[args.command].run(args)
        except (HistoryError, OSError, ValueError) as error:
            print(f"Tig history: {safe(error)}", file=sys.stderr, flush=True)

            if args.command == "bootstrap":
                stop_failed_bootstrap()

            return 1
        except KeyboardInterrupt:
            if args.command == "bootstrap":
                stop_failed_bootstrap()

            return 130
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    parser.print_help()
    return 0
