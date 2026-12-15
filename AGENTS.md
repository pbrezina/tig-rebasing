# Contributor instructions

Read `docs/ai-agents/development.md`, `architecture.md`, and `safety.md`
before changing runtime behavior.

- Keep one file per CLI command and shared logic in focused modules.
- Type-hint Python. Use Ruff, ty, and tox.
- Preserve the current interface and progress screen visually.
- Never implicitly abort a rebase or discard checkout contents.
- Use small commits with wrapped messages; add tests with each behavior change.
- Include `Assisted-by: OpenCode (GPT-6.1 Sol)` as a Git trailer on every
  agent-created commit; preserve it when amending or squashing.
- Do not modify the developer's installed Tig configuration or baseline.
- Do not assign a license without the maintainer's approval.
