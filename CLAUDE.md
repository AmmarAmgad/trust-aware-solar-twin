@AGENTS.md

# Claude Code notes

AGENTS.md above is the shared source of truth for every AI tool. Put general rules there, not here; this file holds
only Claude Code specifics.

- When a student says they are starting a task ("I'm starting P0.5"), use the `task-start` skill: run
  `uv run python scripts/plan_board.py show <id>`, read the handoffs of its inputs and `memory/Dashboard.md`, then
  explain exactly what the task needs before writing code. If the task has an issue, read it too
  (`gh issue view <n>`).
- Run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` before you report a task as done,
  and report failures as they are. Anything not run is `NOT_VERIFIED`.
- Finished work: write the handoff, `plan_board.py done <id>`, push the feature branch, open the PR into `dev`,
  report the link, stop. Merge only when asked for that specific PR (see AGENTS.md "Git and PRs").
- After the student says they merged a PR: switch to `dev`, pull, delete the local branch, and check the board shows
  the task as done.
- Ask before other outward-facing actions: creating or closing issues, commenting on others' PRs, or changing repo
  settings.
- Skills are in `.claude/skills/` and load automatically; `.agents/skills/` is a generated mirror, never edit it.
- Never run attacker code against anything other than the local broker, and only when the user explicitly asks.
- Personal preferences that should not be shared with the team go in `CLAUDE.local.md` (gitignored).
