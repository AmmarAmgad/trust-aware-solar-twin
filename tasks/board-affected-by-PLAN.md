# Board: tell a task which finished work affects it: plan

- **Task:** not a plan task (repo tooling) · **Owner:** Ammar · **Branch:** feat/board-affected-by
- **Status:** in review

## Goal

When anyone starts a task, or opens its PR, the board tells them which already-finished tasks affect it and which
handoffs to read, without anyone having to pass the message on. Same-phase tasks still never wait for each other.

## Acceptance criteria

- [x] `plan_board.py done` reads the IDs that start each line of the handoff's "For the next tasks" section and
      stores them on the task as `affects` (task and contract ids). Lenient: it never refuses; no IDs, no list.
- [x] `affected_by(plan, id)` lists done tasks that affect a task, each with its reasons: same-phase link, owns a
      contract the task uses or owns, names the task in its handoff, names a contract the task uses or owns.
      Earlier-phase inputs (`deps`) are left out: `show` already lists their handoffs as required reading.
- [x] `plan_board.py show <id>` prints them under their own heading, with the handoff to read.
- [x] New `plan_board.py affected <id>` prints only that list (for the skills).
- [x] Dashboard: task card and drawer show "affected by …" with the reasons; a done task's drawer shows whom it
      affects; **Copy prompt** includes the affecting handoffs. Same rules as the Python.
- [x] `task-start` reads the affecting handoffs; `pr-ready` lists handoffs merged into `dev` since the branch
      started, merges `origin/dev`, and reads those that affect the task; `task-handoff` and the template say how
      to write the IDs.
- [x] P0.1 (already done) gets its `affects` list by re-running `done`.
- [x] Tests for parsing, storing, the reasons, `show`/`affected`; pytest, ruff, format, board check, skills mirror
      pass.

## Out of scope

- GitHub notifications or comments on other people's issues.
- Blocking: nothing refuses a start because of an affecting task.
- Reading git history from Python (no subprocess): the skills run git.

## Steps

- [x] 1. Tests first for `parse_affects`, `done` storing `affects`, `affected_by` reasons, `show`, `affected`.
- [x] 2. Implement in `scripts/plan_board.py`; validate `affects` ids exist.
- [x] 3. Dashboard (`docs/dashboard/index.html`): `affectedBy()`, card line, drawer section, Copy prompt.
- [x] 4. Template and skills (`task-start`, `pr-ready`, `task-handoff`), sync the mirror.
- [x] 5. Re-run `done P0.1`; docs (`docs/workflow.md` if it describes starting a task, AGENTS.md board section).
- [x] 6. Checks, check the dashboard in a browser, PR into `dev`.

## Decisions and findings

- 2026-12-09 (Ammar): lenient parsing, never refuses; pr-ready merges `origin/dev`; dashboard badge yes.
- 2026-12-09: `affects` is stored on the board at `done` instead of read from handoff files on every query, so
  the dashboard (which only reads `plan-data.js`) and the CLI give the same answer. Edit a handoff after `done`?
  Run `done` again to refresh the list.
- 2026-12-09: found and fixed: `main()` saved through `save_plan`'s default path, fixed when the module loads, so a
  CLI test that pointed `DATA_FILE` at a copy wrote the blank test board over the real `plan-data.js` (restored from
  git before anything was committed). `main()` now passes `DATA_FILE`, `PLAN_MD` and `ROOT` explicitly, and the
  test asserts the real board is unchanged.
- 2026-12-09: `done` prints the ids it stored, so the author sees at once whom the handoff reaches.

## Next step

Ammar merges the PR.

## Next step

Step 1.
