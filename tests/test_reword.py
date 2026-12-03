from pathlib import Path
from unittest.mock import patch

from tig_rebasing.commands.reword import reword
from tig_rebasing.git import commit_id, output


def test_reword_changes_only_message(repo: Path, tmp_path: Path) -> None:
    tree = output("rev-parse", "topic^{tree}")
    message = tmp_path / "message"
    message.write_text("New message\n")

    with patch("tig_rebasing.commands.reword.edit_message", return_value=message):
        selected, notice = reword(tmp_path, commit_id("topic~1"), "topic")

    assert notice == "Commit message updated"
    assert output("show", "-s", "--format=%B", selected) == "New message"
    assert output("rev-parse", "topic^{tree}") == tree
