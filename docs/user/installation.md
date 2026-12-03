# Installation

Requires Linux with `/proc`, Python 3.11+, Git 2.38+, Tig 2.6.1+, and a
controlling terminal. No Python runtime dependencies. Git must support the
interactive rebase options used by the helper.

From the checkout:

```sh
make install
```

Add to your shell configuration:

```sh
alias tig='TIG_LS_REMOTE="python3 \"$HOME/.config/tig/tig-rebasing/bin/tig-rebasing\" refs" /usr/bin/tig'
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

For a faster standalone Escape response, optionally set `ESCDELAY=35` in
your shell environment. An existing value is respected by native Tig.

## Updates and removal

Close running Tig sessions before updating or uninstalling:

```sh
make install
make uninstall
```

Uninstall removes only recorded, unchanged project files. It preserves added
files and refuses modified managed files; move those aside before retrying.
Remove the alias and source line manually.

Do not uninstall while a rebase is paused: a remaining Git todo may still
invoke the installed helper. Finish or abort the rebase first.

Override `PREFIX` and `PYTHON` for a different destination or installer
interpreter:

```sh
make install PREFIX="$HOME/.config/tig/tig-rebasing" PYTHON=python3
```

Adjust the alias and source line when changing the destination. The installer
does not modify shell configuration, Tig configuration, or Git configuration.
