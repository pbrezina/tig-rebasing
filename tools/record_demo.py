#!/usr/bin/env python3
"""Record real Tig operations in a disposable checkout and render them with agg."""

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import TextIO

import pexpect

ROOT = Path(__file__).resolve().parents[1]
SIGNOFF = "Signed-off-by: Demo <demo@example.invalid>"
VALIDATED = "def validate(value):\n    if not value:\n        raise ValueError('Empty input')\n    return value\n"
NORMALIZED = VALIDATED.replace("return value", "return value.strip()")
NORMALIZED_ONLY = "def validate(value):\n    return value.strip()\n"
SUBJECTS = [
    "Normalize input",
    "Polish documentation",
    "fixup! Add input validation",
    "Add search command",
    "Add input validation",
    "Add configuration support",
    "Initial implementation",
]


class Cast:
    """Write actual PTY output in asciicast v2 format."""

    def __init__(self, stream: TextIO) -> None:
        self.stream = stream
        self.started = time.monotonic()
        self.stream.write(
            json.dumps(
                {
                    "version": 2,
                    "width": 96,
                    "height": 18,
                    "title": "tig-rebasing: fixup, move, reword, sign-off, conflict resolution",
                    "env": {"TERM": "xterm-256color"},
                }
            )
            + "\n"
        )

    def event(self, kind: str, text: str) -> None:
        self.stream.write(json.dumps([round(time.monotonic() - self.started, 3), kind, text]) + "\n")

    def write(self, text: str) -> None:
        self.event("o", text)

    def flush(self) -> None:
        self.stream.flush()


def git(repo: Path, env: dict[str, str], *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, env=env, text=True, capture_output=True, check=True).stdout.strip()


def prepare(root: Path) -> tuple[Path, dict[str, str]]:
    """Create only demo-owned files; never read the user's Git or Tig setup."""
    home = root / "home"
    config = home / ".config/tig"
    config.mkdir(parents=True)
    (config / "tig-rebasing").symlink_to(ROOT, target_is_directory=True)
    (config / "config").write_text(
        "source ~/.config/tig/tig-rebasing/tigrc\n"
        "set main-view = line-number:yes id:yes date:no author:no commit-title:yes,graph=yes,refs=yes\n"
        "color cursor black cyan bold\n"
    )
    runtime = root / "runtime"
    runtime.mkdir(mode=0o700)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("GIT_", "TIG_"))}
    env.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_DATA_HOME=str(root / "data"),
        XDG_RUNTIME_DIR=str(runtime),
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_DATE="2026-01-01T12:00:00+00:00",
        GIT_COMMITTER_DATE="2026-01-01T12:00:00+00:00",
        GIT_EDITOR="vim -Nu NONE -n -i NONE",
        TIGRC_SYSTEM="",
        TIGRC_USER=str(config / "config"),
        TIG_LS_REMOTE=shlex.join([sys.executable, str(ROOT / "bin/tig-rebasing"), "refs"]),
        TERM="xterm-256color",
        ESCDELAY="35",
        LC_ALL="C.UTF-8",
        TZ="UTC",
        SHELL="/bin/sh",
        ENV="/dev/null",
        BASH_ENV="/dev/null",
        PS1="demo$ ",
    )
    repo = root / "demo"
    repo.mkdir()
    git(repo, env, "init", "-b", "demo")

    for key, value in (
        ("user.name", "Demo"),
        ("user.email", "demo@example.invalid"),
        ("commit.gpgSign", "false"),
        ("core.hooksPath", "/dev/null"),
        ("advice.mergeConflict", "false"),
    ):
        git(repo, env, "config", key, value)

    changes = [
        ("main.py", "def main():\n    pass\n"),
        ("config.json", '{"color": true}\n'),
        ("validation.py", "def validate(value):\n    return value\n"),
        ("search.py", "def search(items, query):\n    return [item for item in items if query in item]\n"),
        ("validation.py", VALIDATED),
        ("readme.md", "# Demo command-line application\n"),
        ("validation.py", NORMALIZED),
    ]

    for subject, (name, content) in zip(reversed(SUBJECTS), changes, strict=True):
        (repo / name).write_text(content)
        git(repo, env, "add", "--", name)
        git(repo, env, "commit", "-m", subject, "-m", f"Demo: {subject.lower()}")

    return repo, env


