import re
import shlex
import termios
from pathlib import Path

import pexpect

from tests.tui import TIG, Tig, environment
from tig_rebasing.git import commit_id


def test_two_native_tigs_have_independent_badges(repo: Path, tmp_path: Path) -> None:
    roots = [tmp_path / name for name in ("first", "second")]

    for root in roots:
        root.mkdir()

    first, second = (Tig(repo, root) for root in roots)

    try:
        for tig in (first, second):
            tig.goto(commit_id("topic~1"))

        first.child.send("F")
        second.child.send("M")
        a, b = first.snapshot(display=True), second.snapshot(display=True)
        assert "[FIXUP]" in a and "[MOVE]" not in a
        assert "[MOVE]" in b and "[FIXUP]" not in b
        first.quit()
        second.child.send("\x1b")
        assert "[MOVE]" not in second.snapshot(display=True)
        second.quit()
    finally:
        first.close()
        second.close()


def test_native_piped_input_is_not_intercepted(repo: Path, tmp_path: Path) -> None:
    child = pexpect.spawn(
        "/bin/sh",
        ["-c", "git log -2 | " + shlex.quote(TIG)],
        cwd=str(repo),
        env=environment(tmp_path),
        encoding="utf-8",
        timeout=15,
        dimensions=(36, 120),
    )

    try:
        child.expect("D subject")
        path = tmp_path / "pager-view"
        child.send(f":save-view {path}\r")
        child.expect(re.escape(" to " + str(path)))
        assert "View: pager" in path.read_text()
        child.send("Q")
        child.expect(pexpect.EOF)
    finally:
        child.close(force=True)


def test_terminal_is_restored_after_native_exit(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.child.send("Q")
        tig.child.expect(pexpect.EOF)
        flags = termios.tcgetattr(tig.child.child_fd)[3]
        assert flags & termios.ECHO
        assert flags & termios.ICANON
    finally:
        tig.close()


def test_suspend_resume_belongs_to_native_tig(repo: Path, tmp_path: Path) -> None:
    env = environment(tmp_path)
    env["PS1"] = "job-control-ready> "
    child = pexpect.spawn(
        "/bin/sh",
        ["-i"],
        cwd=str(repo),
        env=env,
        encoding="utf-8",
        timeout=15,
        dimensions=(36, 120),
    )

    try:
        child.expect("job-control-ready> ")
        child.send(shlex.quote(TIG) + " topic\r")
        child.expect("D subject")
        child.send("\x1a")
        child.expect("job-control-ready> ")
        child.send("fg\r")
        path = tmp_path / "resumed-view"
        child.send(f":save-view {path}\r")
        child.expect(re.escape(" to " + str(path)))
        assert "Dimensions: height=34 width=120" in path.read_text()
        child.send("Q")
        child.expect("job-control-ready> ")
        child.send("exit\r")
        child.expect(pexpect.EOF)
    finally:
        child.close(force=True)
