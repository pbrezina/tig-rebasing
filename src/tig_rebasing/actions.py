"""Consistent locking, diagnostics, and results for commit-oriented commands."""

import argparse
import subprocess
from collections.abc import Callable
from pathlib import Path

from tig_rebasing.errors import Cancelled, HistoryError
from tig_rebasing.git import output, repository
from tig_rebasing.sessions import session_dir
from tig_rebasing.storage import operation_lock

CommitAction = Callable[[Path, str, str, bool], tuple[str, str]]


def run_action(args: argparse.Namespace, callback: CommitAction) -> int:
    session = session_dir()
    (session / "notice").unlink(missing_ok=True)
    (session / "rebase.log").unlink(missing_ok=True)
    error_file = Path(output("rev-parse", "--absolute-git-dir")) / "tig-rebasing-error"

    try:
        with operation_lock(Path(repository())):
            _, message = callback(session, args.commit, args.head, False)

        error_file.unlink(missing_ok=True)
    except Cancelled as error:
        (session / "pending.json").unlink(missing_ok=True)
        message = str(error)
    except (
        HistoryError,
        OSError,
        subprocess.SubprocessError,
        KeyboardInterrupt,
        EOFError,
    ) as error:
        detail = str(error) or "History operation interrupted; inspect the branch before retrying."
        message = detail.splitlines()[0]
        log = session / "rebase.log"
        error_file.write_text(detail + "\n\n" + (log.read_text() if log.exists() else ""))
        (session / "notice").write_text(f"{message}\n\nDetails: {error_file}\n")

    (session / "result").write_text(message + "\n")
    return 0
