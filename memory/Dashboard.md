---
updated: 2026-12-04
---

# Dashboard

The one "where are we now" note. Keep it under a screen; link rather than copy. Sources of truth:
[`docs/plan.md`](../docs/plan.md) · [`docs/plan-tasks.md`](../docs/plan-tasks.md) · the dev dashboard
(`uv run python scripts/plan_board.py serve`) · [`docs/workflow.md`](../docs/workflow.md) ·
[`docs/decisions/`](../docs/decisions/README.md).

## Current state

- **New plan in force (4 Dec 2026):** phases P0–P6, seven tasks each, no dates; the supervisor's seven features are
  required ([0006](../docs/decisions/0006-phase-plan-and-supervisor-features.md)). Seat rotation is gone; anyone
  takes any ready task and leaves a handoff ([0008](../docs/decisions/0008-tasks-and-handoffs.md)).
- **Phase P0 (Analysis & design)** is next. Ready now: P0.1 Requirements & use cases, P0.5 Data sources,
  P0.6 Physics spec. The rest of P0 follows P0.1 → P0.2.
- Dashboard: Streamlit is dropped; FastAPI + React come in P1.7 ([0007](../docs/decisions/0007-react-fastapi-dashboard.md)).
- No product code yet beyond package stubs and a smoke test; `scripts/plan_board.py` and the dev dashboard exist.
- GitHub: private repo `AmmarAmgad/trust-aware-solar-twin`, working branch `dev`
  ([[2026-11-30-dev-working-branch]]). Reviews optional ([0005](../docs/decisions/0005-no-required-pr-review.md)).

## In flight

| Task | Owner | Where |
|---|---|---|
| _see the dashboard_ | | |

## Open questions

- Panel datasheets (Voc, Isc, Pmax, coefficients); battery and load in the real prototype.
- Dev dashboard online: GitHub Pages from `dev` (`.github/workflows/pages.yml`), read-only and public by link;
  Pages must be switched on in the repo settings (Source: GitHub Actions).
- University deliverables and dates.

## Recent notes

- [[2026-12-04-replan-phases]]
- [[2026-11-30-dev-working-branch]]
