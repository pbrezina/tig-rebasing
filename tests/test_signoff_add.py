from pathlib import Path

import pytest

from tig_rebasing.commands.signoff_add import add
from tig_rebasing.git import commit_id, output


def test_signoff_is_added_to_selected_commit(repo: Path, tmp_path: Path) -> None:
    selected, _ = add(tmp_path, commit_id("topic~1"), "topic")
    assert "Signed-off-by: Tig Test <tig-test@example.invalid>" in output("show", "-s", "--format=%B", selected)


@pytest.mark.parametrize("current_checkout", [False, True])
def test_signoff_ignores_missing_unrelated_checkout(repo: Path, tmp_path: Path, current_checkout: bool) -> None:
    other = tmp_path / "missing worktree"
    output("worktree", "add", other, "untouched")
    moved = other.rename(tmp_path / "moved worktree")
    tip = commit_id("untouched")

    if not current_checkout:
        output("checkout", "-b", "current")
        (repo / "D").write_text("human work\n")

    selected, _ = add(tmp_path, commit_id("topic~1"), "topic")

    assert "Signed-off-by: Tig Test <tig-test@example.invalid>" in output("show", "-s", "--format=%B", selected)
    assert commit_id("untouched") == tip
    assert f"worktree {other}\0" in output("worktree", "list", "--porcelain", "-z")
    assert (moved / "D").read_text() == "D\n"
    assert not other.exists()

    if not current_checkout:
        assert output("symbolic-ref", "--short", "HEAD") == "current"
        assert commit_id("current") == tip
        assert (repo / "D").read_text() == "human work\n"
