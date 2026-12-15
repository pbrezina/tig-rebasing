# Development

Install tox with `python3 -m pip install tox`, then run all checks through it:

```sh
tox
tox -e py -- tests/test_tui_visual.py
tox -e lint,format,type
```

Tests need Git, Tig 2.6.1+, Vim, `/bin/sh`, and a usable xterm terminfo entry.
pytest and pexpect are test dependencies only. Tests create disposable
repositories and launch native Tig, never the user's wrapper or installation.
`TIG_REBASING_TEST_TIG` selects a different native test binary.

Type-hint runtime and installer code. Use ty, not another type checker.
Use Ruff for linting and formatting; line length is 120.

Keep commits small and focused. Add shared code in separate commits when useful;
implement each command in its own module and commit with tests. Use imperative
commit subjects around 50–72 columns and wrap bodies at 72 columns.

Do not depend on the developer's home directory, shell aliases, Git identity,
or existing worktrees. Do not alter the installed baseline while developing.

Documentation is plain Markdown with an mdBook-compatible summary:

```sh
mdbook build docs
```

mdBook is optional and not a runtime or CI prerequisite.

## README demo

The README GIF records native Tig and Vim performing real fixup, move,
reword, sign-off, and move-conflict resolution operations. It shows the
resolution shell, editing, explicit staging, and continuing after each
conflict. It does not simulate the interface. The recording script
creates a disposable Git repository, home directory, runtime state, and
configuration link; it never uses the developer's installed configuration.
It checks the resulting history, sign-off trailer, resolved file contents,
and working tree before rendering.

Install [agg 1.9.0](https://github.com/asciinema/agg/releases/tag/v1.9.0)
and a monospace font, then regenerate both the terminal recording and GIF:

```sh
tox -e demo -- --agg /path/to/agg
```

The optional `demo` environment installs pexpect only. Git, native Tig 2.6.1+,
Vim, and agg must be available; none of this adds application dependencies.
`--tig /path/to/tig` selects a native binary and `--output /path/to/demo.gif`
selects another output. The adjacent `.cast` file is asciicast v2 output,
with markers for each action. Caption text uses Tig's normal `:echo` command.
Rendering can be repeated without recording, for example:

```sh
agg --theme github-dark --font-size 16 --line-height 1.2 \
    --fps-cap 12 --last-frame-duration 2 \
    docs/assets/demo.cast docs/assets/demo.gif
```

## CI and licensing

CI builds pinned Tig 2.6.1 and runs tox on Python 3.11 and 3.14. Keep the
native-binary override passed through tox when editing the workflow.

The project is licensed under GNU GPL version 3 or later
(`GPL-3.0-or-later`); see `LICENSE`. Do not publish a release unless requested
by the maintainer.
