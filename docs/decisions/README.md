# Decision records

One short file per decision that changes the plan, an interface or the message format. Numbered in order,
never renumbered, and never rewritten: older records keep the words of their time ("Stage 5", "seat"). If a
decision is reversed, write a new record that supersedes the old one.

| # | Decision | Status |
|---|---|---|
| [0001](0001-software-first.md) | Build everything in software first, hardware last (now phase P6) | Accepted |
| [0002](0002-python-uv-monorepo.md) | One Python monorepo managed with uv; Streamlit dashboard | Accepted; Streamlit part superseded by 0007 |
| [0003](0003-split-key-reference-panel.md) | Reference panel has its own identity, key and topic scope | Accepted |
| [0004](0004-ina226-current-sensor.md) | INA226 current sensor | Proposed (confirm in P6.1) |
| [0005](0005-no-required-pr-review.md) | PRs merge on green CI; a review from another student is optional | Accepted |
| [0006](0006-phase-plan-and-supervisor-features.md) | Phases P0–P6 without dates; the supervisor's seven features are required | Accepted |
| [0007](0007-react-fastapi-dashboard.md) | React + FastAPI dashboard instead of Streamlit | Accepted |
| [0008](0008-tasks-and-handoffs.md) | Single tasks and handoffs instead of seat rotation | Accepted |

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
