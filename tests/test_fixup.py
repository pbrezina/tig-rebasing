from pathlib import Path

from tests.test_planning import selection
from tig_rebasing.commands.fixup import apply
from tig_rebasing.git import commit_id, output


def test_fixup_keeps_message_and_tree(repo: Path, tmp_path: Path) -> None:
    state = selection()
    tree = output("rev-parse", "topic^{tree}")
    target = commit_id("topic~3")
    message = output("show", "-s", "--format=%B", target)
    selected, notice = apply(tmp_path, state, target)
    assert notice.startswith("Fixup completed")
    assert output("show", "-s", "--format=%B", selected) == message
    assert output("show", f"{selected}:A") == "A"
    assert output("rev-parse", "topic^{tree}") == tree
    assert commit_id("untouched") == state["tip"]
