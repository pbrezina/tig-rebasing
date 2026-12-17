import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from tig_rebasing.commands.drop import confirm, drop
from tig_rebasing.commands.select import select
from tig_rebasing.errors import Cancelled, HistoryError
from tig_rebasing.git import commit_id, output


@pytest.fixture
def confirmation():
    with patch("tig_rebasing.commands.drop.confirm", return_value=True) as prompt:
        yield prompt


@pytest.mark.parametrize("accepted", [False, True])
def test_confirmation_identifies_commit_and_branch(repo: Path, accepted: bool) -> None:
    source = commit_id("topic~1")

    with patch("tig_rebasing.commands.drop.confirm_inline", return_value=accepted) as prompt:
        assert confirm(source, "refs/heads/topic") == accepted

    prompt.assert_called_once_with(f"Drop commit {source[:12]} on topic: A subject?")


def test_confirmation_sanitizes_terminal_text(repo: Path) -> None:
    with (
        patch("tig_rebasing.commands.drop.output", return_value="subject\x1b[31m\ninjected"),
        patch("tig_rebasing.commands.drop.confirm_inline", return_value=False) as prompt,
    ):
        assert not confirm("a" * 40, "refs/heads/topic\x1b[31m")

    text = prompt.call_args.args[0]
    assert "\x1b" not in text
    assert "subject?[31m?injected" in text
    assert "on topic?[31m" in text


@pytest.mark.parametrize(
    ("revision", "removed", "selected_subject"),
    [("topic~1", "A", "D subject"), ("topic", "D", "A subject"), ("topic~4", "R", "B subject")],
)
def test_drop_middle_tip_and_root(
    repo: Path, tmp_path: Path, confirmation: Mock, revision: str, removed: str, selected_subject: str
) -> None:
    tip = commit_id("topic")
    source = commit_id(revision)
    selected, notice = drop(tmp_path, source, "topic")

    confirmation.assert_called_once_with(source, "refs/heads/topic")
    assert notice == "Commit dropped"
    assert output("show", "-s", "--format=%s", selected) == selected_subject
    assert output("log", "--reverse", "--format=%s", "topic").splitlines() == [
        f"{name} subject" for name in ("R", "B", "C", "A", "D") if name != removed
    ]
    assert set(output("ls-tree", "--name-only", "topic").splitlines()) == set("RBCAD") - {removed}
    assert not (repo / removed).exists()
    assert commit_id("untouched") == tip
    assert output("status", "--porcelain") == ""
    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
    assert record["mode"] == "drop"
    assert record["status"] == "completed"
    assert record["tip"] == tip
    assert record["new_tip"] == commit_id("topic")
    assert not Path(record["operation"]).exists()


@pytest.mark.parametrize("other_branch", [False, True])
def test_cancellation_makes_no_checkout_or_history_changes(
    repo: Path, tmp_path: Path, confirmation: Mock, other_branch: bool
) -> None:
    tip = commit_id("topic")
    confirmation.return_value = False

    if other_branch:
        output("checkout", "-b", "current")
        (repo / "D").write_text("unrelated edits\n")

    worktrees = output("worktree", "list", "--porcelain")
    status = output("status", "--porcelain")

    with pytest.raises(Cancelled, match="Drop cancelled"):
        drop(tmp_path, commit_id("topic~1"), "topic")

    assert commit_id("topic") == tip
    assert output("worktree", "list", "--porcelain") == worktrees
    assert output("status", "--porcelain") == status
    assert not (repo / ".git/tig-rebasing-last.json").exists()
    assert not list((repo / ".git").glob("tig-rebasing-operation-*"))


def test_only_commit_is_refused(repo: Path, tmp_path: Path, confirmation: Mock) -> None:
    output("checkout", "-b", "single", "topic~4")
    source = commit_id("single")

    with pytest.raises(HistoryError, match="only commit"):
        drop(tmp_path, source, "single")

    confirmation.assert_not_called()
    assert commit_id("single") == source
    assert (repo / "R").read_text() == "R\n"
    assert output("status", "--porcelain") == ""


@pytest.mark.parametrize("staged", [False, True])
def test_dirty_checkout_is_refused(repo: Path, tmp_path: Path, confirmation: Mock, staged: bool) -> None:
    tip = commit_id("topic")
    (repo / "D").write_text("human work\n")

    if staged:
        output("add", "D")

    with pytest.raises(HistoryError, match="must be clean"):
        drop(tmp_path, commit_id("topic~1"), "topic")

    confirmation.assert_not_called()
    assert (repo / "D").read_text() == "human work\n"
    assert commit_id("topic") == tip


def test_merge_is_not_flattened(repo: Path, tmp_path: Path, confirmation: Mock) -> None:
    output("checkout", "-b", "side", "topic~2")
    output("commit", "--allow-empty", "-m", "side")
    output("checkout", "topic")
    output("merge", "--no-ff", "side", "-m", "merge")
    tip = commit_id("topic")

    with pytest.raises(HistoryError, match="linear history"):
        drop(tmp_path, tip, "topic")

    confirmation.assert_not_called()
    assert commit_id("topic") == tip
    assert len(output("rev-list", "--parents", "-n", "1", "topic").split()) == 3


