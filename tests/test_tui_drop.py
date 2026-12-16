import json
import re
import termios
from pathlib import Path

import pytest

from tests.tui import Tig
from tig_rebasing.git import commit_id, output


def expect_inline_confirmation(tig: Tig, source: str, subject: str, rows: int = 36) -> None:
    tig.child.expect(re.escape(f"Drop commit {source[:12]} on topic: {subject}? [y/N]"))
    output = tig.child.before + tig.child.after
    assert f"\x1b[{rows};1H" in output
    assert "\x1b[2J" not in output

    for mode in ("47", "1047", "1049"):
        assert f"\x1b[?{mode}h" not in output
        assert f"\x1b[?{mode}l" not in output

    flags = termios.tcgetattr(tig.child.child_fd)[3]
    assert not flags & (termios.ICANON | termios.ECHO)


@pytest.mark.parametrize("layout", ["main", "split", "vertical", "maximized", "split-main"])
def test_drop_preserves_layout_and_supports_subsequent_actions(repo: Path, tmp_path: Path, layout: str) -> None:
    tig = Tig(repo, tmp_path, dimensions=(36, 200 if layout == "vertical" else 120))

    try:
        tip = commit_id("topic")
        source = commit_id("topic~1")
        tig.goto(source)

        if layout != "main":
            tig.child.send("\r")
            tig.child.expect("diff")

        if layout == "maximized":
            tig.child.send("O")
        elif layout == "split-main":
            tig.child.send("\t")

        before = tig.snapshot()
        tig.child.send("D")
        expect_inline_confirmation(tig, source, "A subject")
        assert commit_id("topic") == tip
        assert not (repo / ".git/rebase-merge").exists()
        tig.child.send("y")
        # The progress screen uses cooked input until Tig regains the terminal.
        tig.child.expect(r"\[(?:main|diff)\]")
        after = tig.snapshot()
        assert re.search(r"View:.*", before)[0] == re.search(r"View:.*", after)[0]
        assert re.search(r"Dimensions:.*", before)[0] == re.search(r"Dimensions:.*", after)[0]
        assert "Ref: " + commit_id("topic") in after
        assert output("log", "--reverse", "--format=%s").splitlines() == [
            "R subject",
            "B subject",
            "C subject",
            "D subject",
        ]
        assert not (repo / "A").exists()
        assert commit_id("untouched") == tip

        # Exercise the session binding as well as the first-action bootstrap.
        tip = commit_id("topic")
        tig.child.send("D")
        expect_inline_confirmation(tig, tip, "D subject")
        tig.child.send("n")
        cancelled = tig.snapshot()
        assert re.search(r"View:.*", after)[0] == re.search(r"View:.*", cancelled)[0]
        assert re.search(r"Dimensions:.*", after)[0] == re.search(r"Dimensions:.*", cancelled)[0]
        assert commit_id("topic") == tip
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("keys", ["\r", "n", "\x1b", "\x03"])
def test_first_drop_can_be_cancelled(repo: Path, tmp_path: Path, keys: str) -> None:
    tip = commit_id("topic")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        before = tig.snapshot()
        tig.child.send("D")
        expect_inline_confirmation(tig, commit_id("topic~1"), "A subject")
        tig.child.send(keys)
        assert before.split("line[")[0] == tig.snapshot().split("line[")[0]
        assert commit_id("topic") == tip
        assert not (repo / ".git/tig-rebasing-last.json").exists()
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize(("key", "badge"), [("F", "FIXUP"), ("S", "SQUASH"), ("M", "MOVE")])
def test_drop_is_disabled_during_selection(repo: Path, tmp_path: Path, key: str, badge: str) -> None:
    tip = commit_id("topic")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send(key)
        tig.snapshot()
        tig.child.send("D")
        assert f"[{badge}]" in tig.snapshot(display=True)
        assert commit_id("topic") == tip
        assert not (repo / ".git/tig-rebasing-last.json").exists()
        tig.child.send("\x1b")
        assert f"[{badge}]" not in tig.snapshot(display=True)
        tig.quit()
    finally:
        tig.close()


