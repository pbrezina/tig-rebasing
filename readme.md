# tig-rebasing

Fixup, squash, move, reword, and edit commits directly in native Tig.
Colored source badges, centered progress, and interactive conflict controls.
No launcher, PTY wrapper, or Python runtime dependencies.

## Setup

Requires Linux, Python 3.11+, Git 2.38+, and Tig 2.6.1+.

From a clone you intend to keep:

```sh
make install
```

This creates `~/.config/tig/tig-rebasing` as a symlink to the clone. It does
not copy code or generate permanent configuration. Keep the clone in place;
local edits and branch switches affect the live installation.
If that path already contains an older copied installation, see
[migration instructions](docs/user/installation.md#migrating-a-copied-installation).

Add to your shell configuration:

```sh
alias tig='TIG_LS_REMOTE="python3 \"$HOME/.config/tig/tig-rebasing/bin/tig-rebasing\" refs" /usr/bin/tig'
```

Add to your active Tig configuration, usually `~/.tigrc`:

```tigrc
source ~/.config/tig/tig-rebasing/tigrc
```

Restart your shell and Tig. Use `tig` or `tig topic`.
If `~/.config/tig/config` exists, Tig normally reads it instead of `~/.tigrc`.
Use the native binary's path if it is not `/usr/bin/tig`.

To update, finish paused rebases and close Tig, then run `git pull` in the
clone. There is no build or reinstall step.

## Shortcuts

```text
R       Reword commit message
E       Stop at commit for editing/amending
F / S   Select fixup / squash source
          Enter       Apply to target
M       Select commit to move
          Enter / B   Place below target
          U           Place above target
Esc     Cancel selection
+ / -   Add / remove Signed-off-by
F5      Refresh
F1      Brief help
```

Move placement follows the displayed order. Badges are display-only and isolated
per Tig process. Editors remain unobstructed.

Rebases run in the branch's actual worktree. An unchecked-out branch gets a
retained linked worktree; the original checkout never switches branches.
The target checkout must be clean. Merge history is refused, not flattened.
No pushing or automatic updates to other branches.

Conflicts and edit stops offer **Continue**, **Add-all + continue**, confirmed
**Abort**, and a **resolution shell**, with checkout details highlighted.
Add-all stages all changes; resolve contents first.
Closing Tig preserves paused rebases and resolution edits.

## Documentation

- [Installation and removal](docs/user/installation.md)
- [Shortcuts](docs/user/shortcuts.md)
- [Worktrees and safety](docs/user/worktrees.md)
- [Conflicts and recovery](docs/user/recovery.md)
- [Developer and AI-agent guide](docs/ai-agents/development.md)

## Development

```sh
python3 -m pip install tox
tox                          # tests, Ruff lint/format, ty
```

Tests also need Vim. CI runs tox for pull requests and pushes.
Each CLI command has its own Python module.

## Uninstall

```sh
make uninstall
```

Run this from the linked clone after finishing paused rebases and closing Tig.
Uninstall removes only the symlink, not the clone, worktrees, or recovery data.
Remove the alias and source line manually.

## License

Licensed under the GNU GPL version 3 or later. See [LICENSE](LICENSE).
