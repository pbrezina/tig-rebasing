"""The original centered spinner, now drawn by the running Git helper."""

import contextlib
import os
import re
import selectors
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from tig_rebasing.terminal import capability, cooked_terminal, fit


def frame(
    rows: int,
    columns: int,
    elapsed: float,
    label: str,
    step: int = 0,
    total: int = 0,
) -> bytes:
    spinner = "|/-\\"[int(elapsed * 8) % 4]
    heading = f"{spinner} {label or 'Rebase in progress'}..."
    detail = (f"Step {step} of {total} | " if total else "") + f"{elapsed:.1f}s elapsed"
    result = ""

    for offset, line in enumerate((heading, detail)):
        line = fit(line, columns - 2)
        row = max(1, (rows - 1) // 2 + offset)
        column = max(1, (columns - len(line)) // 2)
        result += (
            f"\x1b7\x1b(B\x1b[{row};1H\x1b[0m\x1b[2K\x1b[{column}G\x1b[1;36m{line}\x1b[0m\x1b8"
        )

    return result.encode()


def run_with_progress(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    label: str = "Rebase in progress",
) -> tuple[int, bytes]:
    """Capture Git's complete output and animate even when Git is silent."""
    log = bytearray()
    started = time.monotonic()
    step = total = 0

    with contextlib.ExitStack() as stack:
        try:
            terminal = stack.enter_context(cooked_terminal())
        except OSError:
            terminal = None

        if terminal is not None:
            capability(terminal, "smcup")
            capability(terminal, "civis")
            terminal.write(b"\x1b[H\x1b[2J")

        with (
            subprocess.Popen(
                argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
            ) as process,
            selectors.DefaultSelector() as selector,
        ):
            assert process.stdout is not None
            selector.register(process.stdout, selectors.EVENT_READ)

            try:
                while selector.get_map():
                    if terminal is not None:
                        size = os.get_terminal_size(terminal.fileno())
                        terminal.write(
                            frame(
                                size.lines,
                                size.columns,
                                time.monotonic() - started,
                                label,
                                step,
                                total,
                            )
                        )

                    for key, _ in selector.select(timeout=0.1):
                        chunk = os.read(key.fd, 4096)

                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue

                        log.extend(chunk)
                        matches = re.findall(rb"Rebasing \((\d+)/(\d+)\)", bytes(log[-8192:]))

                        if matches:
                            step, total = map(int, matches[-1])

                # Fast commands can finish between two timer ticks.
                if terminal is not None and total:
                    size = os.get_terminal_size(terminal.fileno())
                    terminal.write(
                        frame(
                            size.lines,
                            size.columns,
                            time.monotonic() - started,
                            label,
                            step,
                            total,
                        )
                    )

                return process.wait(), bytes(log)
            except BaseException:
                with contextlib.suppress(ProcessLookupError):
                    process.terminate()

                process.wait()
                raise
