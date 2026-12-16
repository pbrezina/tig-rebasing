# Shortcuts

Use `tig` for the current branch or `tig topic` for another local branch.
Bindings work in main and diff views, including split and maximized layouts.
Layout and focus return after an operation.

```text
R       Reword commit message
E       Stop at commit for editing/amending
D       Drop commit (confirms in place)
F / S   Select fixup / squash source
          Enter       Apply to target
M       Select commit to move
          Enter / B   Place below target
          U           Place above target
Esc     Cancel selection
+ / -   Add / remove Signed-off-by
Alt+d   Toggle date display
F5      Refresh
F1      Brief help
```

For F/S/M, select source A, press the shortcut, then select target B.
Fixup keeps B's message. Squash opens the combined message in Git's editor.
Move follows the displayed order, including `--reverse`.
`B` and `U` work only while a MOVE selection is active; they are disabled
for fixup/squash selections and when nothing is selected.

Yellow `[FIXUP]`, `[SQUASH]`, and `[MOVE]` badges identify the source, not the
cursor. The cursor color takes precedence on that row. No refs, tags, or notes
are created for badges. Each Tig process has its own selection.

Press the same operation on the same source to cancel. Selecting another
operation replaces the selection. Enter works normally when nothing is selected.
Cancel before using R/E/D/+/- or Escape-prefixed bindings.

`D` asks for confirmation on the bottom line while keeping Tig's views visible.
Press `y` to remove the commit's changes and replay its descendants; no Enter
is needed. Enter, `n`, or Esc cancels. The next surviving descendant is
highlighted afterward, or the parent when dropping the tip.
Dropping a root commit is supported when descendants remain; dropping the
branch's only commit is refused. Conflicts use the usual recovery controls.

Squash requires an explicit save of a nonempty message. Vim `:q!`, `:cq`,
or saving only whitespace cancels. `:wq` accepts an unchanged combined message.
An unchanged reword message does not rewrite history.

J/K or Up/Down changes commits in diff; j/k scrolls the patch. Lowercase s
still opens status. Alt+f toggles main-view reference display. Alt+d replaces
Tig's original D date toggle in main and diff views; D is unchanged elsewhere.
Shift+Enter and Ctrl+Enter have no special handling.

F7–F19 are reserved for internal Tig script actions. Keep custom bindings
off those keys. The project changes only its documented shortcuts and these
internal keys, not the rest of your configuration.
