import os
from pathlib import Path

import pytest

from tig_rebasing.git import output


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "repository with spaces"
    path.mkdir()
    monkeypatch.chdir(path)

    for name in tuple(os.environ):
        if name.startswith(("GIT_", "TIG_")):
            monkeypatch.delenv(name)

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_EDITOR", "true")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "runtime"))
    (tmp_path / "runtime").mkdir(mode=0o700)
    output("init", "-b", "topic")
    output("config", "user.name", "Tig Test")
    output("config", "user.email", "tig-test@example.invalid")
    output("config", "commit.gpgSign", "false")
    output("config", "rebase.updateRefs", "true")
    output("config", "rebase.autoSquash", "true")

    for name in ("R", "B", "C", "A", "D"):
        (path / name).write_text(name + "\n")
        output("add", name)
        output("commit", "-m", f"{name} subject", "-m", f"{name} body")

    output("branch", "untouched")
    return path
