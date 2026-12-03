from pathlib import Path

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
