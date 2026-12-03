"""Private, atomic metadata writes and repository-wide operation locks."""

import contextlib
import fcntl
import json
import os
import tempfile
from collections.abc import Generator
from pathlib import Path

from tig_rebasing.errors import HistoryError


def write_json(path: Path, data: object) -> None:
    """Replace a complete document; never leave a partially written selection."""
    descriptor, name = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    temporary = Path(name)

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")

        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@contextlib.contextmanager
def operation_lock(common: Path) -> Generator[None, None, None]:
    with (common / "tig-rebasing.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise HistoryError("Another Tig history operation is running.") from error

        yield
