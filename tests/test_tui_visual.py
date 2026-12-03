"""Ported visual and keyboard regressions from the original dotfile helpers."""

import os
import re
import sys
from pathlib import Path

import pytest

from tests.tui import Tig, environment
from tig_rebasing.git import commit_id, output


@pytest.mark.parametrize("mode,key", [("FIXUP", "F"), ("SQUASH", "S"), ("MOVE", "M")])
@pytest.mark.parametrize("layout", ["main", "split", "vertical", "maximized", "split-main"])
def test_badges_cancel_and_layout(
    repo: Path, tmp_path: Path, mode: str, key: str, layout: str
) -> None:
    tig = Tig(repo, tmp_path, dimensions=(36, 200 if layout == "vertical" else 120))

    try:
        tig.goto(commit_id("topic~1"))

        if layout != "main":
            tig.child.send("\r")
            tig.child.expect("diff")

        if layout == "maximized":
            tig.child.send("O")
        elif layout == "split-main":
            tig.child.send("\t")

        before = tig.snapshot()
        tig.child.send(key)
        armed = tig.snapshot()
        assert before.split("line[")[0] == armed.split("line[")[0]
        if layout != "maximized":
            assert f"[{mode}]" in tig.snapshot(display=True)
        tig.child.send("\x1b")
        cancelled = tig.snapshot()
        assert before.split("line[")[0] == cancelled.split("line[")[0]
        assert f"[{mode}]" not in tig.snapshot(display=True)
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize(
    "reverse,key,expected",
    [
        (False, "\r", ["R", "A", "B", "C", "D"]),
        (False, "B", ["R", "A", "B", "C", "D"]),
        (False, "U", ["R", "B", "A", "C", "D"]),
        (True, "\r", ["R", "B", "A", "C", "D"]),
        (True, "B", ["R", "B", "A", "C", "D"]),
        (True, "U", ["R", "A", "B", "C", "D"]),
    ],
)
def test_move_keys(
    repo: Path, tmp_path: Path, reverse: bool, key: str, expected: list[str]
) -> None:
    tig = Tig(repo, tmp_path, args=["--reverse", "topic"] if reverse else None)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("M")
        tig.snapshot()
        tig.goto(commit_id("topic~3"))
        tig.child.send(key)
        tig.snapshot()
        assert output("log", "--reverse", "--format=%s").splitlines() == [
            name + " subject" for name in expected
        ]
        tig.quit()
    finally:
        tig.close()


