# Gate records

One file per phase, `P<n>.md`, written when the phase's gate demo runs
([decision 0009](../decisions/0009-plan-v2-eight-tasks-and-virtual-hardware.md)). The gate items are on the
dashboard and in [`../plan-tasks.md`](../plan-tasks.md); the `gate-check` skill prepares the check.

## Template

```markdown
# Gate P<n>: <phase name>

- **Date:** YYYY-MM-DD · **Commit:** <sha on dev> · **Run by:** <name> · **Watched by:** <names>

## Demo
The command(s) run, exactly, and what was shown.

## Gate items
| Item | Result | Evidence (test, log, screenshot, table) |
|---|---|---|

## Tasks and chapter
Handoffs: 8/8 · Report chapter `docs/report/P<n>-*.md`: complete | missing (what)

## Open points carried into the next phase
-
```
