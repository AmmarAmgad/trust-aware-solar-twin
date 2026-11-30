@AGENTS.md

# Claude Code notes

AGENTS.md above is the shared source of truth for every AI tool. Put general rules there, not here; this file holds
only Claude Code specifics.

- Before you start a task, read the linked GitHub issue (`gh issue view <n>`) and the seat's row in `docs/plan.md`
  for the current stage (the `seat-task-start` skill), plus `memory/Dashboard.md`.
- Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` before you report a task as done,
  and report failures as they are. Anything not run is `NOT_VERIFIED`.
- Finished work: push the feature branch, open the PR, report the link, stop. Merge only when asked for that
  specific PR (see AGENTS.md "Git and PRs").
- Ask before other outward-facing actions: creating or closing issues, commenting on others' PRs, or changing repo
  settings.
- Skills are in `.claude/skills/` and load automatically; `.agents/skills/` is a generated mirror, never edit it.
- Never run attacker code against anything other than the local broker, and only when the user explicitly asks.
- Personal preferences that should not be shared with the team go in `CLAUDE.local.md` (gitignored).
