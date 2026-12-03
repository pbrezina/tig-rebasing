# Conflicts and recovery

Progress uses the existing centered cyan spinner, elapsed time, and real Git
step counts. There is no estimated percentage or persistent footer. Editors
and resolution shells are never covered.

Conflicts and E edit stops show the checkout, branch, and worktree prominently.
Conflicting files are red. For a long list, use `git status` in the resolution
shell to see all files.

| Key | Action |
| --- | --- |
| c | Continue; unresolved files keep the rebase paused |
| s | `git add -A`, then continue |
| a | Confirm, then abort |
| r | Open a shell in the highlighted checkout |
| F1 | Contextual help |

Resolve contents before staging. Add-all includes untracked files and deletions.
It does not remove conflict markers or judge whether a resolution is correct.
Later conflicts pause again.

At an E edit stop, use the resolution shell to edit files and run:

```sh
git add <files>
git commit --amend
exit
```

Then choose Continue. Use `--no-edit` to retain the message. Manual commit
splitting is also supported.

## After Tig exits

Closing Tig never implicitly aborts a paused rebase or removes a worktree.
Resolution edits and planned messages survive. In the recorded checkout:

```sh
git status
git rebase --continue
# Or, deliberately discard the in-progress resolution:
git rebase --abort
```

A new helper rewrite is refused while that branch has an active rebase.

Operation status, checkout, original tip, and completed tip are recorded in:

```sh
git rev-parse --path-format=absolute --git-common-dir
# See tig-rebasing-last.json in that directory.
```

Diagnostics are in `tig-rebasing-error` inside the launching checkout's
`git rev-parse --absolute-git-dir`. Active operation messages, todos, and logs
live in `tig-rebasing-operation-*` inside the rewrite checkout's Git directory.

Git reflogs also record rewrites when enabled. Preserve an old tip before
attempting recovery:

```sh
git branch recovery <old-tip>
```

Never blindly reset over uncommitted work. Retained worktrees and recovery
metadata are not removed by uninstall.