def test_order_changed_after_selection(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("M")
        tig.snapshot()
        tig.child.send(":set commit-order = reverse\r")
        tig.snapshot()
        tig.goto(commit_id("topic~3"))
        tig.child.send("\r")
        tig.snapshot()
        assert output("log", "--reverse", "--format=%s").splitlines()[1:3] == [
            "B subject",
            "A subject",
        ]
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("focus", ["main", "diff"])
def test_apply_in_vertical_split(repo: Path, tmp_path: Path, focus: str) -> None:
    tig = Tig(repo, tmp_path, dimensions=(36, 200))

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("\r")
        tig.child.expect("diff")
        before = tig.snapshot()
        tig.child.send("F")
        tig.snapshot()
        tig.child.send("JJ")
        assert "Ref: " + commit_id("topic~3") in tig.snapshot()

        if focus == "main":
            tig.child.send("\t")
            before = tig.snapshot()

        tig.child.send("\r")
        after = tig.snapshot()
        assert re.search(r"Dimensions:.*", before)[0] == re.search(r"Dimensions:.*", after)[0]
        assert "View: " + focus in after
        assert len(output("log", "--format=%s").splitlines()) == 4
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize(
    "keys,accepted",
    [
        ("\x1b:q!\r", False),
        ("\x1b:cq\r", False),
        ("\x1bggdG:wq\r", False),
        ("\x1bggcG   \x1b:wq\r", False),
        ("\x1b:wq\r", True),
        ("\x1bggcGEdited with Vim\x1b:wq\r", True),
    ],
)
def test_real_vim_squash_cancellation(
    repo: Path, tmp_path: Path, keys: str, accepted: bool
) -> None:
    env = environment(tmp_path)
    env["GIT_EDITOR"] = "vim -Nu NONE -n"
    tip = commit_id("topic")
    tig = Tig(repo, tmp_path, env=env)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("S")
        tig.snapshot()
        tig.goto(commit_id("topic~3"))
        tig.child.send("\r")
        tig.child.expect("A body")
        assert "Rebase in progress" not in tig.child.before
        tig.child.send(keys)
        tig.child.expect(r"\[main\]")
        assert "[SQUASH]" not in tig.snapshot(display=True)
        assert (commit_id("topic") != tip) == accepted
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


def install_git_delay(root: Path, env: dict[str, str], *, fail: bool = False) -> None:
    import shutil

    directory = root / "bin"
    directory.mkdir()
    real_git = shutil.which("git")
    shim = directory / "git"
    shim.write_text(
        f"#!{sys.executable}\nimport os, sys, time\n"
        "if 'rebase' in sys.argv and '-i' in sys.argv:\n"
        "    time.sleep(0.3)\n"
        + ("    sys.exit('Simulated rebase failure')\n" if fail else "")
        + f"os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n"
    )
    shim.chmod(0o700)
    env["PATH"] = str(directory) + os.pathsep + env["PATH"]


@pytest.mark.parametrize("key", ["F", "R"])
def test_centered_progress_and_real_steps(repo: Path, tmp_path: Path, key: str) -> None:
    env = environment(tmp_path)
    install_git_delay(tmp_path, env)
    env["GIT_EDITOR"] = "vim -Nu NONE -n"
    tig = Tig(repo, tmp_path, env=env)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send(key)

        if key == "F":
            tig.snapshot()
            tig.goto(commit_id("topic~3"))
            tig.child.send("\r")
        else:
            tig.child.expect("A body")
            assert "Rebase in progress" not in tig.child.before
            assert "\x1b7\x1b(B" not in tig.child.before
            tig.child.send("\x1bggcGReworded message\x1b:wq\r")

        tig.child.expect("Rebase in progress")
        tig.child.expect(r"\d+\.\ds elapsed")
        tig.child.expect(r"Step \d+ of \d+")
        assert "Dimensions: height=34 width=120" in tig.snapshot()
        tig.quit()
    finally:
        tig.close()


def test_help_preserves_pending_selection_and_split(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("\r")
        tig.child.expect("diff")
        tig.child.send("F")
        before = tig.snapshot()
        tig.child.send("\x1bOP")
        tig.child.expect("Shortcuts")
        tig.child.expect("          U           Place above target")
        tig.child.send("\x1b")
        after = tig.snapshot()
        assert before.split("line[")[0] == after.split("line[")[0]
        assert "[FIXUP]" in tig.snapshot(display=True)
        tig.child.send("\x1b")
        tig.snapshot()
        tig.quit()
    finally:
        tig.close()


def test_resize_and_rapid_cancellation_have_no_footer(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))

        for _ in range(3):
            tig.child.send("F\x1b")
            assert "[FIXUP]" not in tig.snapshot(display=True)
            assert "\x1b7\x1b(B" not in tig.child.before

        tig.child.setwinsize(40, 132)
        assert "Dimensions: height=38 width=132" in tig.snapshot()
        tig.quit()
    finally:
        tig.close()


def test_first_reword_and_signoff_keep_maximized_diff(repo: Path, tmp_path: Path) -> None:
    env = environment(tmp_path)
    env["GIT_EDITOR"] = "vim -Nu NONE -n"
    tig = Tig(repo, tmp_path, env=env)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("\r")
        tig.child.expect("diff")
        tig.child.send("O")
        before = tig.snapshot()
        tig.child.send("R")
        tig.child.expect("A body")
        tig.child.send("\x1bggcGReworded in diff\x1b:wq\r")
        tig.child.expect(r"\[diff\]")
        after = tig.snapshot()
        assert re.search(r"Dimensions:.*", before)[0] == re.search(r"Dimensions:.*", after)[0]
        assert "View: diff" in after
        tig.child.send("+")
        assert "View: diff" in tig.snapshot()
        assert "Signed-off-by:" in output("log", "--format=%B")
        tig.child.send("-")
        assert "View: diff" in tig.snapshot()
        assert "Signed-off-by:" not in output("log", "--format=%B")
        tig.child.send("\x1b[15~")
        tig.snapshot()
        tig.quit()
    finally:
        tig.close()
