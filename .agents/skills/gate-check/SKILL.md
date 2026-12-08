---
name: gate-check
description: Check a phase's gate item by item and report what has evidence, what is missing and what blocks it. Use when asked "are we ready for the gate", "where are we on P1", "what's left this phase", or before closing a phase.
---

# Gate check

A phase is done only when its gate demo passes **with evidence**, all eight of its tasks are done with handoffs,
the phase's report chapter in `docs/report/` is complete, and the run is recorded in `docs/gates/P<n>.md`
(`docs/plan-tasks.md`, `docs/workflow.md`). This skill reports the state; it does not tick boxes.

## Procedure

1. Find the current phase: the first phase with unfinished tasks (`uv run python scripts/plan_board.py list
   --phase P<n>`), and its gate list in `docs/plan-tasks.md`.
2. For each gate item:
   - Find the evidence: a test that covers it (run it), a script output, a merged PR, a recorded run.
   - Run what can be run now: `uv run pytest <relevant tests>`, the walking skeleton, the experiment script.
   - Classify: **MET** (evidence linked and re-run this session), **MET_NOT_RERUN** (evidence exists, not re-run:
     say why), **PARTLY** (what's missing), **MISSING**, **BLOCKED** (on what / whom).
3. Tasks: each of the eight is done and its `docs/handoff/P<n>/P<n>.<m>.md` exists. The report chapter has a
   section for every task. The gate demo reruns the previous phase's demo plus the new work.
4. Open work: `gh issue list --milestone "<phase milestone>" --state open`, and open PRs for the phase's tasks.
5. Hard-rule spot check on what landed this phase: nothing in `gateway/` reads `labels/`; no key files tracked
   (`git ls-files | grep -Ei '\.(pem|key|crt|p12|pfx|der|csr)$|\.env$'`); experiments have seeds.

## Report

```
## Gate P<n> — <name>
| Item | Status | Evidence | Task |
|---|---|---|---|
...
Tasks done: k/8 · handoffs: k/8 (missing: …) · report chapter: complete | missing (…)
Gate record: docs/gates/P<n>.md written | not yet
Open issues / PRs: …
Blockers: …
Recommendation: ready | close (what's left) | at risk (why)
```

Only tick a gate item if the user asks (`plan_board.py gate P<n> <item>` or the dashboard), and only with evidence.
