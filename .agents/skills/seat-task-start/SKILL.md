---
name: seat-task-start
description: Start a seat task the right way — read the issue and the seat's row in the plan, check which contracts belong to other seats, then plan before writing code. Use when a student says "I'm starting issue #N", "what's my task", "work on seat N", or begins any new task in this repo.
---

# Seat task start

Every task belongs to one seat for one stage. Getting the scope right before coding is cheaper than undoing a
change that redesigned another seat's interface.

## 1. Find the task

```bash
gh issue view <n>                       # labels: seat-N, field (cyber | iot-ai), stage
```

- Read the seat's row for the current stage in `docs/plan.md` (sections "Stage 1" … "Stage 5"). **Every seat has
  two tasks per stage, a Cybersecurity task and an IoT / AI task, and the holder does both.** Each has its own
  issue (`cyber` or `iot-ai` label); confirm which one this is, and note where the two meet (for example seat 1's
  signing library and its CUSUM, or seat 2's Verifier feeding its twin). The current stage and its deadline are in `docs/gates.md` and the README.
- Note the tag: **COMMIT** work belongs to the stage; **STRETCH** work only starts once the stage's gate work is
  done. If the issue is STRETCH and the gate isn't passed, say so before starting.
- Check who holds the seat this stage in `docs/seats-and-rotation.md`.

## 2. Map the boundaries

- Which contracts in `src/trusttwin/common/` does the task **use**, and which does it **own**?
  Owners: message spec + signing = seat 1; KeyProvider = seat 7; Sensor and Clock = seat 3 (see
  `common/__init__.py` and `docs/plan.md` for the current stage).
- If the task needs a change to a contract it doesn't own, stop and say so. Propose the change in the issue or
  to that seat's holder rather than making it.
- Which hard rules in `AGENTS.md` does this task touch (labels, keys, interfaces, reproducibility, attack safety,
  message format, physics)? List them; they become review points.
- Read the previous holder's handover note for this seat: `docs/handover/stage-<N-1>/seat-<M>.md`, if it exists.

## 3. Plan

- Small task (one module, under ~100 lines): a short plan in the reply is enough.
- Anything larger or multi-session: write `tasks/<SHORT-NAME>-PLAN.md` (see `tasks/README.md`) with goal,
  acceptance criteria from the issue, steps, and the tests that prove each step.
- Check `memory/Dashboard.md` for recent context and open decisions.

## 4. Branch

```bash
git switch dev && git pull
git switch -c <type>/s<seat>-<short-desc>     # e.g. feat/s2-verifier-replay
```

## 5. Tell the student before coding

One short message: the task in one line, what's in scope, what's out of scope (other seats' contracts), the hard
rules it touches, and the plan. Then start, test first where there's logic (`test-driven-development`).
