"""Shared selection validation, independent of a particular rewrite command."""

from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import ancestor, commit_id, local_branch, repository
from tig_rebasing.models import Mode, Selection, pending


def create_state(mode: Mode, commit: str, head: str, reverse: bool = False) -> Selection:
    ref = local_branch(head)
    source, tip = commit_id(commit), commit_id(ref)

    if not ancestor(source, tip):
        raise HistoryError("The selected commit is not on the viewed branch.")

    return {
        "repository": repository(),
        "ref": ref,
        "tip": tip,
        "source": source,
        "mode": mode,
        "reverse": reverse,
    }


def selected_target(
    session: Path, commit: str, head: str, reverse: bool | None = None
) -> tuple[Selection, str]:
    state = pending(session)

    if state is None:
        raise HistoryError("No history operation is selected.")

    if reverse is not None:
        state["reverse"] = reverse

    if state["repository"] != repository() or state["ref"] != local_branch(head):
        raise HistoryError("Return to the selected branch, or cancel and select again.")

    if commit_id(state["ref"]) != state["tip"]:
        raise HistoryError("The branch changed since selection; cancel and select again.")

    target = commit_id(commit)
    state["target"] = target
    return state, target
