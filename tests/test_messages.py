import contextlib
from pathlib import Path
from unittest.mock import patch

import pytest

from tig_rebasing.errors import Cancelled
from tig_rebasing.messages import edit_message


@pytest.mark.parametrize("saved", [False, True])
def test_unsaved_or_empty_message_cancels(repo: Path, tmp_path: Path, saved: bool) -> None:
    def editor(*args, **kwargs) -> int:
        if saved:
            (tmp_path / "message").write_text("  \n")

        return 0

    with (
        open("/dev/null", "r+b") as terminal,
        patch(
            "tig_rebasing.messages.cooked_terminal", return_value=contextlib.nullcontext(terminal)
        ),
        patch("tig_rebasing.messages.subprocess.call", side_effect=editor),
        pytest.raises(Cancelled),
    ):
        edit_message(tmp_path, "topic~3", "topic~1")
