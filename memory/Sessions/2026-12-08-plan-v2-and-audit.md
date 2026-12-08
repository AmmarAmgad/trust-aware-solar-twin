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
- New plan PDF `docs/references/plan-2026-12-08.pdf` (plan.md + task appendix; markdown + headless Edge). The 4 Dec
  PDF, the re-plan drafts and old tool screenshots moved to `../archive/` outside the repo.
- esp32sim has no GitHub fork: the two patches were saved as patch files in `../hardware-sim-workspace/esp32sim-patches/`
  with the upstream commit; P0.8 turns them into a setup script and a CI-built download.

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
- Later the same day, decision 0011: the tool tests must not shape the hardware work. Version pin, `boot_id`,
  firmware details, parts fixes and the esp32sim setup method were removed from the tasks and docs; the tools are a
  starting point and P0.8's owner chooses the approach. Don't point task owners at the test notes or patches.
