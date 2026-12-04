# 0008 — Tasks and handoffs instead of seat rotation

- **Date:** 2026-12-04
- **Status:** Accepted
- **Deciders:** the team

## Context

The old plan had seven seats, each with a cybersecurity task and an IoT/AI task per stage, and everyone moved one
seat each stage. It forced two unrelated jobs on one person, tied people to areas, and made the stage handover the
only point where knowledge moved.

## Decision

- Each phase has seven single, cohesive tasks. Anyone may take any task whose inputs are done.
- Every finished task leaves a handoff at `docs/handoff/P<n>/P<n>.<m>.md` (template in `docs/handoff/`), written for
  the people who take the tasks it unlocks. Whoever starts a task reads the handoffs of its inputs.
- Who owns which task and what is done is recorded on the team board through `scripts/plan_board.py`, by the
  dashboard or by an agent, and committed in the same PR as the work.
- Branches are named after the task: `feat/p1.3-plant-simulator`.

## Consequences

- Knowledge moves at every task boundary, not once per stage.
- Ownership claims become visible to the team when the PR that carries them merges into `dev`; two people should
  agree before taking the same task.
- `docs/seats-and-rotation.md`, `docs/handover/` and the seat-based skills are removed.
