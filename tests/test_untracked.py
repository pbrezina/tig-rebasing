import json
from pathlib import Path
from unittest.mock import patch

import pytest

from tests.test_planning import selection
from tig_rebasing.commands.apply import apply
from tig_rebasing.commands.drop import drop
from tig_rebasing.commands.edit import edit
from tig_rebasing.commands.reword import reword
from tig_rebasing.commands.select import select
from tig_rebasing.commands.signoff_add import add
from tig_rebasing.commands.signoff_remove import remove
from tig_rebasing.errors import HistoryError
from tig_rebasing.git import commit_id, output
from tig_rebasing.planning import plan
from tig_rebasing.rebase import rewrite
from tig_rebasing.worktrees import rebase_directory


@pytest.mark.parametrize("command", ["move", "fixup", "squash", "drop", "reword", "edit", "add", "remove"])
@pytest.mark.parametrize("linked", [False, True])
def test_all_rewrites_preserve_untracked_files(repo: Path, tmp_path: Path, command: str, linked: bool) -> None:
    if command == "remove":
        output("commit", "--amend", "--signoff", "--no-edit")

    source = commit_id("topic")
    target = commit_id("topic~3")
    untouched = commit_id("untouched")
    owner = repo

    if linked:
        output("checkout", "untouched")
        owner = tmp_path / "linked checkout"
        output("worktree", "add", owner, "topic")

    files = {"untracked": b"human work\n", "untracked directory/file\nwith newline": b"\0binary contents\xff"}

    for name, contents in files.items():
        path = owner / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)

    before = output("status", "--porcelain=v1", "-z", cwd=owner)
    message = tmp_path / "message"
    message.write_text("Updated message\n")

    with (
        patch("tig_rebasing.commands.drop.confirm", return_value=True),
        patch("tig_rebasing.commands.squash.edit_message", return_value=message),
        patch("tig_rebasing.commands.reword.edit_message", return_value=message),
    ):
        if command in ("move", "fixup", "squash"):
            select(tmp_path, command, source, "topic")
            apply(tmp_path, target, "topic")
        elif command == "edit":
            with pytest.raises(HistoryError, match="Rebase paused"):
                edit(tmp_path, source, "topic")

            assert rebase_directory(owner) is not None
            assert output("status", "--porcelain=v1", "-z", cwd=owner) == before
            output("commit", "--amend", "-m", "Edited commit", cwd=owner)
            output("rebase", "--continue", cwd=owner)
        else:
            action = {"drop": drop, "reword": reword, "add": add, "remove": remove}[command]
            action(tmp_path, source, "topic")

    for name, contents in files.items():
        assert (owner / name).read_bytes() == contents

    assert output("status", "--porcelain=v1", "-z", cwd=owner) == before
    assert commit_id("topic") != source
    assert commit_id("untouched") == untouched
    assert output("symbolic-ref", "--short", "HEAD", cwd=owner) == "topic"
    assert rebase_directory(owner) is None

    if linked:
        assert output("symbolic-ref", "--short", "HEAD") == "untouched"


@pytest.mark.parametrize("collision", ["base", "replay"])
@pytest.mark.parametrize(
    ("tracked", "untracked"),
    [("historical", "historical"), ("historical/file", "historical"), ("historical", "historical/file")],
)
def test_untracked_collisions_preserve_contents_and_recovery(
    repo: Path, tmp_path: Path, collision: str, tracked: str, untracked: str
) -> None:
    path = repo / tracked
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("historical contents\n")
    output("add", tracked)
    output("commit", "-m", "historical path")
    output("rm", tracked)
    output("commit", "-m", "remove historical path")
    output("commit", "--allow-empty", "-m", "later commit")

    path = repo / untracked
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("human work\n")
    state = selection()
    state.update(mode="move", source=commit_id("HEAD"))
    todo = plan(state, commit_id("HEAD~2" if collision == "replay" else "HEAD~1"))
    tip = commit_id("topic")
    untouched = commit_id("untouched")

    with pytest.raises(HistoryError, match=r"untracked|Rebase paused"):
        rewrite(tmp_path, state, todo)

    assert path.read_text() == "human work\n"
    assert commit_id("topic") == tip
    assert commit_id("untouched") == untouched
    record = json.loads((repo / ".git/tig-rebasing-last.json").read_text())

    if rebase_directory(repo) is not None:
        assert record["status"] == "paused"
        assert (Path(record["operation"]) / "todo").is_file()
        output("rebase", "--abort")
        assert path.read_text() == "human work\n"
        assert commit_id("topic") == tip
    else:
        assert record["status"] == "failed"
