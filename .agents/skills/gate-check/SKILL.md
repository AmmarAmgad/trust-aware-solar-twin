---
name: gate-check
description: Check a phase's gate item by item and report what has evidence, what is missing and what blocks it, including which tasks have been reviewed by their owners; when everything is met, write the gate record and close the gate with the user's approval. Use when asked "are we ready for the gate", "where are we on P1", "what's left this phase", "close the gate", or before closing a phase.
---

# Gate check

A phase is done only when its gate demo passes **with evidence**, all eight of its tasks are done with handoffs,
each task has been **reviewed by its owner** ([decision 0013](../../../docs/decisions/0013-task-owners-review-their-tasks.md);
Ammar may review a phase himself instead), the phase's report chapter in `docs/report/` is complete, and the run is
recorded in `docs/gates/P<n>.md` (`docs/plan-tasks.md`, `docs/workflow.md`). Part A reports; part B closes. Ticking a
gate item always needs the user's approval for that item.

## A. Check

1. Find the current phase: the first phase with unfinished tasks (`uv run python scripts/plan_board.py list
   --phase P<n>`), and its gate list in `docs/plan-tasks.md`.
2. For each gate item:
   - Find the evidence: a test that covers it (run it), a script output, a merged PR, a recorded run.
   - Run what can be run now: `uv run pytest <relevant tests>`, the walking skeleton, the experiment script.
   - Classify: **MET** (evidence linked and re-run this session), **MET_NOT_RERUN** (evidence exists, not re-run:
     say why), **PARTLY** (what's missing), **MISSING**, **BLOCKED** (on what / whom).
3. Tasks: each of the eight is done and its `docs/handoff/P<n>/P<n>.<m>.md` exists. The report chapter has a
   section for every task. The gate demo reruns the previous phase's demo plus the new work.
4. **Reviews:** each handoff has a `## Review (<date>, <reviewer>)` section (written by `task-review`), or the gate
   record of a phase Ammar reviewed himself says so. Read each one: findings still **Open** there are open work for
   this gate. For every task **without** a review, draft an inbox reminder to its owner (request, task = that task,
   title "Review your task P<n>.<m> before the gate", text: run `task-review` for it, after the tasks it links to have
   landed). The drafts go out through the `inbox` skill's single approval, together with any other drafts.
5. Open work: `gh issue list --milestone "<phase milestone>" --state open`, open PRs for the phase's tasks, and the
   inbox requests about this phase's tasks that are not done (`plan_board.py inbox --me <name>`, Sent and Received).
6. Hard-rule spot check on what landed this phase: nothing in `gateway/` reads `labels/`; no key files tracked
   (`git ls-files | grep -Ei '\.(pem|key|crt|p12|pfx|der|csr)$|\.env$'`); experiments have seeds.

### Report

```
## Gate P<n> — <name>
| Item | Status | Evidence | Task |
|---|---|---|---|
...
Tasks done: k/8 · handoffs: k/8 (missing: …) · report chapter: complete | missing (…)
Reviews: k/8 (missing: P… <owner> → reminder drafted) · open review findings: …
Gate record: docs/gates/P<n>.md written | not yet
Open issues / PRs / inbox requests: …
Blockers: …
Recommendation: ready to close | close (what's left) | at risk (why)
```

## B. Close (when the user says "close the gate" and the report says ready, or they accept what is left)

1. **Run the demo once** and keep its command, commit, result and log or screenshot.
2. **Write `docs/gates/P<n>.md`**, following `docs/gates/P0.md`:
   - the demo (command, commit, result, evidence);
   - the gate items, each with its status and evidence;
   - **per-task review table**: task, title, owner, who reviewed, the review's PRs, link to its Review section;
   - work done ahead of plan (later-phase work that landed early), with PRs;
   - **open points carried into the next phase**, each with the task that now owns it;
   - the checks run on `dev` before the record (pytest, ruff, board check) and their results.
3. **Report chapter:** add the chapter's introduction (what the phase built, in plain words) and put the task
   sections in task order, if they are not already.
4. **Show the user** the record and the introduction. Ask about **each gate item to tick**, with its evidence;
   tick only the approved ones (`plan_board.py gate P<n> <item>`).
5. Update `memory/Dashboard.md` (the phase is closed; what the next phase must know) and write a session note.
6. One PR (`docs/gate-p<n>`) with the record, the chapter, the board files and memory; `pr-ready`, push, give the
   link and stop.

Open points that belong to an owned task can also go to their owner as inbox requests (the `inbox` skill's
"Hand findings to their owners"), in the same approval as any review reminders.
