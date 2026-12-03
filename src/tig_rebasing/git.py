"""Small, explicit Git subprocess boundary."""

import os
import subprocess
from collections.abc import Mapping
from pathlib import Path

from tig_rebasing.errors import HistoryError

REPOSITORY_ENV = (
    "GIT_DIR",
    "GIT_COMMON_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_SHALLOW_FILE",
)


def worktree_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Let an explicitly selected checkout discover its own index and Git dir."""
    result = dict(os.environ if env is None else env)

    for name in REPOSITORY_ENV:
        result.pop(name, None)

    return result


def git(
    *args: str | Path,
    cwd: str | Path | None = None,
    check: bool = True,
    env: Mapping[str, str] | None = None,
    input: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Capture Git output, without interpolating repository data into a shell."""
    result = subprocess.run(
        ["git", *map(str, args)],
        cwd=cwd,
        env=worktree_env(env) if cwd is not None else env,
        input=input,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        capture_output=True,
        check=False,
    )

    if check and result.returncode:
        raise HistoryError(result.stderr.strip() or result.stdout.strip() or "Git failed.")

    return result


def output(*args: str | Path, cwd: str | Path | None = None) -> str:
    return git(*args, cwd=cwd).stdout.rstrip("\n")


def repository() -> str:
    return output("rev-parse", "--path-format=absolute", "--git-common-dir")


def local_branch(head: str) -> str:
    ref = output("rev-parse", "--symbolic-full-name", "--verify", "--end-of-options", head)

    if not ref.startswith("refs/heads/"):
        raise HistoryError("Open Tig on a single local branch, not a tag or detached commit.")

    return ref


def commit_id(value: str) -> str:
    return output("rev-parse", "--verify", "--end-of-options", f"{value}^{{commit}}")


def ancestor(commit: str, tip: str) -> bool:
    result = git("merge-base", "--is-ancestor", commit, tip, check=False)

    if result.returncode not in (0, 1):
        raise HistoryError(result.stderr.strip())

    return result.returncode == 0
