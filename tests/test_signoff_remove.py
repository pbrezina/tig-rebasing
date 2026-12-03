from pathlib import Path

from tig_rebasing.commands.signoff_remove import remove
from tig_rebasing.git import commit_id, output


def test_signoff_is_removed_without_changing_other_text(repo: Path, tmp_path: Path) -> None:
    output("commit", "--amend", "--signoff", "--no-edit")
    before = output("log", "-1", "--format=%B")
    selected, _ = remove(tmp_path, commit_id("topic"), "topic")
    message = output("show", "-s", "--format=%B", selected)
    assert "Signed-off-by:" not in message
    assert before.startswith(message)
