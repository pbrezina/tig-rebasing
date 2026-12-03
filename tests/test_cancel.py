from pathlib import Path
from unittest.mock import patch

from tig_rebasing.commands.cancel import cancel
from tig_rebasing.storage import write_json


def test_cancel_needs_no_git_and_accepts_invalid_state(tmp_path: Path) -> None:
    write_json(tmp_path / "pending.json", {"invalid": "selection"})

    with patch("subprocess.run", side_effect=AssertionError("Cancellation must not run Git")):
        assert "cancelled" in cancel(tmp_path)[1]
        assert "cancelled" in cancel(tmp_path)[1]

    assert not (tmp_path / "pending.json").exists()
