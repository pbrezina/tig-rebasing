"""Discover a native Tig ancestor without requiring a session launcher.

Linux process start times and the boot ID prevent PID reuse from reviving a
previous selection. Session data is private and never contains recovery files.
"""

import contextlib
import json
import os
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.storage import write_json


@dataclass(frozen=True)
class Process:
    pid: int
    parent: int
    start: str
    boot: str

    @property
    def key(self) -> str:
        return f"{self.pid}-{self.start}-{self.boot}"


def process(pid: int) -> Process | None:
    try:
        text = Path(f"/proc/{pid}/stat").read_text()
        fields = text[text.rindex(")") + 2 :].split()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        return Process(pid, int(fields[1]), fields[19], boot)
    except (OSError, ValueError, IndexError):
        return None


def owning_tig() -> Process:
    pid = os.getppid()

    for _ in range(64):
        identity = process(pid)

        if identity is None:
            break

        try:
            executable = Path(os.readlink(f"/proc/{pid}/exe")).name
        except OSError:
            executable = ""

        if executable == "tig":
            return identity

        if identity.parent <= 1 or identity.parent == pid:
            break

        pid = identity.parent

    raise HistoryError("Run this command from Tig with the tig-rebasing bindings enabled.")


def runtime_root() -> Path:
    base = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    name = "tig-rebasing" if os.environ.get("XDG_RUNTIME_DIR") else f"tig-rebasing-{os.getuid()}"
    root = base / name
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = root.lstat()

    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise HistoryError(f"Session directory must be a private, user-owned directory: {root}")

    return root


def live_session(path: Path) -> bool:
    try:
        value = json.loads((path / "owner.json").read_text())
        identity = process(value["pid"])
        return identity is not None and identity.key == value["key"]
    except (OSError, ValueError, KeyError, TypeError):
        return False


def session_dir() -> Path:
    # An explicit directory is useful for deterministic, headless command tests.
    override = os.environ.get("TIG_REBASING_SESSION")

    if override:
        path = Path(override)

        if not path.is_dir():
            raise HistoryError(f"Session directory does not exist: {path}")

        return path

    identity = owning_tig()
    root = runtime_root()
    path = root / identity.key
    path.mkdir(mode=0o700, exist_ok=True)

    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise HistoryError(f"Unsafe session directory: {path}")

    write_json(path / "owner.json", {"pid": identity.pid, "key": identity.key})
    cleanup_sessions(root, keep=path)
    return path


def cleanup_sessions(root: Path, *, keep: Path) -> None:
    """Only collect our own dead UI sessions, never Git operation directories."""
    for path in root.iterdir():
        with contextlib.suppress(FileNotFoundError):
            if (
                path == keep
                or not re.fullmatch(r"\d+-\d+-[0-9a-f-]{36}", path.name)
                or path.is_symlink()
                or not path.is_dir()
                or path.stat().st_uid != os.getuid()
                or not (path / "owner.json").is_file()
            ):
                continue

            if not live_session(path):
                shutil.rmtree(path)
