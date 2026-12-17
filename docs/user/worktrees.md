# Worktrees and safety

Rewrites use native `git rebase` directly on the viewed branch.

| Viewed branch | Checkout |
| --- | --- |
| Current branch | Current worktree |
| Checked out elsewhere | Existing worktree |
| Not checked out | New linked worktree |

The original checkout never switches branches. Newly created worktrees remain
after success or abort:

```text
${XDG_DATA_HOME:-~/.local/share}/tig/worktrees/<repository-id>/<branch-id>/
```

Set `TIG_REBASING_WORKTREE_ROOT` to choose another root. Existing destinations
are never overwritten. Use `git worktree list` to find retained checkouts.

The actual rewrite checkout's index and tracked files must be clean, including
submodule changes, and free of another Git operation. Untracked files are allowed
for all rewrite commands; Git refuses to overwrite them if a checkout or replay
would collide. Move colliding files aside before retrying or continuing.
Dirty work on an unrelated checkout is left alone.

Only a single local branch is supported. Detached commits, tags, and merge
commits in the affected range are refused. Other branches, remotes, and notes
are not updated. Rebase hooks are disabled. Nothing is pushed.

The helper locks its own operations and rechecks the branch before rebasing.
This does not lock out unrelated Git processes. Do not concurrently check out,
reset, commit, or edit files in the actual rewrite worktree.

Moving dependent changes can conflict or change the result, just as in an
interactive rebase. Review the rewritten history before sharing it.
