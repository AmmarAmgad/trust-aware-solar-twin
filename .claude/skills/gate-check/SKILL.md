---
name: gate-check
description: Check the current stage's gate in docs/gates.md item by item and report what has evidence, what is missing and what blocks it. Use when asked "are we ready for the gate", "where are we on stage N", "what's left this stage", or before a stage deadline.
---

# Gate check

A stage is done only when its gate passes **with evidence** and every seat's handover note is written
(`docs/gates.md`). This skill reports the state; it does not tick boxes.

## Procedure

1. Find the current stage and deadline (README status table, `docs/gates.md`). Compute days remaining from today.
2. For each checkbox in that gate:
   - Find the evidence: a test that covers it (run it), a script output, a merged PR, a recorded run.
   - Run what can be run now: `uv run pytest <relevant tests>`, the walking skeleton, the experiment script.
   - Classify: **MET** (evidence linked and re-run this session), **MET_NOT_RERUN** (evidence exists, not re-run:
     say why), **PARTLY** (what's missing), **MISSING**, **BLOCKED** (on what / whom).
3. Handover notes: count files in `docs/handover/stage-N/` against the 7 seats.
4. Open work: `gh issue list --milestone "<gate milestone>" --state open`, grouped by seat. Flag any STRETCH
   issue being worked on while COMMIT gate items are still missing.
5. Hard-rule spot check on what landed this stage: nothing in `gateway/` reads `labels/`; no key files tracked
   (`git ls-files | grep -Ei '\.(pem|key|crt|p12|pfx|der|csr)$|\.env$'`); experiments have seeds.

## Report

```
## Gate N — <name> — due <date> (<d> days left)
| Item | Status | Evidence | Owner seat |
|---|---|---|---|
...
Handover notes: k/7 (missing: seat …)
Open gate issues: … (by seat)
Blockers: …
Recommendation: on track | at risk (why) | will slip (what to cut — STRETCH first)
```

Only tick a box in `docs/gates.md` if the user asks, and only with the evidence link next to it.
