# Installation

Requires Linux with `/proc`, Python 3.11+, Git 2.38+, Tig 2.6.1+, and a
controlling terminal. No Python runtime dependencies. Git must support the
interactive rebase options used by the helper.

From a clone you intend to keep:

```sh
make install
```

This creates the fixed symlink:

```text
~/.config/tig/tig-rebasing -> /absolute/path/to/the/clone
```

The clone already contains `tigrc`, the permanent Tig scripts in `scripts/`,
and the Python helper. Installation does not copy files, generate permanent
configuration, or install Python packages. Repeating `make install` for the
same clone is harmless. Existing files, directories, or links to another
clone are never replaced automatically.

Add to your shell configuration:

```sh
alias tig='ESCDELAY="${ESCDELAY-35}" TIG_LS_REMOTE="python3 \"$HOME/.config/tig/tig-rebasing/bin/tig-rebasing\" refs" /usr/bin/tig'
```

Add to your active Tig configuration, usually `~/.tigrc`:

```tigrc
source ~/.config/tig/tig-rebasing/tigrc
```

Restart your shell or define the alias in the current shell. Restart Tig.
Use the native binary's path if it is not `/usr/bin/tig`.

Tig prefers `$XDG_CONFIG_HOME/tig/config` (normally `~/.config/tig/config`)
over `~/.tigrc` when that file exists. `TIGRC_USER` overrides both. Put the
source line in the configuration Tig actually reads.

The helper runs Git commands, not Tig. There is no Tig launcher, daemon,
terminal proxy, or custom status bar. `TIG_LS_REMOTE` supplies display-only
badges. Tig has no equivalent tigrc option for that environment variable.

The alias defaults `ESCDELAY` to 35 ms for a faster standalone Escape
response, preserving any existing value. This setting applies only to Tig.

## Updates

Keep the clone in place: the symlink is the live installation. Local edits
and branch switches immediately affect the application and its permanent
bindings.

Finish or explicitly abort paused rebases and close running Tig sessions
before updating, switching branches, moving, or removing the clone:

```sh
git pull
```

There is no build, configuration generation, or reinstall step after updates.
Restart Tig to load updated bindings.

The application still generates private session scripts and a bootstrap
configuration in the Git directory of the repository being edited. These
contain session-specific bindings and view state, not installed application
code.

## Removal

After finishing paused rebases and closing Tig, run from the linked clone:

```sh
make uninstall
```

Uninstall removes only the symlink when it points to that clone. It never
removes the clone's contents, worktrees, recovery data, or parent directories.
A missing installation is harmless; an existing directory or link to a
different clone is refused. Remove the alias and source line manually.

Do not remove the link or clone while a rebase is paused: a remaining Git
todo may still invoke the helper.

## Migrating a copied installation

Older versions copied code into `~/.config/tig/tig-rebasing`. The new
installer deliberately refuses to replace that directory, even if it
contains an installation manifest.

1. Finish paused rebases and close Tig.
2. Move the old installation directory to an unused backup location,
   preserving any local changes or added files. Alternatively, use the old
   version's `make uninstall` before updating; it refuses modified managed
   files and preserves user-added files.
3. Ensure `~/.config/tig/tig-rebasing` no longer exists. If the old uninstaller
   left user-added files there, move them aside too.
4. Run `make install` from the clone you intend to keep.

The existing alias and source line remain valid. Inspect the backup before
choosing what to remove; migration never deletes it automatically.

## Installer interpreter

Override `PYTHON` to select the interpreter running the installer:

```sh
make install PYTHON=python3
```

Permanent scripts invoke `python3` from `PATH`. Arbitrary `PREFIX` values
are no longer supported: checked-in bindings use the fixed symlink location.
The installer does not modify shell configuration, Tig configuration, or
Git configuration.
