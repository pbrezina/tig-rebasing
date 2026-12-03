from pathlib import Path
from unittest.mock import patch

import pytest

from tig_rebasing.commands.abort import abort
from tig_rebasing.errors import HistoryError


def test_abort_cannot_run_without_confirmation(repo: Path) -> None:
    with (
        patch("tig_rebasing.commands.abort.git") as git,
        pytest.raises(HistoryError, match="confirmation"),
    ):
        abort(repo, confirmed=False)

    git.assert_not_called()
