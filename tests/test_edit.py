from pathlib import Path

import pytest

from tig_rebasing.commands.edit import edit
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output


def test_edit_is_a_real_native_stop(repo: Path, tmp_path: Path) -> None:
    source = commit_id("topic~1")

    with pytest.raises(HistoryError, match="Rebase paused"):
        edit(tmp_path, source, "topic")

    assert (repo / ".git/rebase-merge").is_dir()
    assert output("log", "-1", "--format=%s") == "A subject"
    output("rebase", "--abort")
