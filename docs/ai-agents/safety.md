# Safety invariants

1. Never abort, reset, or remove a real checkout implicitly.
2. Never put recovery todos or planned messages only in UI-session storage.
3. Preserve dirty unrelated worktrees and every unrelated ref.
4. Validate the affected history, actual checkout, and branch tip before rebase.
5. Never flatten merges silently.
6. Add-all means exactly `git add -A`; it does not resolve contents.
7. Abort requires explicit confirmation.
8. Closing Tig preserves native Git state and human resolution edits.
9. Git recovery must not require a live Tig process or UI session.
10. Badge selection must create no Git refs, tags, or notes.
11. Keep Git argument data out of shell strings. Git editor strings and todo
    exec commands use Git's shell conventions; quote their path arguments.
12. Sanitize terminal-bound paths and error text.
13. Install and uninstall must preserve unowned or locally modified files.
    Installation only creates the fixed checkout symlink; removal unlinks
    that link without traversing or deleting the checkout.

Test against disposable repositories. Add regression coverage for races,
conflicts, repeated conflicts, separate worktrees, interrupted sessions, and
native Git continuation. Do not claim immunity from unrelated Git processes
editing the same checkout.
