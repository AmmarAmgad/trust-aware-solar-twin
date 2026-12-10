---
name: task-start
description: Start a plan task the right way — read the task on the board, the handoffs of its inputs and the contracts it owns and uses, explain what is needed, then plan and branch before writing code. Use when a student says "I'm starting P0.5", "what's my task", "take P1.3 for me", or begins any task in this repo.
---

# Task start

Every unit of work is a task (`P<n>.<m>`) on the team board. Getting the scope and the inputs right before coding
is cheaper than undoing a change that redesigned another task's contract.

## 1. Read the task and its inputs

```bash
uv run python scripts/plan_board.py show P0.5     # work, output, done-when, inputs, same-phase links, contracts
gh issue view <n>                                 # if the task has an issue
```

- Read the task's row in `docs/plan-tasks.md` and its phase goal in `docs/plan.md`.
- **Read every input's handoff** (`docs/handoff/P<n>/P<n>.<m>.md`). Inputs (`deps`) are earlier-phase tasks; if one
  is not done, say so first: the board refuses `start` until it is. Reading ahead and planning is fine; building on
  an unfinished input is not.
- **Read the handoffs `show` lists under "already done and affects this task".** These are finished tasks that
  are not inputs but change something for this one: a same-phase link, a contract this task owns or uses, or a
  handoff that names this task. They are never waited for, but what is already done must be built on, not
  rediscovered at the end of the phase.
- **Same-phase links** start at the same time and are never waited for. Plan to build against the shared contract
  or a small fixture, and note in the handoff what the end-of-phase join must check.
- One task per person per phase: if the student already owns a task in this phase, the board refuses a second.
- Read `memory/Dashboard.md` and the newest relevant note in `memory/Sessions/`.

## 2. Map the boundaries

- Contracts (C1–C17, `docs/plan-tasks.md` § Cross-track contracts): which does the task **own** (it defines them),
  which does it only **use** (it must not reshape them)? Frozen contracts change only through `docs/decisions/`.
- If the work needs a change in a contract it only uses, or in another task's area, stop and say so.
- Which hard rules in `AGENTS.md` does it touch (labels, keys, interfaces, reproducibility, attack safety, message
  format, physics, trusted decisions)? List them; they become review points.
- Read the `.github/instructions/` files for the folders it will touch.

## 3. Explain before coding

One short message to the student: the task in one line, its output and "done when", what the inputs' handoffs and
the affecting handoffs say that matters, which same-phase tasks it works with and through which contract, what is in and out of scope, the hard
rules it touches, and the handoff and report section it will have to write. Then wait for "plan".

## 4. Plan

- Small task (one module, under ~100 lines): a short plan in the reply is enough.
- Otherwise write `tasks/P0.5-PLAN.md` (template in `tasks/README.md`): goal, acceptance criteria from the
  "done when" line, steps with the tests that prove each one.

## 5. Branch and claim

```bash
git switch dev && git pull
git switch -c feat/p0.5-data-downloads          # <type>/p<n>.<m>-<short-desc>; `show` suggests the type
uv run python scripts/plan_board.py start P0.5 --owner <name>
```

Then build, test first where there's logic (`test-driven-development`). Finish with the `task-handoff` skill.
