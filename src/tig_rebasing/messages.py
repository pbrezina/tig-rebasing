"""Edit messages before changing history, respecting Git's editor convention."""

import subprocess
from pathlib import Path

from tig_rebasing.errors import Cancelled
from tig_rebasing.git import output
from tig_rebasing.terminal import cooked_terminal


def edit_message(session: Path, commit: str, source: str | None = None) -> Path:
    path = session / "message"
    initial = output("show", "--no-notes", "-s", "--format=%B", commit)

    if source is not None:
        initial += "\n\n" + output("show", "--no-notes", "-s", "--format=%B", source)

    path.write_text(initial + "\n")

    def signature() -> tuple[int, int, int, int]:
        value = path.stat()
        return value.st_ino, value.st_mtime_ns, value.st_ctime_ns, value.st_size

    before = signature()

    with cooked_terminal() as terminal:
        editor = output("var", "GIT_EDITOR")
        # Git defines editors as shell command strings, not executable paths.
        status = subprocess.call(
            ["sh", "-c", editor + ' "$@"', "tig-message", str(path)],
            stdin=terminal,
            stdout=terminal,
            stderr=terminal,
        )

    label = "Squash" if source is not None else "Reword"

    if status or not path.exists() or signature() == before:
        raise Cancelled(f"{label} cancelled: message not saved; history unchanged")

    text = path.read_text()

    if not text.strip():
        raise Cancelled(f"{label} cancelled: empty message; history unchanged")

    if source is None and text.rstrip("\n") == initial:
        raise Cancelled("Commit message unchanged")

    return path
