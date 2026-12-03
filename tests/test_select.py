from pathlib import Path

from tig_rebasing.commands.select import select
from tig_rebasing.git import commit_id, output
from tig_rebasing.models import pending


def test_select_is_display_only_and_can_toggle(repo: Path, tmp_path: Path) -> None:
    refs = output("show-ref")
    source = commit_id("topic~1")
    assert "FIXUP selected" in select(tmp_path, "fixup", source, "topic")[1]
    assert pending(tmp_path)["source"] == source
    assert output("show-ref") == refs
    assert "cancelled" in select(tmp_path, "fixup", source, "topic")[1]
    assert pending(tmp_path) is None


def test_selecting_another_mode_replaces_source(repo: Path, tmp_path: Path) -> None:
    source = commit_id("topic~1")
    select(tmp_path, "fixup", source, "topic")
    select(tmp_path, "move", source, "topic")
    assert pending(tmp_path)["mode"] == "move"
