"""Interactive controls for the native rebase paused in its real checkout."""

from pathlib import Path

from tig_rebasing.commands.abort import abort, confirm
from tig_rebasing.commands.resume import stage_all
from tig_rebasing.commands.shell import resolution_shell
from tig_rebasing.dialogs import read_key, render_pause, screen, show_help
from tig_rebasing.errors import HistoryError
from tig_rebasing.rebase import PauseInfo, PauseResult
from tig_rebasing.worktrees import conflicting_files, rebase_directory


def pause(info: PauseInfo, error: str = "") -> PauseResult:
    owner = Path(info["checkout"])

    with screen() as terminal:
        while rebase_directory(owner) is not None:
            files = conflicting_files(owner)
            render_pause(terminal, info, files, not files, error)
            key = read_key(terminal)

            if key == "help":
                show_help(terminal, paused=True)
            elif key == "r":
                resolution_shell(terminal, owner)
                error = ""
            elif key == "a":
                if confirm(terminal):
                    result = abort(owner, confirmed=True)

                    if result.returncode == 0:
                        return "aborted"

                    error = result.stderr.strip() or result.stdout.strip() or "Abort failed."
            elif key in ("c", "s"):
                if key == "s":
                    try:
                        stage_all(owner)
                    except HistoryError as cause:
                        error = str(cause)
                        continue

                return "continue"

    return "finished"
