# Decision records

One short file per decision that changes the plan, an interface or the message format. Numbered in order,
never renumbered, and never rewritten: older records keep the words of their time ("Stage 5", "seat"). If a
decision is reversed, write a new record that supersedes the old one.

| # | Decision | Status |
|---|---|---|
| [0001](0001-software-first.md) | Build everything in software first, hardware last (now phase P6) | Accepted |
| [0002](0002-python-uv-monorepo.md) | One Python monorepo managed with uv; Streamlit dashboard | Accepted; Streamlit part superseded by 0007, `firmware/` location by 0010 |
| [0003](0003-split-key-reference-panel.md) | Reference panel has its own identity, key and topic scope | Accepted |
| [0004](0004-ina226-current-sensor.md) | INA226 current sensor | Proposed (confirm in P5.8) |
| [0005](0005-no-required-pr-review.md) | PRs merge on green CI; a review from another student is optional | Accepted |
| [0006](0006-phase-plan-and-supervisor-features.md) | Phases P0–P6 without dates; the supervisor's seven features are required | Accepted; phase structure and optional items superseded by 0009 |
| [0007](0007-react-fastapi-dashboard.md) | React + FastAPI dashboard instead of Streamlit | Accepted |
| [0008](0008-tasks-and-handoffs.md) | Single tasks and handoffs instead of seat rotation | Accepted; "anyone takes any ready task" superseded by 0009 |
| [0009](0009-plan-v2-eight-tasks-and-virtual-hardware.md) | Plan v2: eight tasks per phase, one per person, a virtual-hardware track, per-phase report chapters | Accepted |
| [0010](0010-public-repo-and-hardware-simulation-tools.md) | Public repo under MIT; Wokwi + esp32sim running one firmware in `hardware/` | Accepted; tool rules, version pin, `boot_id` and findings superseded by 0011 |
| [0011](0011-hardware-approach-left-to-the-task-owners.md) | Hardware approach left to the task owners: tools are a starting point, the tool tests don't shape the work | Accepted |
| [0012](0012-load-relay-on-the-main-node.md) | A load relay on the main node, commanded by the energy scheduler through the broker, is the one actuator | Accepted |
| [0013](0013-task-owners-review-their-tasks.md) | Each task's owner reviews it once it is done; Ammar reviewed all of P0 | Accepted |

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
