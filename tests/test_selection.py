from pathlib import Path

import pytest

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output
from tig_rebasing.selection import create_state, selected_target
from tig_rebasing.storage import write_json


def test_selection_records_branch_tip(repo: Path) -> None:
    state = create_state("fixup", commit_id("HEAD~1"), "topic")
    assert state["tip"] == commit_id("topic")
    assert state["ref"] == "refs/heads/topic"


def test_selection_rejects_a_changed_tip(repo: Path, tmp_path: Path) -> None:
    state = create_state("fixup", commit_id("HEAD~1"), "topic")
    write_json(tmp_path / "pending.json", state)
    output("commit", "--allow-empty", "-m", "new commit")

    with pytest.raises(HistoryError, match="changed since selection"):
        selected_target(tmp_path, commit_id("topic~3"), "topic")
