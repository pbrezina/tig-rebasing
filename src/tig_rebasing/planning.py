"""Build linear rebase todos without changing a checkout."""

import shlex
from dataclasses import dataclass
from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.git import ancestor, output
from tig_rebasing.models import Direction, Selection


@dataclass(frozen=True)
class RewritePlan:
    base: str | None
    lines: tuple[str, ...]
    target_index: int
    count: int


def amend_command(message: Path) -> str:
    return (
        "exec git -c core.hooksPath=/dev/null -c notes.rewrite.amend=false commit --amend "
        "--allow-empty --cleanup=whitespace -F " + shlex.quote(str(message))
    )


def linear_range(first: str, tip: str) -> tuple[str | None, list[str]]:
    parents = output("rev-list", "--parents", "-n", "1", first).split()[1:]
    base = parents[0] if parents else None
    revision = f"{base}..{tip}" if base else tip

    if output("rev-list", "--merges", revision):
        raise HistoryError("Refusing to flatten merge commits; linear history is required.")

    return base, output("rev-list", "--reverse", revision).splitlines()


def plan(
    state: Selection,
    target: str,
    message: Path | None = None,
    direction: Direction = "below",
) -> RewritePlan:
    source, tip = state["source"], state["tip"]

    if source == target:
        raise HistoryError("Choose a different target commit, or press Esc to cancel.")

    if not ancestor(target, tip):
        raise HistoryError("The target commit is not on the viewed branch.")

    if ancestor(source, target):
        first = source
    elif ancestor(target, source):
        first = target
    else:
        raise HistoryError("Both commits must belong to one linear history.")

    base, commits = linear_range(first, tip)

    if source not in commits or target not in commits:
        raise HistoryError("Both commits must belong to the rewritten history.")

    commits.remove(source)
    moving = state["mode"] == "move"
    after = (direction == "above") != state.get("reverse", False) if moving else True
    commits.insert(commits.index(target) + after, source)
    lines = []

    for commit in commits:
        action = "fixup" if commit == source and not moving else "pick"
        lines.append(f"{action} {commit}")

        if commit == source and message is not None:
            lines.append(amend_command(message))

    remaining = commits if moving else [commit for commit in commits if commit != source]
    return RewritePlan(base, tuple(lines), remaining.index(target), len(remaining))
