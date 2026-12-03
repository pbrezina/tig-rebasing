from pathlib import Path

import pytest

from tests.tui import Tig
from tig_rebasing.git import commit_id, output


def test_native_tig_selection_and_fixup(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("F")
        assert "[FIXUP]" in tig.snapshot(display=True)
        tig.goto(commit_id("topic~3"))
        tig.child.send("\r")
        assert "View: main" in tig.snapshot()
        assert "[FIXUP]" not in tig.snapshot(display=True)
        assert len(output("log", "--format=%s", "topic").splitlines()) == 4
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("key", ["c", "s"])
def test_edit_stop_can_resume(repo: Path, tmp_path: Path, key: str) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("E")
        tig.child.expect("REBASE PAUSED")
        tig.child.expect(r"\[c\] Continue")
        assert (repo / ".git/rebase-merge").is_dir()
        tig.child.send(key)
        assert "View: main" in tig.snapshot()
        assert not (repo / ".git/rebase-merge").exists()
        tig.quit()
    finally:
        tig.close()


def test_conflict_requires_confirmed_abort(repo: Path, tmp_path: Path) -> None:
    (repo / "B").write_text("dependent change\n")
    output("add", "B")
    output("commit", "-m", "dependent")
    tip = commit_id("topic")
    target = commit_id("topic~4")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(tip)
        tig.child.send("M")
        tig.snapshot()
        tig.goto(target)
        tig.child.send("\r")
        tig.child.expect("REBASE PAUSED")
        tig.child.expect(r"\[c\] Continue")
        assert "\x1b[1;36mCheckout:" in tig.child.before
        tig.child.send("a")
        tig.child.expect("Abort rebase and discard resolution changes")
        tig.child.send("n")
        tig.child.expect(r"\[c\] Continue")
        assert (repo / ".git/rebase-merge").is_dir()
        tig.child.send("a")
        tig.child.expect("Abort rebase and discard resolution changes")
        tig.child.send("y")
        assert "View: main" in tig.snapshot()
        assert commit_id("topic") == tip
        assert not (repo / ".git/rebase-merge").exists()
        tig.quit()
    finally:
        tig.close()


def test_help_as_first_action_preserves_the_screen(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        before = tig.snapshot()
        tig.child.send("\x1bOP")
        tig.child.expect("Shortcuts")
        tig.child.expect("          Enter       Apply to target")
        tig.child.expect("          Enter / B   Place below target")
        tig.child.send("q")
        after = tig.snapshot()
        assert before.split("line[")[0] == after.split("line[")[0]
        tig.quit()
    finally:
        tig.close()


def test_first_selection_in_maximized_diff_does_not_stall(repo: Path, tmp_path: Path) -> None:
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("\r")
        tig.child.expect("diff")
        tig.child.send("O")
        before = tig.snapshot()
        tig.child.send("F")
        assert before.split("line[")[0] == tig.snapshot().split("line[")[0]
        tig.child.send("\x1b")
        assert before.split("line[")[0] == tig.snapshot().split("line[")[0]
        tig.quit()
    finally:
        tig.close()
