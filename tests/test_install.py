import importlib.util
import os
import shlex
import shutil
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


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "checkout"
    path.mkdir()
    (path / "readme.md").write_text("original")
    monkeypatch.setattr(installer, "ROOT", path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return path


def test_install_links_live_checkout_and_uninstall_only_unlinks(checkout: Path) -> None:
    prefix = installer.installation_path()
    installer.install()
    inode = prefix.lstat().st_ino
    installer.install()
    assert prefix.is_symlink()
    assert prefix.readlink() == checkout
    assert prefix.lstat().st_ino == inode
    assert list(checkout.iterdir()) == [checkout / "readme.md"]

    (checkout / "readme.md").write_text("local update")
    (checkout / "personal-notes").write_text("keep")
    assert (prefix / "readme.md").read_text() == "local update"
    installer.uninstall()
    installer.uninstall()
    assert not prefix.is_symlink()
    assert not prefix.exists()
    assert prefix.parent.is_dir()
    assert (checkout / "readme.md").read_text() == "local update"
    assert (checkout / "personal-notes").read_text() == "keep"


@pytest.mark.parametrize("action", ["install", "uninstall"])
@pytest.mark.parametrize("kind", ["file", "empty-directory", "legacy", "foreign-link", "broken-link", "loop"])
def test_existing_content_is_never_replaced_or_removed(checkout: Path, action: str, kind: str) -> None:
    prefix = installer.installation_path()
    prefix.parent.mkdir(parents=True)

    if kind == "file":
        prefix.write_text("keep")
    elif kind in ("empty-directory", "legacy"):
        prefix.mkdir()

        if kind == "legacy":
            (prefix / ".tig-rebasing-install.json").write_text('{"version":1,"files":{}}')
            (prefix / "user-changes").write_text("keep")
    elif kind == "foreign-link":
        foreign = checkout.parent / "other-checkout"
        foreign.mkdir()
        (foreign / "user-file").write_text("keep")
        prefix.symlink_to(foreign, target_is_directory=True)
    elif kind == "broken-link":
        prefix.symlink_to(checkout.parent / "missing-checkout", target_is_directory=True)
    else:
        prefix.symlink_to(prefix)

    before = prefix.lstat()
    target = prefix.readlink() if prefix.is_symlink() else None

    with pytest.raises(ValueError, match="Refusing"):
        getattr(installer, action)()

    after = prefix.lstat()
    assert (after.st_ino, after.st_mode, after.st_mtime_ns) == (before.st_ino, before.st_mode, before.st_mtime_ns)

    if target is not None:
        assert prefix.readlink() == target
    elif kind == "file":
        assert prefix.read_text() == "keep"
    elif kind == "legacy":
        assert (prefix / "user-changes").read_text() == "keep"
        assert (prefix / ".tig-rebasing-install.json").read_text() == '{"version":1,"files":{}}'

    if kind == "foreign-link":
        assert (prefix / "user-file").read_text() == "keep"

    assert (checkout / "readme.md").read_text() == "original"


def test_relative_link_to_same_checkout_is_supported(checkout: Path) -> None:
    prefix = installer.installation_path()
    prefix.parent.mkdir(parents=True)
    target = Path(os.path.relpath(checkout, prefix.parent))
    prefix.symlink_to(target, target_is_directory=True)
    installer.install()
    assert prefix.readlink() == target
    installer.uninstall()
    assert not prefix.is_symlink()
    assert checkout.is_dir()


def test_uninstall_without_installation_does_not_create_directories(checkout: Path) -> None:
    installer.uninstall()
    assert not installer.installation_path().parent.exists()
    assert checkout.is_dir()


def test_make_installs_and_uninstalls_only_the_checkout_link(tmp_path: Path) -> None:
    home = tmp_path / "home"
    config = home / ".config/tig/config"
    config.parent.mkdir(parents=True)
    config.write_text("# personal Tig configuration\n")
    shell_config = home / ".bashrc"
    shell_config.write_text("# personal shell configuration\n")
    env = {**os.environ, "HOME": str(home)}
    env.pop("PREFIX", None)

    for action in ("install", "install", "uninstall", "uninstall"):
        result = subprocess.run(
            ["make", "--no-print-directory", action, f"PYTHON={sys.executable}"],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=True,
        )
        prefix = config.parent / "tig-rebasing"

        if action == "install":
            assert prefix.is_symlink()
            assert prefix.resolve() == ROOT
            assert "source ~/.config/tig/tig-rebasing/tigrc" in result.stdout
        else:
            assert not prefix.exists()
            assert not prefix.is_symlink()

    assert config.read_text() == "# personal Tig configuration\n"
    assert shell_config.read_text() == "# personal shell configuration\n"
    assert (ROOT / "bin/tig-rebasing").is_file()


@pytest.mark.parametrize("entry", ["make", "installer"])
def test_custom_prefix_is_rejected_without_modifying_anything(tmp_path: Path, entry: str) -> None:
    home = tmp_path / "home"
    prefix = tmp_path / "custom-installation"
    command = (
        ["make", "--no-print-directory", "install", f"PREFIX={prefix}", f"PYTHON={sys.executable}"]
        if entry == "make"
        else [sys.executable, str(ROOT / "tools/install.py"), "install", "--prefix", str(prefix)]
    )
    result = subprocess.run(
        command, cwd=ROOT, env={**os.environ, "HOME": str(home)}, text=True, capture_output=True, check=False
    )
    assert result.returncode != 0
    assert not prefix.exists()
    assert not home.exists()
    assert "PREFIX is no longer supported" in result.stderr or "unrecognized arguments" in result.stderr


@pytest.mark.parametrize(
    ("name", "branch"),
    [("checkout", "topic"), ("checkout with spaces", "topic;touch${IFS}owned")],
)
def test_linked_checkout_drives_native_tig(
    repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, branch: str
) -> None:
    checkout = tmp_path / name

    for directory in ("bin", "src", "scripts"):
        shutil.copytree(ROOT / directory, checkout / directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    shutil.copy2(ROOT / "tigrc", checkout / "tigrc")
    home = tmp_path / "home with spaces"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(installer, "ROOT", checkout)
    installer.install()
    prefix = installer.installation_path()
    user_config = prefix.parent / "config"
    user_config.write_text("source ~/.config/tig/tig-rebasing/tigrc\n")

    if branch != "topic":
        output("branch", "-m", "topic", branch)

    env = {
        **os.environ,
        "TIGRC_USER": str(user_config),
        "TIG_LS_REMOTE": shlex.join([sys.executable, str(prefix / "bin/tig-rebasing"), "refs"]),
        "ESCDELAY": "35",
    }
    tig = Tig(repo, tmp_path, args=[branch], env=env)

    try:
        tig.goto(commit_id(f"{branch}~1"))
        tig.child.send("F")
        assert "[FIXUP]" in tig.snapshot(display=True)
        tig.goto(commit_id(f"{branch}~3"))
        tig.child.send("\r")
        tig.snapshot()
        assert len(output("log", "--format=%s", branch).splitlines()) == 4
        assert not (repo / "owned").exists()
        tig.quit()
    finally:
        tig.close()

    installer.uninstall()
    assert not prefix.is_symlink()
    assert (checkout / "bin/tig-rebasing").is_file()
    assert user_config.read_text() == "source ~/.config/tig/tig-rebasing/tigrc\n"
