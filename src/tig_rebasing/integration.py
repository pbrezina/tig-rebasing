"""Tig scripts and bindings, preserving the existing layout and key behavior."""

import os
import re
from collections.abc import Sequence
from pathlib import Path

from tig_rebasing.errors import HistoryError
from tig_rebasing.models import MODES, pending
from tig_rebasing.paths import helper_argv
from tig_rebasing.terminal import cooked_terminal, safe

SINGLE_COMMANDS = (
    ("+", "signoff-add"),
    ("-", "signoff-remove"),
    ("R", "reword"),
    ("E", "edit"),
)


def quoted(value: object) -> str:
    value = str(value)

    if any(char in value for char in '\n\r"#'):
        raise HistoryError("Tig command arguments cannot contain double quotes, #, or newlines.")

    return f'"{value}"'


def config_path(value: Path) -> str:
    """Prompt source/save commands do not unquote paths in Tig 2.6.1."""
    text = str(value)

    if re.search(r"""[\s#"']""", text):
        raise HistoryError("Tig session/configuration paths cannot contain whitespace or quotes.")

    return text


def helper_command() -> str:
    return " ".join(quoted(arg) for arg in helper_argv())


def write_script(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n")


def write_session_scripts(session: Path) -> None:
    helper = helper_command()

    for view in ("main", "diff"):
        for mode in (*MODES, "cancel"):
            command = "cancel" if mode == "cancel" else f"select {mode}"
            write_script(
                session / f"{mode}-{view}.tig",
                [
                    f":save-options {config_path(session / 'options')}",
                    f":save-view {config_path(session / 'view')}",
                    ":set refresh-mode = manual",
                    f':exec +{helper} {command} "%(commit)" "%(head)" {view}',
                    f":source {config_path(session / 'bindings.tigrc')}",
                    "<F14>",
                    "<F15>",
                    "<F11>",
                    "<F10>",
                    "<F9>",
                    "<F16>",
                    f":source {config_path(session / 'restore-options.tigrc')}",
                ],
            )

    for name, command, suffix in (
        ("apply-below", "apply", " below"),
        ("apply-above", "apply", " above"),
        *((f"single-{command}", command, "") for _, command in SINGLE_COMMANDS),
    ):
        write_script(
            session / f"{name}.tig",
            [
                f":save-options {config_path(session / 'options')}",
                f":save-view {config_path(session / 'view')}",
                ":set refresh-mode = manual",
                f':exec +{helper} {command} "%(commit)" "%(head)"{suffix}',
                f":source {config_path(session / 'bindings.tigrc')}",
                "<F14>",
                ":view-main",
                ":refresh",
                "<F15>",
                ":enter",
                "<F16>",
                f":exec +{helper} report",
                ":screen-redraw",
                f":source {config_path(session / 'restore-options.tigrc')}",
            ],
        )

    write_script(
        session / "help.tig",
        [
            f":save-options {config_path(session / 'options')}",
            ":set refresh-mode = manual",
            f":exec +{helper} help",
            ":screen-redraw",
            f":source {config_path(session / 'restore-options.tigrc')}",
        ],
    )


def saved_options(session: Path) -> bool:
    path = session / "options"
    text = path.read_text() if path.exists() else ""
    path.unlink(missing_ok=True)
    refresh = re.search(r"^set refresh-mode\s+= (\S+)", text, re.M)
    order = re.search(r"^set commit-order\s+= (\S+)", text, re.M)
    mode = refresh.group(1) if refresh else "auto"
    (session / "restore-options.tigrc").write_text(f"set refresh-mode = {mode}\n")
    return order is not None and order.group(1) == "reverse"


def selected_commit(session: Path, fallback: str) -> str:
    snapshot = session / "view"

    if snapshot.exists():
        text = snapshot.read_text()
        selected = re.search(r"^Ref: ([0-9a-f]{40,64})$", text, re.M)

        if text.startswith("View: main\n") and selected:
            # A shared main/diff commit environment can change during a redraw.
            return selected.group(1)

    return fallback


def restore_action(session: Path) -> str:
    view_file = session / "view"
    text = view_file.read_text() if view_file.exists() else ""
    view = re.search(r"^View: (\w+)$", text, re.M)
    size = re.search(r"^Dimensions: height=(\d+) width=(\d+)$", text, re.M)
    name = view.group(1) if view else "main"

    try:
        with open("/dev/tty") as terminal:
            dimensions = os.get_terminal_size(terminal.fileno())
    except OSError:
        dimensions = os.terminal_size((80, 24))

    full = not size or tuple(map(int, size.groups())) == (
        dimensions.lines - 2,
        dimensions.columns,
    )

    if full:
        return "maximize" if name == "diff" else "view-main"

    return "view-next" if name == "main" else ":echo"


def write_bindings(
    session: Path, goto: str = "", restore: str = "view-main", fast_view: str | None = None
) -> None:
    state = pending(session)
    lines = []

    for view in ("main", "diff"):
        for key, mode in (("F", "fixup"), ("S", "squash"), ("M", "move")):
            lines.append(f"bind {view} {key} :script {quoted(session / f'{mode}-{view}.tig')}")

        enter = f":script {quoted(session / 'apply-below.tig')}" if state else "enter"
        escape = f":script {quoted(session / f'cancel-{view}.tig')}" if state else "none"
        lines.extend([f"bind {view} <Enter> {enter}", f"bind {view} <Esc> {escape}"])

        for key, direction in (("B", "below"), ("U", "above")):
            action = (
                f":script {quoted(session / f'apply-{direction}.tig')}"
                if state and state["mode"] == "move"
                else "none"
            )
            lines.append(f"bind {view} {key} {action}")

        for key, command in SINGLE_COMMANDS:
            action = (
                ":echo Cancel the history selection with Esc first"
                if state
                else f":script {quoted(session / f'single-{command}.tig')}"
            )
            lines.append(f"bind {view} {key} {action}")

    lines.append(f"bind generic <F1> :script {quoted(session / 'help.tig')}")
    goto_action = f":goto {goto}" if re.fullmatch(r"[0-9a-f]{40,64}", goto) else ":echo"

    if fast_view:
        full_diff = fast_view == "diff" and restore == "maximize"
        focus = "view-main" if full_diff else "view-next"

        for view in ("main", "diff"):
            actions = {
                # Bootstrap runs before refresh suppression. A hidden main view
                # can still be dirty: manual mode would spin when exposing it.
                "F14": ":set refresh-mode = auto" if full_diff and view == "diff" else ":echo",
                "F15": focus if view == "diff" else ":echo",
                "F11": "refresh" if view == "main" else ":echo",
                "F10": goto_action if full_diff and view == "main" else ":echo",
                "F9": "enter" if full_diff and view == "main" else ":echo",
                "F16": (
                    "maximize"
                    if full_diff and view == "diff"
                    else "view-next"
                    if fast_view == "diff" and not full_diff and view == "main"
                    else ":echo"
                ),
            }

            for key, action in actions.items():
                lines.append(f"bind {view} <{key}> {action}")
    else:
        lines.extend(
            [
                "bind main <F14> :echo",
                "bind diff <F14> "
                + (":set refresh-mode = auto" if restore == "maximize" else ":echo"),
                f"bind main <F15> {goto_action}",
                f"bind diff <F16> {restore}",
            ]
        )

    write_script(session / "bindings.tigrc", lines)


def show_notice(notice: Path) -> None:
    if not notice.exists():
        return

    try:
        with cooked_terminal() as terminal:
            text = "\n".join(safe(line) for line in notice.read_text().splitlines())
            terminal.write(
                ("\nTig history: " + text + "\n\nPress Enter to return to Tig.").encode()
            )
            terminal.readline()
    except OSError:
        pass

    notice.unlink(missing_ok=True)


def write_installation_config(
    prefix: Path, *, target: Path | None = None, helper: Sequence[str] | None = None
) -> None:
    """Write permanent entry bindings; sessions only replace their own keys."""
    scripts = prefix / "scripts"
    scripts.mkdir(parents=True, exist_ok=True)
    helper_text = helper_command() if helper is None else " ".join(quoted(arg) for arg in helper)
    references = (target if target is not None else prefix) / "scripts"
    lines = [
        "# Source this file from the normal user tigrc.",
        "color main-other yellow default bold",
        "set reference-format = other",
        "bind generic <F5> refresh",
        "bind main <Esc>f :toggle commit-title-refs",
        'bind generic <F13> :source "%(repo:git-dir)/tig-rebasing-bootstrap.tigrc"',
    ]

    for view in ("main", "diff"):
        for key, command, mode in (
            ("F", "select", "fixup"),
            ("S", "select", "squash"),
            ("M", "select", "move"),
            *((key, command, "") for key, command in SINGLE_COMMANDS),
        ):
            name = f"{mode or command}-{view}"
            lines.append(f"bind {view} {key} :script {quoted(references / f'{name}.tig')}")
            fast = command == "select"
            suffix = f" --mode {mode}" if mode else ""
            bootstrap = f'bootstrap {command} "%(commit)" "%(head)" {view}{suffix}'
            write_script(
                scripts / f"{name}.tig",
                [
                    f":exec +{helper_text} {bootstrap}",
                    "<F13>",
                    f":exec +{helper_text} bootstrap-release",
                    "<F17>",
                    "<F18>",
                    ":set refresh-mode = manual",
                    "<F19>",
                    "<F12>",
                    "<F14>",
                    *(
                        ["<F15>", "<F11>", "<F10>", "<F9>", "<F16>"]
                        if fast
                        else [
                            ":view-main",
                            ":refresh",
                            "<F15>",
                            ":enter",
                            "<F16>",
                            "<F7>",
                            ":screen-redraw",
                        ]
                    ),
                    "<F8>",
                    ":echo",
                ],
            )

    lines.append(f"bind generic <F1> :script {quoted(references / 'help.tig')}")
    write_script(
        scripts / "help.tig",
        [
            f':exec +{helper_text} bootstrap help "%(commit)" "%(head)" main',
            "<F13>",
            f":exec +{helper_text} bootstrap-release",
            "<F17>",
            ":set refresh-mode = manual",
            "<F19>",
            ":screen-redraw",
            "<F8>",
            ":echo",
        ],
    )
    write_script(prefix / "tigrc", lines)
