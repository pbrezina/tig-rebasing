from pathlib import Path

import pytest

from tests.test_planning import selection
from tig_rebasing.commands.move import apply
from tig_rebasing.git import commit_id, output


@pytest.mark.parametrize(
    ("reverse", "direction", "expected"),
    [
        (False, "below", ["R", "A", "B", "C", "D"]),
        (False, "above", ["R", "B", "A", "C", "D"]),
        (True, "below", ["R", "B", "A", "C", "D"]),
        (True, "above", ["R", "A", "B", "C", "D"]),
    ],
)
def test_move_order(repo: Path, tmp_path: Path, reverse, direction, expected) -> None:
    state = selection()
    state.update(mode="move", reverse=reverse)
    apply(tmp_path, state, commit_id("topic~3"), direction)
    subjects = output("log", "--reverse", "--format=%s").splitlines()
    assert subjects == [name + " subject" for name in expected]
