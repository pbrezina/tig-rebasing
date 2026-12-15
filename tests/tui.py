"""Native Tig terminal fixtures; no project launcher is used."""

import os
import re
import shlex
import sys
from pathlib import Path

import pexpect

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "bin/tig-rebasing"
TIG = os.environ.get("TIG_REBASING_TEST_TIG", "/usr/bin/tig")


def environment(root: Path) -> dict[str, str]:
    home = root / "home"
    config = home / ".config/tig/tig-rebasing"
    config.parent.mkdir(parents=True, exist_ok=True)

    if not config.is_symlink():
        config.symlink_to(ROOT, target_is_directory=True)

    env = os.environ.copy()
    env.pop("TIG_REBASING_SESSION", None)
    env.pop("TIG_SCRIPT", None)
    env.update(
        HOME=str(home),
        TIGRC_USER=str(config / "tigrc"),
        TIG_LS_REMOTE=shlex.join([sys.executable, str(HELPER), "refs"]),
        TERM="xterm-256color",
        ESCDELAY="35",
    )
    return env


class Tig:
    def __init__(
        self,
        repo: Path,
        root: Path,
        args: list[str] | None = None,
        dimensions: tuple[int, int] = (36, 120),
        env: dict[str, str] | None = None,
    ) -> None:
        self.root = root
        self.number = 0
        self.child = pexpect.spawn(
            TIG,
            ["topic"] if args is None else args,
            cwd=str(repo),
            env=environment(root) if env is None else env,
            encoding="utf-8",
            timeout=15,
            dimensions=dimensions,
        )
        self.log = (root / f"terminal-{self.child.pid}.log").open("w")
        self.child.logfile_read = self.log
        self.child.expect("D subject")

    def close(self) -> None:
        self.child.close(force=True)
        self.log.close()

    def snapshot(self, *, display: bool = False) -> str:
        self.number += 1
        path = self.root / f"snapshot-{self.child.pid}-{self.number}"
        self.child.send(f":save-{'display' if display else 'view'} {path}\r")
        self.child.expect(re.escape(" to " + str(path)))
        return path.read_text()

    def goto(self, commit: str) -> None:
        self.child.send(f":goto {commit}\r")
        assert "Ref: " + commit in self.snapshot()

    def quit(self) -> None:
        self.child.send("Q")
        self.child.expect(pexpect.EOF)
        self.child.close()
        assert self.child.exitstatus == 0
