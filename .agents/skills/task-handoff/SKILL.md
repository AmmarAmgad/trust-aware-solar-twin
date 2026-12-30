---
name: task-handoff
description: Finish a plan task — write its handoff from the template using the diff and test runs as evidence, mark it done on the board, and make sure one PR carries code, handoff and board change. Use when a task's work is complete, when a student says "I finished P1.3", or when asked to write or check a handoff.
---

# Task handoff

The handoff is how a task's knowledge reaches the people who take the tasks it unlocks. They read it before they
start, so write it for them, from evidence, not memory.

Template: `docs/handoff/TEMPLATE.md`. Save as `docs/handoff/P<n>/P<n>.<m>.md`.

## 1. Gather evidence

```bash
uv run python scripts/plan_board.py show P1.3    # done-when, unlocks, contracts
git diff origin/dev...HEAD --stat                 # what this task changed
uv run pytest && uv run ruff check . && uv run ruff format --check .
```

## 2. Fill the template

- **What was built:** only what has a test or a recorded run; paths and commands.
- **Contracts:** each contract the task owns or touched, its file, draft or frozen.
- **How to use it:** the smallest example the next tasks need (a call, a CLI command, a config field).
- **Verified:** the commands run this session and their result. Anything not run: `NOT_VERIFIED`.
- **Known limits and open questions:** placeholders, assumptions, what a later task must replace.
- **For the next tasks:** one line per task in "unlocks", one per same-phase link (what the end-of-phase join
  must check: the contract, the fixture you used), and one for any other task your work changes something for.
  Start every line with the ids in bold and a colon (`- **P2.3, C14:** ...`): `plan_board.py done` stores those
  ids, and that is how the tasks hear about your work. A contract id reaches every task that owns or uses it.

## 3. Report section

Add the task's section to the phase's chapter in `docs/report/` (see `docs/report/README.md`; create the file if
this is the first task of the phase to finish): what was built and why in plain words, and the evidence (a test,
a run or a results table). Numbers come from scripts in `experiments/`, never typed in.

## 3b. Dashboard: "What we built"

Add the task's entry under `"tasks"` in `docs/dashboard/built-data.js` (its header explains the fields; copy the
shape of P1.5's): what it did in 2-4 short lines, how we know it works, and what to read first. Take it from the
handoff. `tests/test_dashboard_built.py` fails while a done task has no entry.

## 4. Check

- Every file the note names exists (`ls` them). No keys, passwords or personal data.
- The task's "done when" line is actually met. If not, say what is missing instead of marking it done.

## 5. Mark done and open the PR

```bash
uv run python scripts/plan_board.py done P1.3    # refuses until the handoff exists; rewrites plan-tasks.md
```

`done` prints the ids it took from "For the next tasks". Check they are every task and contract you meant to
reach; "none found" means no line starts with bold ids. Edited the handoff afterwards? Run `done` again to refresh
the list.

Commit the handoff, the report section, `docs/dashboard/built-data.js`, `docs/dashboard/plan-data.js` and
`docs/plan-tasks.md` with the code, then use `pr-ready`. The
merge into `dev` is what makes the task done for everyone. Add a line to `memory/Dashboard.md` if the handoff
records something other tasks must know.