def hold(child: pexpect.spawn, seconds: float) -> None:
    """Let the viewer read while continuing to capture terminal output."""
    deadline = time.monotonic() + seconds

    while (remaining := deadline - time.monotonic()) > 0:
        try:
            child.read_nonblocking(size=65536, timeout=remaining)
        except pexpect.TIMEOUT:
            break


def caption(child: pexpect.spawn, recording: Cast, text: str, seconds: float = 1.4) -> None:
    # Captions are Tig's actual status messages, not fabricated terminal frames.
    child.send(f":echo {text}\r")
    hold(child, 0.15)
    recording.event("m", text)
    hold(child, seconds)


def commit_for(repo: Path, env: dict[str, str], subject: str) -> str:
    commits = git(repo, env, "log", "demo", "--format=%H %s").splitlines()
    return next(line.split(" ", 1)[0] for line in commits if line.split(" ", 1)[1] == subject)


def goto(child: pexpect.spawn, repo: Path, env: dict[str, str], subject: str) -> None:
    commit = commit_for(repo, env, subject)
    child.send(f":goto {commit}\r")
    hold(child, 0.25)


def wait_history(
    child: pexpect.spawn,
    repo: Path,
    env: dict[str, str],
    expected: list[str],
    *,
    signed_subject: str | None = None,
) -> None:
    deadline = time.monotonic() + 15

    while time.monotonic() < deadline:
        matches = git(repo, env, "log", "demo", "--format=%s").splitlines() == expected
        if matches and signed_subject is not None:
            commit = commit_for(repo, env, signed_subject)
            matches = SIGNOFF in git(repo, env, "show", "-s", "--format=%B", commit)

        if matches:
            hold(child, 0.3)
            return

        hold(child, 0.1)

    raise RuntimeError("The recorded operation did not produce the expected history.")


def resolve_conflict(child: pexpect.spawn, recording: Cast, content: str, label: str) -> None:
    child.expect_exact("[r] Resolution shell")
    recording.event("m", label)
    hold(child, 1.5)
    child.send("r")
    child.expect_exact("Exit this shell to return")
    child.expect_exact("demo$ ")
    child.send("vim -Nu NONE -n -i NONE validation.py\r")
    hold(child, 1)
    child.send("\x1bggcG" + content.rstrip("\n") + "\x1b")
    hold(child, 1.5)
    child.send(":wq\r")
    child.expect_exact("demo$ ")
    child.send("git add validation.py\r")
    child.expect_exact("demo$ ")
    hold(child, 0.6)
    child.send("exit\r")
    child.expect_exact("[r] Resolution shell")
    recording.event("m", "Resolution staged | c: continue the rebase")
    hold(child, 0.8)
    child.send("c")