def test_date_toggle_remains_accessible_before_and_after_bootstrap(repo: Path, tmp_path: Path) -> None:
    tip = commit_id("topic")
    tig = Tig(repo, tmp_path)

    def main_options(name: str) -> str:
        path = tmp_path / name
        tig.child.send(f":save-options {path}\r")
        tig.child.expect(re.escape(" to " + str(path)))
        return re.search(r"^set main-view\s+=.*", path.read_text(), re.M)[0]

    try:
        before = main_options("before-options")
        tig.child.send("\x1bd")
        toggled = main_options("toggled-options")
        assert toggled != before
        assert commit_id("topic") == tip
        tig.child.send("D")
        expect_inline_confirmation(tig, tip, "D subject")
        tig.child.send("n")
        tig.snapshot()
        assert main_options("bootstrap-options") == toggled
        tig.child.send("\x1bd")
        assert main_options("session-options") != toggled
        assert commit_id("topic") == tip
        tig.quit()
    finally:
        tig.close()


@pytest.mark.parametrize("finish", ["continue", "abort", "exit"])
def test_drop_conflicts_preserve_native_recovery(repo: Path, tmp_path: Path, finish: str) -> None:
    source = commit_id("topic~3")
    (repo / "B").write_text("dependent edit\n")
    output("add", "B")
    output("commit", "-m", "dependent")
    tip = commit_id("topic")
    untouched = commit_id("untouched")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(source)
        tig.child.send("D")
        expect_inline_confirmation(tig, source, "B subject")
        tig.child.send("y")
        tig.child.expect("REBASE PAUSED")
        tig.child.expect(r"\[c\] Continue")
        record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
        assert record["mode"] == "drop"
        assert (repo / ".git/rebase-merge").is_dir()
        assert (Path(record["operation"]) / "todo").is_file()
        (repo / "B").write_text("human resolution\n")

        if finish == "exit":
            tig.close()
            assert (repo / "B").read_text() == "human resolution\n"
            assert (repo / ".git/rebase-merge").is_dir()
            assert (Path(record["operation"]) / "todo").is_file()
            output("add", "B")
            output("rebase", "--continue")
        elif finish == "abort":
            tig.child.send("a")
            tig.child.expect("Abort rebase and discard resolution changes")
            tig.child.send("y")
            tig.snapshot()
            assert commit_id("topic") == tip
            assert (repo / "B").read_text() == "dependent edit\n"
        else:
            tig.child.send("s")
            tig.snapshot()

        assert not (repo / ".git/rebase-merge").exists()
        assert commit_id("untouched") == untouched
        assert output("status", "--porcelain") == ""

        if finish != "abort":
            assert source not in output("rev-list", "topic").splitlines()
            assert (repo / "B").read_text() == "human resolution\n"

        if finish != "exit":
            tig.quit()
    finally:
        tig.close()


def test_confirmation_tracks_resize_without_leaving_tig(repo: Path, tmp_path: Path) -> None:
    tip = commit_id("topic")
    source = commit_id("topic~1")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(source)
        tig.child.send("D")
        expect_inline_confirmation(tig, source, "A subject")
        tig.child.setwinsize(24, 60)
        expect_inline_confirmation(tig, source, "A subject", rows=24)
        assert commit_id("topic") == tip
        tig.child.send("n")
        # A short relative path keeps Tig's acknowledgement visible at 60 columns.
        tig.child.send(":save-view ../resized-view\r")
        tig.child.expect(re.escape(" to ../resized-view"))
        after = (tmp_path / "resized-view").read_text()
        assert "View: main" in after
        assert "Dimensions: height=22 width=60" in after
        assert "Ref: " + source in after
        assert commit_id("topic") == tip
        assert output("status", "--porcelain") == ""
        tig.quit()
    finally:
        tig.close()


def test_closing_tig_at_confirmation_preserves_branch(repo: Path, tmp_path: Path) -> None:
    tip = commit_id("topic")
    source = commit_id("topic~1")
    tig = Tig(repo, tmp_path)

    try:
        tig.goto(source)
        tig.child.send("D")
        expect_inline_confirmation(tig, source, "A subject")
    finally:
        tig.close()

    assert commit_id("topic") == tip
    assert output("status", "--porcelain") == ""
    assert not (repo / ".git/rebase-merge").exists()
    assert not (repo / ".git/tig-rebasing-last.json").exists()
