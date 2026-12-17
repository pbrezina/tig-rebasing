import signal
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from tig_rebasing.cli import main
from tig_rebasing.commands.apply import apply
from tig_rebasing.commands.select import select
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output


def test_failed_bootstrap_never_continues_with_stale_bindings(repo: Path) -> None:
    with (
        patch("tig_rebasing.commands.bootstrap.run", side_effect=HistoryError("handoff failed")),
        patch("tig_rebasing.cli.owning_tig", return_value=Mock(pid=12345)),
        patch("tig_rebasing.cli.os.kill") as kill,
    ):
        assert main(["bootstrap", "help", "HEAD", "topic", "main"]) == 1

    kill.assert_called_once_with(12345, signal.SIGTERM)


@pytest.mark.parametrize("staged", [False, True])
def test_refusal_preserves_dirty_files(repo: Path, tmp_path: Path, staged: bool) -> None:
    select(tmp_path, "fixup", commit_id("topic~1"), "topic")
    tip = commit_id("topic")
    (repo / "B").write_text("human work\n")

    if staged:
        output("add", "B")

    with pytest.raises(HistoryError, match="must be clean"):
        apply(tmp_path, commit_id("topic~3"), "topic")

    assert (repo / "B").read_text() == "human work\n"
    assert commit_id("topic") == tip


def test_merge_history_is_refused(repo: Path, tmp_path: Path) -> None:
    output("checkout", "-b", "side", "topic~2")
    output("commit", "--allow-empty", "-m", "side")
    output("checkout", "topic")
    output("merge", "--no-ff", "side", "-m", "merge")
    select(tmp_path, "fixup", commit_id("topic~1"), "topic")
    tip = commit_id("topic")

    with pytest.raises(HistoryError, match="linear history"):
        apply(tmp_path, commit_id("topic~3"), "topic")

    assert commit_id("topic") == tip


@pytest.mark.parametrize("root_source", [False, True])
def test_root_history_rewrites(repo: Path, tmp_path: Path, root_source: bool) -> None:
    source = commit_id("topic~4" if root_source else "topic~1")
    target = commit_id("topic" if root_source else "topic~4")
    select(tmp_path, "move" if root_source else "fixup", source, "topic")
    apply(tmp_path, target, "topic")
    assert output("status", "--porcelain") == ""
    assert len(output("log", "--format=%s").splitlines()) == (5 if root_source else 4)
