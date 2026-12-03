from pathlib import Path

from tig_rebasing.commands.apply import apply
from tig_rebasing.commands.select import select
from tig_rebasing.git import commit_id
from tig_rebasing.models import pending


def test_successful_apply_clears_selection(repo: Path, tmp_path: Path) -> None:
    select(tmp_path, "fixup", commit_id("topic~1"), "topic")
    assert "Fixup completed" in apply(tmp_path, commit_id("topic~3"), "topic")[1]
    assert pending(tmp_path) is None
