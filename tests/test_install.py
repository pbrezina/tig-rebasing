import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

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
