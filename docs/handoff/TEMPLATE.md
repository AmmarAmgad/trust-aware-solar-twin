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

One line per unlocked task (see "Unlocks" on the dashboard): what it should read or watch out for.
