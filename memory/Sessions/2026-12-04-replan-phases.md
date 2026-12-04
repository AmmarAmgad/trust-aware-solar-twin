---
date: 2026-12-04
task: repo           # repo-wide work, not a plan task
branch: docs/replan-phases
---

# Re-plan to phases P0–P6 and the dev dashboard

## Done

- Agreed the new plan with the team owner and the supervisor: core trust system + seven required features,
  phases P0–P6 without dates, single tasks with handoffs, React + FastAPI, Gemini assistant.
- Built the dev dashboard (`docs/dashboard/`) and `scripts/plan_board.py`, the one tool the dashboard and agents
  use to change the board; `docs/plan-tasks.md` is generated from it.
- Rewrote the plan and every doc, rule, skill and template that referred to stages, seats, STRETCH or Streamlit.
  Removed the old plan, its PDF, gates.md, seats-and-rotation.md, handover/ and the Streamlit placeholder.

## Verified

- See the PR for the commands run and their results.

## Not done / not verified

- Hosting the dashboard online: deferred by decision of the team owner.
- Board claims become visible to the team only when the PR carrying them merges.

## Next step

- Start P0: P0.1, P0.5 and P0.6 are ready.

## Links

- Decisions 0006, 0007, 0008; `docs/workflow.md`.
