"""Typed selection metadata shared by commands and the badge provider."""

import json
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

from tig_rebasing.errors import HistoryError

Mode = Literal["fixup", "squash", "move", "reword", "edit", "add", "remove"]
Direction = Literal["below", "above"]
MODES = {"fixup": "FIXUP", "squash": "SQUASH", "move": "MOVE"}


class Selection(TypedDict):
    repository: str
    ref: str
    tip: str
    source: str
    mode: Mode
    reverse: NotRequired[bool]
    target: NotRequired[str]


def pending(session: Path) -> Selection | None:
    path = session / "pending.json"

    if not path.exists():
        return None

    try:
        value = json.loads(path.read_text())
        required = ("repository", "ref", "tip", "source", "mode")

        if not isinstance(value, dict) or any(
            not isinstance(value.get(key), str) for key in required
        ):
            raise ValueError("Invalid selection fields")

        if value["mode"] not in MODES or not isinstance(value.get("reverse", False), bool):
            raise ValueError("Invalid selection mode or display order")

        return cast(Selection, value)
    except (ValueError, TypeError) as error:
        raise HistoryError("Invalid history selection; press Esc to cancel it.") from error
