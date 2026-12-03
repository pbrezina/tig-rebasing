from pathlib import Path
from unittest.mock import patch

from tests.test_planning import selection
from tig_rebasing.commands.squash import apply
from tig_rebasing.git import commit_id, output


def test_squash_uses_saved_message(repo: Path, tmp_path: Path) -> None:
    state = selection()
    state["mode"] = "squash"
    message = tmp_path / "message"
    message.write_text("Combined subject\n\nCombined body\n")

    with patch("tig_rebasing.commands.squash.edit_message", return_value=message):
        selected, notice = apply(tmp_path, state, commit_id("topic~3"))

    assert notice.startswith("Squash completed")
    assert output("show", "-s", "--format=%B", selected) == "Combined subject\n\nCombined body"
    assert output("show", f"{selected}:A") == "A"
