"""Serialize the first configuration handoff between native Tig and helpers.

Tig has no PID placeholder for an initial source path. A short-lived filesystem
lease protects one Git-directory bootstrap file until Tig has sourced private
bindings. No background process or terminal proxy is needed.
"""

import contextlib
import os
import tempfile
import time
from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.sessions import live_session


def acquire(git_dir: Path, session: Path, *, timeout: float = 5.0) -> None:
    lock = git_dir / "tig-rebasing-bootstrap.lock"
    deadline = time.monotonic() + timeout

    while True:
        try:
            lock.symlink_to(session, target_is_directory=True)
            return
        except FileExistsError:
            try:
                owner = Path(os.readlink(lock))
            except FileNotFoundError:
                continue
            except OSError as error:
                raise HistoryError(
                    f"Not overwriting an unexpected bootstrap lock: {lock}"
                ) from error

            if owner == session:
                return

            if not live_session(owner):
                # Only remove the lease symlink, never its target.
                with contextlib.suppress(FileNotFoundError):
                    if lock.is_symlink() and Path(os.readlink(lock)) == owner:
                        lock.unlink(missing_ok=True)

                continue

            if time.monotonic() >= deadline:
                raise HistoryError(
                    "Another Tig session is initializing; try the shortcut again."
                ) from None

            time.sleep(0.02)


def release(git_dir: Path, session: Path) -> None:
    lock = git_dir / "tig-rebasing-bootstrap.lock"

    try:
        if Path(os.readlink(lock)) == session:
            lock.unlink()
    except FileNotFoundError:
        pass


def write_config(git_dir: Path, text: str) -> None:
    descriptor, name = tempfile.mkstemp(prefix=".tig-rebasing-bootstrap-", dir=git_dir)
    temporary = Path(name)

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(text)

        temporary.replace(git_dir / "tig-rebasing-bootstrap.tigrc")
    finally:
        temporary.unlink(missing_ok=True)
