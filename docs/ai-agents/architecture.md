# Architecture

Runtime: Python standard library, Git, native Tig, Linux `/proc`, POSIX terminal
interfaces. No launcher, daemon, PTY proxy, or persistent footer.

- `commands/`: one module per CLI command. Keep command-specific policy here.
- `git.py`: Git subprocess boundary and explicit-checkout environment cleanup.
- `models.py`, `selection.py`: validated session-local selection data.
- `planning.py`: linear todo construction without checkout mutation.
- `worktrees.py`: clean-checkout validation and retained worktree routing.
- `rebase.py`: persistent operation metadata and native rebase loop.
- `sessions.py`: owning Tig ancestor, start time, boot ID, private runtime state.
- `tigrc`, `scripts/`: checked-in permanent bindings and bootstrap scripts.
- `integration.py`: session scripts, bindings, snapshots, and layout restoration.
- `handoff.py`: short filesystem lease for the first configuration load.
- `terminal.py`, `progress.py`, `dialogs.py`, `paused.py`: temporary terminal UI.
- `tools/install.py`: safely create/remove the fixed checkout symlink.

## Checkout-backed installation

`~/.config/tig/tig-rebasing` points to a persistent source clone. There is no
copied installation, manifest, or permanent configuration generator. Updates
to code and bindings come directly from that clone. Uninstall only unlinks
the expected symlink; existing directories and unrelated links are refused.

Permanent scripts use a constant `sh -c` command only to expand `$HOME` and
exec the Python helper. Git arguments are separate positional arguments
forwarded with `"$@"`, never interpolated into shell code. This does not
launch or wrap Tig.

## Native configuration handoff

Tig has no process-ID variable for initial source paths. A permanent shortcut
calls `bootstrap`, which discovers its Tig ancestor and writes private scripts.
A lease protects one bootstrap tigrc in the checkout's Git directory until
Tig sources it and calls `bootstrap-release`.

Subsequent bindings point directly to that session's private scripts. The mutable
selection record stays private; the shared file only dispatches bootstrap.
Process start time and boot ID
prevent stale selections after PID reuse. Dead sessions are collected later.
Session discovery intentionally supports Linux only.
If bootstrap fails, terminate only the owning Tig before it can load stale
shared bindings. Do not continue a partially completed configuration handoff.

## Tig quirks

- Config quoting is not shell quoting.
- `:script` expands `~`; arguments to external commands do not. Keep the
  permanent helper invocation's shell code constant and its data separate.
- Bind external helper actions directly with `+`; nesting `:exec` inside a
  binding reparses arguments and loses path quoting.
- Prompt source/save commands retain quote characters; runtime paths must
  avoid whitespace, quotes, and `#`.
- Main and diff share a commit environment. Read the saved main-view snapshot
  before changing the selected commit.
- A dirty hidden main view can stall scripted switching in manual refresh mode.
  Allow refresh briefly before exposing it, then restore the saved mode.
- End Tig scripts with a prompt command, not only a synthetic key.
- F7–F19 are internal script keys. Do not add a persistent status bar.

Progress rendering uses the original screen geometry and ANSI styling.
Keep the byte-level progress test and visual regressions when changing it.
Drop confirmation temporarily borrows only the bottom line and terminal input;
it must not switch screens, clear the views, or leave input attributes changed.
