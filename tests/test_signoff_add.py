from pathlib import Path

from tig_rebasing.commands.signoff_add import add
from tig_rebasing.git import commit_id, output


def test_signoff_is_added_to_selected_commit(repo: Path, tmp_path: Path) -> None:
    selected, _ = add(tmp_path, commit_id("topic~1"), "topic")
    assert "Signed-off-by: Tig Test <tig-test@example.invalid>" in output(
        "show", "-s", "--format=%B", selected
    )
