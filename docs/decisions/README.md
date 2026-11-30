# Decision records

One short file per decision that changes the plan, an interface or the message format. Numbered in order,
never renumbered. If a decision is reversed, write a new record that supersedes the old one.

| # | Decision | Status |
|---|---|---|
| [0001](0001-software-first.md) | Build everything in software first, hardware in Stage 5 | Accepted |
| [0002](0002-python-uv-monorepo.md) | One Python monorepo managed with uv; Streamlit dashboard | Accepted |
| [0003](0003-split-key-reference-panel.md) | Reference panel has its own identity, key and topic scope | Accepted |
| [0004](0004-ina226-current-sensor.md) | INA226 current sensor | Proposed (confirm at Stage 5) |
| [0005](0005-no-required-pr-review.md) | PRs merge on green CI; a review from another student is optional | Accepted |

## Template

```markdown
# NNNN — Title

- **Date:** YYYY-MM-DD
- **Status:** Proposed | Accepted | Superseded by NNNN
- **Deciders:**

## Context
Why we needed to decide.

## Decision
What we chose.

## Consequences
What this makes easier or harder; what to check later.
```
