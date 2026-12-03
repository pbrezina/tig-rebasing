"""Supply real refs plus a session-local, display-only source badge to Tig."""

import argparse
import subprocess
import sys

from tig_rebasing.git import repository
from tig_rebasing.models import MODES, pending
from tig_rebasing.sessions import session_dir


def add_arguments(parser: argparse.ArgumentParser) -> None:
    pass


def run(args: argparse.Namespace) -> int:
    result = subprocess.run(
        ["git", "show-ref", "--head", "--dereference"], stdout=subprocess.PIPE, check=False
    )
    sys.stdout.buffer.write(result.stdout)

    if result.returncode not in (0, 1):
        return result.returncode

    state = pending(session_dir())

    if state is not None and state["repository"] == repository():
        sys.stdout.buffer.write(f"{state['source']}\t[{MODES[state['mode']]}]\n".encode())

    return 0
