# Development

Run all checks through tox:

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

CI builds pinned Tig 2.6.1 and runs tox on Python 3.11 and 3.14. Keep the
native-binary override passed through tox when editing the workflow.

The project is licensed under GNU GPL version 3 or later
(`GPL-3.0-or-later`); see `LICENSE`. Do not publish a release unless requested
by the maintainer.