def test_commit_outside_viewed_branch_is_refused(repo: Path, tmp_path: Path, confirmation: Mock) -> None:
    output("checkout", "-b", "side", "topic~2")
    output("commit", "--allow-empty", "-m", "side")
    source = commit_id("side")
    output("checkout", "topic")
    tip = commit_id("topic")

    with pytest.raises(HistoryError, match="not on the viewed branch"):
        drop(tmp_path, source, "topic")

    confirmation.assert_not_called()
    assert commit_id("topic") == tip


def test_pending_selection_must_be_cancelled_first(repo: Path, tmp_path: Path, confirmation: Mock) -> None:
    source = commit_id("topic~1")
    select(tmp_path, "move", source, "topic")
    pending = (tmp_path / "pending.json").read_bytes()
    tip = commit_id("topic")

    with pytest.raises(HistoryError, match="Esc first"):
        drop(tmp_path, source, "topic")

    confirmation.assert_not_called()
    assert commit_id("topic") == tip
    assert (tmp_path / "pending.json").read_bytes() == pending


@pytest.mark.parametrize("change", ["commit", "dirty", "checkout"])
def test_checkout_is_revalidated_after_confirmation(
    repo: Path, tmp_path: Path, confirmation: Mock, change: str
) -> None:
    tip = commit_id("topic")

    def race(commit: str, ref: str) -> bool:
        if change == "commit":
            output("commit", "--allow-empty", "-m", "concurrent commit")
        elif change == "dirty":
            (repo / "D").write_text("concurrent edits\n")
        else:
            output("checkout", "untouched")
        return True

    confirmation.side_effect = race

    with pytest.raises(HistoryError, match=r"branch changed|must be clean"):
        drop(tmp_path, commit_id("topic~1"), "topic")

    assert not (repo / ".git/rebase-merge").exists()
    assert not list((repo / ".git").glob("tig-rebasing-operation-*"))

    if change == "commit":
        assert commit_id("topic~1") == tip
        assert output("log", "-1", "--format=%s") == "concurrent commit"
    else:
        assert commit_id("topic") == tip

    if change == "dirty":
        assert (repo / "D").read_text() == "concurrent edits\n"
    elif change == "checkout":
        assert output("symbolic-ref", "--short", "HEAD") == "untouched"


@pytest.mark.parametrize("existing", [False, True])
def test_other_branch_uses_retained_worktree(repo: Path, tmp_path: Path, confirmation: Mock, existing: bool) -> None:
    tip = commit_id("topic")
    source = commit_id("topic~1")
    output("checkout", "-b", "current")
    (repo / "D").write_text("unrelated edits\n")
    other = tmp_path / "linked worktree"

    if existing:
        output("worktree", "add", other, "topic")

    drop(tmp_path, source, "topic")
    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
    owner = Path(record["checkout"])
    assert owner != repo

    if existing:
        assert owner == other

    assert owner.is_dir()
    assert output("symbolic-ref", "--short", "HEAD", cwd=owner) == "topic"
    assert not (owner / "A").exists()
    assert output("status", "--porcelain", cwd=owner) == ""
    assert output("symbolic-ref", "--short", "HEAD") == "current"
    assert (repo / "D").read_text() == "unrelated edits\n"
    assert commit_id("current") == commit_id("untouched") == tip


def test_repeated_conflicts_can_continue_without_session(repo: Path, tmp_path: Path, confirmation: Mock) -> None:
    source = commit_id("topic~3")
    untouched = commit_id("untouched")

    for subject in ("first dependent", "second dependent"):
        (repo / "B").write_text(subject + "\n")
        output("add", "B")
        output("commit", "-m", subject)

    session = tmp_path / "session"
    session.mkdir()

    with pytest.raises(HistoryError, match="Rebase paused"):
        drop(session, source, "topic")

    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
    assert record["status"] == "paused"
    assert record["mode"] == "drop"
    todo = Path(record["operation"]) / "todo"
    assert todo.read_text().startswith(f"drop {source}\n")
    session.rename(tmp_path / "expired-session")
    (repo / "B").write_text("human resolution\n")
    output("add", "B")

    with pytest.raises(HistoryError):
        output("rebase", "--continue")

    assert (repo / ".git/rebase-merge").is_dir()
    assert output("ls-files", "-u")
    assert todo.is_file()
    (repo / "B").write_text("final resolution\n")
    output("add", "B")
    output("rebase", "--continue")
    assert not (repo / ".git/rebase-merge").exists()
    assert source not in output("rev-list", "topic").splitlines()
    assert output("show", "topic:B") == "final resolution"
    assert len(output("rev-list", "topic").splitlines()) == 6
    assert commit_id("untouched") == untouched
    assert output("status", "--porcelain") == ""
