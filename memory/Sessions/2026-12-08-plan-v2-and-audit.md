---
date: 2026-12-08
task: repo           # repo-wide work, not a plan task
branch: docs/plan-v2-and-audit
---

# Plan v2 (8 people, virtual hardware) and a full repo audit

## Done

- Tool-selection tests outside the repo (esp32sim with a live view, Wokwi in the browser and in VS Code with the
  local gateway, two nodes, sliders, attacks). Findings are in decision 0010. None of that code is in the repo or
  counts as done.
- Plan v2 (decision 0009): 7 phases × 8 tasks, one per person, task 8 = virtual hardware, per-phase report chapters,
  gate records, contract C17. Written into the board through `plan_board.py`.
- `plan_board.py`: `links` (same phase, never waited for) vs `deps` (earlier phases); `output` and `type` fields;
  one task per person per phase; `show` prints links, output and a branch name. Dashboard updated to match.
- Audit: every doc, rule, skill, template and the dashboard brought in line; MIT `LICENSE` added.

## Verified

- See the PR for the commands run and their results.

## Not done / not verified

- GitHub issues #6–#12, phase labels and milestones still use the old names; P0.8 has no issue yet (to update after
  the PR, with the owner's go-ahead).
- Repo visibility is still private; switching to public is the owner's action.

## Next step

- Merge the PR, sync GitHub, then assign the eight P0 tasks.

## Links

- Decisions 0009, 0010; `docs/workflow.md`; `docs/plan.md`.
