# tig-rebasing

> [!WARNING]
> This repository is developed by AI, with a human orchestrating the work.
> Not every line of code receives thorough human review. Use with caution:
> this tool rewrites Git history.

**Interactive rebasing directly from within [Tig](https://github.com/jonas/tig).**
Move, fixup, squash, reword, edit, and add/remove sign-offs by selecting
commits—without hand-editing a rebase todo.

![Fixup, move, reword, add a sign-off, and resolve move conflicts in Tig](docs/assets/demo.gif)

## Enable

Requires Linux, Python 3.11+, Git 2.38+, and Tig 2.6.1+.

1. Clone this repository somewhere permanent and run `make install`.
2. Add to your active Tig configuration (`~/.config/tig/config` if it exists,
   otherwise `~/.tigrc`):

   ```tigrc
   source ~/.config/tig/tig-rebasing/tigrc
   ```

3. Add to your shell configuration:

   ```sh
   alias tig='ESCDELAY="35" TIG_LS_REMOTE="python3 \"$HOME/.config/tig/tig-rebasing/bin/tig-rebasing\" refs" /usr/bin/tig'
   ```

Restart your shell and Tig, then run `tig` in a Git repository.
Adjust `/usr/bin/tig` if your native Tig binary is elsewhere.

## Update

Finish any paused rebases and close Tig, then run `git pull` in the clone.
Restart Tig; no reinstall is needed.

## Shortcuts

| Shortcut | Action |
|---|---|
| `F` / `S`, then `Enter` | Select a fixup/squash source, then apply to the highlighted target |
| `M` | Select a commit to move |
| ↳ `Enter` / `B` | **MOVE only:** place below the highlighted target |
| ↳ `U` | **MOVE only:** place above the highlighted target |
| `R` | Reword the selected commit |
| `E` | Stop at the selected commit for editing/amending |
| `+` / `-` | Add/remove Signed-off-by |
| `Esc` | Cancel selection |
| `F5` / `F1` | Refresh / help |

[Setup, updates & removal](docs/user/installation.md) ·
[Usage](docs/user/shortcuts.md) · [Safety & recovery](docs/user/recovery.md)

Licensed under the GNU GPL version 3 or later. See [LICENSE](LICENSE).
