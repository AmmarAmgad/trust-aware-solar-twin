---
name: stage-handover
description: Write a seat's end-of-stage handover note from the template, using git history, issues and PRs as evidence. Use at the end of a stage, before a seat rotation, or when a student asks to write or check their handover note.
---

# Stage handover

At the end of each stage, every seat holder writes a note for the next holder of that seat. Students rotate seats
every stage, so this note is how the work survives the rotation. Gates require all 7 notes.

Template: `docs/handover/TEMPLATE.md`. Save as `docs/handover/stage-N/seat-M.md`.

## 1. Gather evidence (don't write from memory)

```bash
gh issue list --label seat-M --state all --search "milestone:\"<stage milestone>\""
gh pr list --state all --search "s<M>-" --limit 50
git log --oneline origin/dev --grep "s<M>" --since <stage start>
```

- Who holds the seat now and next stage: `docs/seats-and-rotation.md` (rotation table).
- What the gate asks of this seat: `docs/gates.md` for stage N, and the seat's row in `docs/plan.md`.
- Previous note for continuity: `docs/handover/stage-<N-1>/seat-M.md`.

## 2. Fill the template

- **What works:** only what has a test or a recorded run. Link the test file or PR.
- **How to run it and its tests:** real commands, run this session. If not run, write `NOT_VERIFIED`.
- **What is unfinished:** open issues and partial work, as checkboxes, with issue numbers.
- **Known problems and gotchas:** things the next holder would otherwise rediscover the hard way (flaky test,
  a config that must match another seat's, a tuning value and why).
- **Key files:** the 3–8 files the next holder should open first.
- **Open issues and PRs:** numbers and one line each.
- **Gate status for this seat:** passed / partly / not passed. Be honest; "partly" is fine.

## 3. Check

- The note names real files that exist (`ls` them).
- No keys, passwords or personal data.
- The student who holds the seat reviews the note. It goes in through a normal PR (`docs/s<M>-handover-stage-N`).
- Add a line to `memory/Dashboard.md` if the handover records a decision or problem other seats should know.
