#!/usr/bin/env python3
"""Link this checkout at the fixed Tig configuration path."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def installation_path() -> Path:
    return Path.home() / ".config/tig/tig-rebasing"


def checkout_link(path: Path) -> bool:
    if not path.is_symlink():
        return False

    try:
        return path.resolve() == ROOT
    except (OSError, RuntimeError):
        return False


def install() -> None:
    path = installation_path()

    if checkout_link(path):
        return

    if path.exists() or path.is_symlink():
        raise ValueError(f"Refusing to replace existing installation; move it aside first: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(ROOT, target_is_directory=True)


def uninstall() -> None:
    path = installation_path()

    if checkout_link(path):
        path.unlink()
    elif path.exists() or path.is_symlink():
        raise ValueError(f"Refusing to remove anything other than a link to this checkout: {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "uninstall"))
    args = parser.parse_args()

    try:
        if args.action == "install":
            install()
            print(f"Linked {installation_path()} -> {ROOT}")
            print("Add to your tigrc:\nsource ~/.config/tig/tig-rebasing/tigrc")
        else:
            uninstall()
            print(f"Uninstalled link at {installation_path()}")
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
