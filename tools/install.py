#!/usr/bin/env python3
"""Install into a dedicated directory without modifying user configuration."""

import argparse
import contextlib
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tig_rebasing.integration import write_installation_config  # noqa: E402

MANIFEST = ".tig-rebasing-install.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def managed_files(prefix: Path) -> dict[str, str]:
    marker = prefix / MANIFEST

    if prefix.is_symlink() or marker.is_symlink():
        raise ValueError(f"Refusing a symlinked installation: {prefix}")

    if not marker.is_file():
        if prefix.exists() and any(prefix.iterdir()):
            raise ValueError(f"Not a managed installation; refusing to overwrite: {prefix}")

        return {}

    value = json.loads(marker.read_text())

    if not isinstance(value, dict) or value.get("version") != 1:
        raise ValueError(f"Invalid installation manifest: {marker}")

    files = value.get("files")

    if not isinstance(files, dict):
        raise ValueError(f"Invalid installation manifest: {marker}")

    result = {}

    for name, checksum in files.items():
        if (
            not isinstance(name, str)
            or not isinstance(checksum, str)
            or PurePosixPath(name).is_absolute()
            or ".." in PurePosixPath(name).parts
            or name in ("", ".", MANIFEST)
        ):
            raise ValueError(f"Unsafe installation manifest: {marker}")

        result[name] = checksum

    return result


def checked_path(prefix: Path, name: str) -> Path:
    path = prefix

    for part in PurePosixPath(name).parts:
        path = path / part

        if path.is_symlink():
            raise ValueError(f"Refusing to follow an installation symlink: {path}")

    return path


def check_unchanged(prefix: Path, files: dict[str, str]) -> None:
    for name, checksum in files.items():
        path = checked_path(prefix, name)

        if path.exists() and (not path.is_file() or digest(path) != checksum):
            raise ValueError(f"Preserving modified installed file; move it aside first: {path}")


def install(prefix: Path) -> None:
    old = managed_files(prefix)
    check_unchanged(prefix, old)
    prefix.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".tig-rebasing-install-", dir=prefix.parent) as name:
        staging = Path(name)
        shutil.copytree(
            ROOT / "src/tig_rebasing",
            staging / "src/tig_rebasing",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        (staging / "bin").mkdir()
        shutil.copy2(ROOT / "bin/tig-rebasing", staging / "bin/tig-rebasing")
        (staging / "bin/tig-rebasing").chmod(0o755)
        shutil.copy2(ROOT / "readme.md", staging / "readme.md")
        write_installation_config(
            staging, target=prefix, helper=["python3", str(prefix / "bin/tig-rebasing")]
        )
        files = {
            str(path.relative_to(staging)): digest(path)
            for path in staging.rglob("*")
            if path.is_file()
        }

        # Check every collision before changing a single installed file.
        for relative in files:
            path = checked_path(prefix, relative)

            if path.exists() and relative not in old:
                raise ValueError(f"Preserving an unowned file: {path}")

        prefix.mkdir(mode=0o755, exist_ok=True)

        for relative in files:
            destination = prefix / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            (staging / relative).replace(destination)

        for relative in old.keys() - files.keys():
            checked_path(prefix, relative).unlink(missing_ok=True)

        manifest = staging / MANIFEST
        manifest.write_text(json.dumps({"version": 1, "files": files}, indent=2) + "\n")
        manifest.replace(prefix / MANIFEST)


def uninstall(prefix: Path) -> None:
    files = managed_files(prefix)
    check_unchanged(prefix, files)

    for relative in files:
        checked_path(prefix, relative).unlink(missing_ok=True)

    if files:
        (prefix / MANIFEST).unlink()

    # Only remove empty directories; user-added files always survive.
    if prefix.is_dir() and files:
        directories = {
            parent
            for relative in files
            for parent in (prefix / relative).parents
            if parent != prefix and prefix in parent.parents
        }

        for path in sorted(directories, reverse=True):
            with contextlib.suppress(OSError):
                path.rmdir()

        with contextlib.suppress(OSError):
            prefix.rmdir()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("--prefix", type=Path, default=Path.home() / ".config/tig/tig-rebasing")
    args = parser.parse_args()
    prefix = args.prefix.expanduser().absolute()

    try:
        if args.action == "install":
            install(prefix)
            print(f"Installed to {prefix}")
            print(f"Add to your tigrc:\nsource {prefix}/tigrc")
        else:
            uninstall(prefix)
            print(f"Uninstalled managed files from {prefix}")
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
