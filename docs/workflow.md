# How we work: tasks, handoffs and phases

Replaces the old seat rotation ([decision 0008](decisions/0008-tasks-and-handoffs.md)). The plan is in
[`plan.md`](plan.md); the task list in [`plan-tasks.md`](plan-tasks.md); the live view in the
[dev dashboard](dashboard/index.html).

## Team

| Name | GitHub |
|---|---|
| Ammar | [@AmmarAmgad](https://github.com/AmmarAmgad) (also owns the repo and its docs) |
| Megz | [@mohhaamedll](https://github.com/mohhaamedll) |
| Bondok | [@muhammedmamdoh](https://github.com/muhammedmamdoh) |
| Omar | [@omar032-AI](https://github.com/omar032-AI) |
| Asseel | [@asseeltarek123](https://github.com/asseeltarek123) |
| Tuqa | [@tuqamohamed5](https://github.com/tuqamohamed5) |
| Tasbih | [@taspiihalazap](https://github.com/taspiihalazap) |

## The model

- The work is split into **phases P0–P6**. Each phase has **seven tasks** (P1.1 … P1.7) and a **gate**.
- A task is one cohesive job with a "done when" line, inputs (the tasks it depends on) and outputs (the tasks it
  unlocks). Dependencies can point to an earlier phase or to an earlier task in the same phase.
- **Anyone may take any task whose inputs are done.** Nobody is tied to a seat or an area. Over the project, try to
  take tasks from different tracks so everyone touches security, physics and AI.
- **The handoff is how work survives.** Every finished task leaves `docs/handoff/P<n>/P<n>.<m>.md`. Whoever takes a
  task that depends on it reads that file first.
- **No dates.** A phase ends when its gate passes with evidence and all seven handoffs exist.

## One task, start to finish

You can do each step from the dashboard or by telling your AI agent; both go through `scripts/plan_board.py`, so the
board stays the single source of truth.

| Step | You | Board / repo |
|---|---|---|
| 1. Pick | Choose a ready task ("Take it" on the dashboard, or tell the agent "I'm starting P1.3") | `plan_board.py assign P1.3 <name>` |
| 2. Read | Read the task and the handoffs of its inputs | `plan_board.py show P1.3` |
| 3. Plan | Agree the plan with your agent | `tasks/P1.3-PLAN.md` for anything bigger than one sitting |
| 4. Start | Branch from `dev`, mark it in progress | `git switch -c feat/p1.3-plant-simulator` · `plan_board.py start P1.3 --owner <name>` |
| 5. Build | Code with tests; run pytest, ruff check, ruff format --check | |
| 6. Hand off | Write the handoff from [the template](handoff/TEMPLATE.md) | `docs/handoff/P1/P1.3.md` |
| 7. Done | Mark it done (refused until the handoff exists) | `plan_board.py done P1.3` |
| 8. PR | Open a PR into `dev` with `Closes #<issue>`, then link it on the board (shows "in review") | board change, handoff and code in **one** PR · `plan_board.py pr P1.3 <number>` |
| 9. Merge | You merge on GitHub once CI is green | the task shows ✓ and the next tasks become ready |

The dashboard prompt (**Copy prompt** on any task) gives your agent all of this in one message.

## Rules for tasks

- **Stay inside the task.** If the work needs a change in another task's area or a contract it only uses, stop and
  raise it: an issue, or a note in your PR.
- **Contracts (C1–C16)** are owned by the tasks listed in `plan-tasks.md`. Draft contracts can change with a note to
  the tasks that use them; **frozen** ones need a record in [`decisions/`](decisions/).
- **Inputs not done?** You may read ahead and plan, but the board refuses `start` until every input is done.
- **Two people want the same task?** The first one assigned on `dev` has it. Talk before taking a task someone else
  owns.
- **Too big?** Split it into issues inside the same task; the task finishes when all of them are merged.

## Phase gates

A gate item is ticked only with evidence: a test, a script output, a recorded run or a merged PR. Use the
`gate-check` skill before declaring a phase done, then tick the items on the dashboard (or
`plan_board.py gate P1 2`).

## GitHub

- **Issues:** one per task, created when its phase starts, titled `P1.3 Plant simulator`, labelled with the phase
  (`P1`), its track (`sec`, `phy`, `ai`, `plat`, `dec`, `ui`, `exp`, `hw`) and `task`, in the phase milestone.
- **Branches:** `<type>/p<n>.<m>-<short-desc>`; types `feat`, `fix`, `docs`, `test`, `exp`, `chore`. Work that is not a
  task (repo tooling, docs fixes) uses a short description without a task id, e.g. `docs/fix-readme-links`.
- **PRs:** into `dev`, green CI, squash and merge ([`../CONTRIBUTING.md`](../CONTRIBUTING.md)).
