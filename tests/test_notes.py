import shlex
import subprocess
from pathlib import Path

import pytest

from tig_rebasing.cli import main
from tig_rebasing.git import output
from tig_rebasing.planning import amend_command


@pytest.mark.parametrize("command", ["message", "signoff-add", "signoff-remove"])
def test_message_amendments_do_not_rewrite_notes(repo: Path, tmp_path: Path, command: str) -> None:
    if command == "signoff-remove":
        output("commit", "--amend", "--signoff", "--no-edit")

    output("notes", "add", "-m", "keep this note", "HEAD")
    output("config", "notes.rewriteRef", "refs/notes/commits")
    before = output("rev-parse", "refs/notes/commits")

    if command == "message":
        message = tmp_path / "message"
        message.write_text("Amended message\n")
        subprocess.run(
            shlex.split(amend_command(message).removeprefix("exec ")),
            capture_output=True,
            check=True,
        )
    else:
        assert main([command, "--amend"]) == 0

    assert output("rev-parse", "refs/notes/commits") == before
