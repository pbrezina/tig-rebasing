import json
from pathlib import Path

import pytest

from tests.test_planning import selection
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output
from tig_rebasing.planning import plan
from tig_rebasing.rebase import rewrite


def test_native_rebase_preserves_other_refs_and_tree(repo: Path, tmp_path: Path) -> None:
    state = selection()
    tree = output("rev-parse", "HEAD^{tree}")
    rewrite(tmp_path, state, plan(state, commit_id("topic~3")))
    assert commit_id("untouched") == state["tip"]
    assert output("rev-parse", "HEAD^{tree}") == tree
    assert output("status", "--porcelain") == ""
    assert len(output("log", "--format=%s", "topic").splitlines()) == 4
    assert json.loads((repo / ".git/tig-rebasing-last.json").read_text())["status"] == "completed"


def test_tip_is_rechecked_before_rebase(repo: Path, tmp_path: Path) -> None:
    state = selection()
    todo = plan(state, commit_id("topic~3"))
    output("commit", "--allow-empty", "-m", "racing commit")

    with pytest.raises(HistoryError, match="branch changed"):
        rewrite(tmp_path, state, todo, owner=repo)


def test_headless_conflict_retains_native_recovery(repo: Path, tmp_path: Path) -> None:
    (repo / "B").write_text("dependent edit\n")
    output("add", "B")
    output("commit", "-m", "dependent")
    state = selection()
    state.update(mode="move", source=commit_id("HEAD"))
    todo = plan(state, commit_id("topic~4"))

    with pytest.raises(HistoryError, match="Rebase paused"):
        rewrite(tmp_path, state, todo)

    assert (repo / ".git/rebase-merge").is_dir()
    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())
    assert record["status"] == "paused"
    assert (Path(record["operation"]) / "todo").is_file()
    assert commit_id("topic") == state["tip"]
    output("rebase", "--abort")