def record(path: Path, tig: str, root: Path) -> None:
    repo, env = prepare(root)

    with path.open("w") as stream:
        recording = Cast(stream)
        child = pexpect.spawn(tig, ["demo"], cwd=repo, env=env, encoding="utf-8", dimensions=(18, 96), timeout=15)
        child.logfile_read = recording

        try:
            child.expect_exact("Polish documentation")
            caption(child, recording, "FIXUP | Fold a correction into its original commit")
            goto(child, repo, env, "fixup! Add input validation")
            child.send("F")
            child.expect_exact("[FIXUP]")
            hold(child, 0.3)
            caption(child, recording, "F: mark this correction as the FIXUP source")
            goto(child, repo, env, "Add input validation")
            caption(child, recording, "Enter: fold the correction into this target")
            child.send("\r")
            fixed = [subject for subject in SUBJECTS if not subject.startswith("fixup!")]
            wait_history(child, repo, env, fixed)
            child.send(":view-main\r")
            caption(child, recording, "FIXUP complete | One commit, with the correction included", 1.8)

            goto(child, repo, env, "Add search command")
            child.send("M")
            child.expect_exact("[MOVE]")
            hold(child, 0.3)
            caption(child, recording, "MOVE | M: mark the commit to reposition")
            goto(child, repo, env, "Add configuration support")
            caption(child, recording, "B: place below this target (only while MOVE is active)")
            child.send("B")
            moved = list(fixed)
            moved.remove("Add search command")
            moved.insert(moved.index("Add configuration support") + 1, "Add search command")
            wait_history(child, repo, env, moved)
            child.send(":view-main\r")
            caption(child, recording, "MOVE complete | Search now appears below configuration", 1.8)

            goto(child, repo, env, "Polish documentation")
            caption(child, recording, "REWORD | R: edit the selected commit message")
            child.send("R")
            child.expect_exact("Demo: polish documentation")
            hold(child, 0.7)
            child.send("\x1bggccDocument the command-line workflow\x1b")
            hold(child, 1.8)
            child.send(":wq\r")
            reworded = [
                "Document the command-line workflow" if subject == "Polish documentation" else subject
                for subject in moved
            ]
            wait_history(child, repo, env, reworded)
            child.send(":view-main\r")
            caption(child, recording, "REWORD complete | The new message is visible in the history", 2)
            child.send("\r")
            hold(child, 0.3)
            child.send("O")
            caption(child, recording, "SIGN-OFF | +: add Signed-off-by to the selected commit")
            child.send("+")
            wait_history(child, repo, env, reworded, signed_subject="Document the command-line workflow")
            caption(child, recording, "SIGN-OFF added | The trailer is part of the commit message", 2)
            child.send(":view-main\r")

            goto(child, repo, env, "Normalize input")
            child.send("M")
            child.expect_exact("[MOVE]")
            goto(child, repo, env, "Add input validation")
            caption(child, recording, "MOVE conflict | Move this edit before the file was introduced", 2)
            child.send("B")
            resolve_conflict(child, recording, NORMALIZED_ONLY, "CONFLICT | Restore the normalized function first")
            resolve_conflict(child, recording, NORMALIZED, "REPLAY CONFLICT | Keep both validation and normalization")
            resolved = list(reworded)
            resolved.remove("Normalize input")
            resolved.insert(resolved.index("Add input validation") + 1, "Normalize input")
            wait_history(child, repo, env, resolved, signed_subject="Document the command-line workflow")
            if (repo / "validation.py").read_text() != NORMALIZED:
                raise RuntimeError("Conflict resolution did not preserve validation and normalization.")
            child.send(":view-main\r")
            caption(child, recording, "MOVE complete | Conflicts resolved, staged and continued", 2)
            caption(child, recording, "Clean up commits - including conflicts - directly in Tig", 2)
            if git(repo, env, "status", "--porcelain"):
                raise RuntimeError("The demo left unexpected working-tree changes.")
        finally:
            # Do not end the GIF with Tig's alternate-screen teardown.
            child.logfile_read = None
            child.close(force=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/assets/demo.gif")
    parser.add_argument("--tig", default="/usr/bin/tig", help="Native Tig binary, not a user wrapper")
    parser.add_argument("--agg", default="agg", help="Path to asciinema's agg renderer")
    args = parser.parse_args()

    for binary in (args.tig, args.agg, "git", "vim"):
        if shutil.which(binary) is None:
            parser.error(f"Required executable not found: {binary}")

    output = args.output.absolute()
    if output.suffix != ".gif":
        parser.error("--output must name a .gif file")

    output.parent.mkdir(parents=True, exist_ok=True)
    cast = output.with_suffix(".cast")
    with tempfile.TemporaryDirectory(prefix="tig-rebasing-demo-") as directory:
        record(cast, args.tig, Path(directory))

    subprocess.run(
        [
            args.agg,
            "--quiet",
            "--theme",
            "github-dark",
            "--font-size",
            "16",
            "--line-height",
            "1.2",
            "--fps-cap",
            "12",
            "--last-frame-duration",
            "2",
            str(cast),
            str(output),
        ],
        check=True,
    )
    print(f"Recorded {cast}\nRendered {output}")


if __name__ == "__main__":
    main()
