import json
import os
import shlex
import subprocess
from pathlib import Path

import pytest

from tig_rebasing.integration import SINGLE_COMMANDS, saved_options

ROOT = Path(__file__).resolve().parents[1]
ACTIONS = ("fixup", "squash", "move", *(command for _, command in SINGLE_COMMANDS))


def test_permanent_config_never_sources_the_user_config_back() -> None:
    config = (ROOT / "tigrc").read_text()
    assert "source ~/.tigrc" not in config
    assert "TIGRC_USER" not in config
    assert "color main-other yellow default bold" in config
    assert 'bind generic <F13> :source "%(repo:git-dir)/tig-rebasing-bootstrap.tigrc"' in config
    assert 'bind generic <F1> :script "~/.config/tig/tig-rebasing/scripts/help.tig"' in config

    for view in ("main", "diff"):
        for key, action in (("F", "fixup"), ("S", "squash"), ("M", "move"), *SINGLE_COMMANDS):
            assert f'bind {view} {key} :script "~/.config/tig/tig-rebasing/scripts/{action}-{view}.tig"' in config
            assert (ROOT / f"scripts/{action}-{view}.tig").is_file()

    assert len(list((ROOT / "scripts").glob("*.tig"))) == 17


def test_date_toggle_is_relocated_only_in_main_and_diff() -> None:
    config = (ROOT / "tigrc").read_text()

    for view in ("main", "diff"):
        assert f"bind {view} <Esc>d :toggle date" in config

    assert "bind generic D " not in config


@pytest.mark.parametrize("view", ["main", "diff"])
@pytest.mark.parametrize("action", ACTIONS)
def test_permanent_action_scripts_preserve_bootstrap_sequence(view: str, action: str) -> None:
    lines = (ROOT / f"scripts/{action}-{view}.tig").read_text().splitlines()
    first = shlex.split(lines[0])
    release = shlex.split(lines[2])
    selection = action in ("fixup", "squash", "move")
    assert first[:5] == release[:5]
    assert first[5:] == [
        "bootstrap",
        "select" if selection else action,
        "%(commit)",
        "%(head)",
        view,
        *(["--mode", action] if selection else []),
    ]
    assert release[5:] == ["bootstrap-release"]
    assert lines[1] == "<F13>"
    assert lines[3:] == [
        "<F17>",
        "<F18>",
        ":set refresh-mode = manual",
        "<F19>",
        "<F12>",
        "<F14>",
        *(
            ["<F15>", "<F11>", "<F10>", "<F9>", "<F16>"]
            if selection
            else [":view-main", ":refresh", "<F15>", ":enter", "<F16>", "<F7>", ":screen-redraw"]
        ),
        "<F8>",
        ":echo",
    ]


def test_permanent_help_script_preserves_bootstrap_sequence() -> None:
    lines = (ROOT / "scripts/help.tig").read_text().splitlines()
    assert shlex.split(lines[0])[5:] == ["bootstrap", "help", "%(commit)", "%(head)", "main"]
    assert shlex.split(lines[2])[5:] == ["bootstrap-release"]
    assert lines[1] == "<F13>"
    assert lines[3:] == [
        "<F17>",
        ":set refresh-mode = manual",
        "<F19>",
        ":screen-redraw",
        "<F8>",
        ":echo",
    ]


def test_permanent_helper_invocations_expand_home_without_evaluating_git_arguments(tmp_path: Path) -> None:
    home = tmp_path / "home with spaces"
    helper = home / ".config/tig/tig-rebasing/bin/tig-rebasing"
    helper.parent.mkdir(parents=True)
    helper.write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\n")

    for script in (ROOT / "scripts").glob("*.tig"):
        for line in script.read_text().splitlines():
            if not line.startswith(":exec "):
                continue

            argv = shlex.split(line)[1:]
            argv[0] = argv[0].removeprefix("+")
            argv = [arg.replace("%(commit)", "deadbeef").replace("%(head)", "topic;touch${IFS}owned") for arg in argv]
            result = subprocess.run(
                argv, cwd=tmp_path, env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=True
            )
            assert json.loads(result.stdout) == argv[4:]
            assert not (tmp_path / "owned").exists()


def test_saved_options_restore_refresh_and_display_order(tmp_path: Path) -> None:
    (tmp_path / "options").write_text("set refresh-mode = periodic\nset commit-order = reverse\n")
    assert saved_options(tmp_path)
    assert not (tmp_path / "options").exists()
    assert (tmp_path / "restore-options.tigrc").read_text() == "set refresh-mode = periodic\n"
