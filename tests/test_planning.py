from pathlib import Path

import pytest

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output, repository
from tig_rebasing.models import Selection, pending
from tig_rebasing.planning import plan
from tig_rebasing.storage import write_json


def selection() -> Selection:
    return {
        "repository": repository(),
        "ref": "refs/heads/topic",
        "tip": commit_id("topic"),
        "source": commit_id("topic~1"),
        "mode": "fixup",
    }


def test_fixup_todo_keeps_target_message(repo: Path) -> None:
    state = selection()
    result = plan(state, commit_id("topic~3"))
    assert result.lines[1] == f"fixup {state['source']}"
    assert result.count == 3
    assert output("status", "--porcelain") == ""


@pytest.mark.parametrize(
    ("reverse", "direction", "index"),
    [(False, "below", 0), (False, "above", 1), (True, "below", 1), (True, "above", 0)],
)
def test_move_respects_display_order(repo: Path, reverse, direction, index: int) -> None:
    state = selection()
    state.update(mode="move", reverse=reverse)
    result = plan(state, commit_id("topic~3"), direction=direction)
    assert result.lines[index] == f"pick {state['source']}"


def test_root_rebase(repo: Path) -> None:
    state = selection()
    state.update(mode="move", source=commit_id("topic~4"))
    assert plan(state, commit_id("topic")).base is None


def test_same_target_is_rejected(repo: Path) -> None:
    state = selection()

    with pytest.raises(HistoryError, match="different target"):
        plan(state, state["source"])


def test_invalid_selection_can_be_reported(tmp_path: Path) -> None:
    write_json(tmp_path / "pending.json", {"mode": "unknown"})

    with pytest.raises(HistoryError, match="Esc to cancel"):
        pending(tmp_path)
