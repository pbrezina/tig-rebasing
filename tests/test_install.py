import importlib.util
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from tests.tui import Tig
from tig_rebasing.git import commit_id, output

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("installer", ROOT / "tools/install.py")
assert spec is not None and spec.loader is not None
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


def test_install_update_and_uninstall_are_self_contained(tmp_path: Path) -> None:
    prefix = tmp_path / "installed"
    installer.install(prefix)
    installer.install(prefix)
    result = subprocess.run(
        [sys.executable, str(prefix / "bin/tig-rebasing"), "--version"],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=True,
    )
    assert result.stdout.strip() == "0.1.0"
    assert str(prefix / "scripts") in (prefix / "tigrc").read_text()
    assert str(prefix / "bin/tig-rebasing") in (prefix / "scripts/fixup-main.tig").read_text()
    (prefix / "personal-notes").write_text("keep")
    installer.uninstall(prefix)
    assert list(prefix.iterdir()) == [prefix / "personal-notes"]


def test_modified_files_are_never_silently_removed(tmp_path: Path) -> None:
    prefix = tmp_path / "installed"
    installer.install(prefix)
    readme = prefix / "readme.md"
    readme.write_text("user changes")

    with pytest.raises(ValueError, match="modified"):
        installer.uninstall(prefix)

    assert readme.read_text() == "user changes"


def test_unmanaged_directory_is_not_overwritten(tmp_path: Path) -> None:
    (tmp_path / "user-file").write_text("keep")

    with pytest.raises(ValueError, match="refusing to overwrite"):
        installer.install(tmp_path)

    assert (tmp_path / "user-file").read_text() == "keep"


def test_manifest_cannot_escape_installation(tmp_path: Path) -> None:
    marker = tmp_path / installer.MANIFEST
    marker.write_text('{"version":1,"files":{"../outside":"invalid"}}')

    with pytest.raises(ValueError, match="Unsafe"):
        installer.uninstall(tmp_path)


@pytest.mark.parametrize("name", ["installed", "installation with spaces"])
def test_installed_helpers_drive_native_tig(repo: Path, tmp_path: Path, name: str) -> None:
    prefix = tmp_path / name
    installer.install(prefix)
    env = {
        **os.environ,
        "TIGRC_USER": str(prefix / "tigrc"),
        "TIG_LS_REMOTE": shlex.join([sys.executable, str(prefix / "bin/tig-rebasing"), "refs"]),
        "ESCDELAY": "35",
    }
    tig = Tig(repo, tmp_path, env=env)

    try:
        tig.goto(commit_id("topic~1"))
        tig.child.send("F")
        assert "[FIXUP]" in tig.snapshot(display=True)
        tig.goto(commit_id("topic~3"))
        tig.child.send("\r")
        tig.snapshot()
        assert len(output("log", "--format=%s", "topic").splitlines()) == 4
        tig.quit()
    finally:
        tig.close()

    installer.uninstall(prefix)
    assert not prefix.exists()
