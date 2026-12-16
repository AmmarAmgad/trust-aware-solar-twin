# Handoff: P<n>.<m> <task title>

Copy this file to `docs/handoff/P<n>/P<n>.<m>.md` before marking the task done. The people who pick up
the tasks this one unlocks read this file first, so write it for them.

- **Owner:** <name>
- **PR:** #<number>
- **Issue:** #<number>

## What was built

What exists now and where it lives (paths, modules, commands to run it).

## Contracts

Contracts this task owns or changed (C-ids from the dashboard), their file, and whether they are draft or
frozen. Anything a downstream task must not change without a decision record.

## How to use it

The smallest example a downstream task needs: a function call, a CLI command, a config field.

## Verified

Commands actually run and their result (`uv run pytest`, `uv run ruff check .`,
`uv run ruff format --check .`, experiment configs). Anything not run: `NOT_VERIFIED: <item> (<why>)`.

## Known limits and open questions

What is missing, risky or assumed. Placeholders that a later task must replace.

## For the next tasks

One line per task this work affects: the tasks it unlocks, its same-phase links, and any other task (in this
phase or later) that must know about it. Start each line with the ids it is for, in bold, then a colon:

- **P1.4:** what it should read or watch out for.
- **P2.3, P3.6 (attacker):** several tasks can share a line.
- **C14:** naming a contract reaches every task that owns or uses it.

`plan_board.py done` reads these ids and stores them on the board, so those tasks see "affected by" this one when
they start (`plan_board.py show`, the dashboard) and before their PR. Only the bold lead counts; ids later in the
line do not. Nothing to pass on? Write `- none`.

<!-- After the task and its linked tasks have merged, its owner reviews it with the `task-review` skill, which
appends a `## Review (<date>, <reviewer>)` section here. The gate check looks for it. -->
