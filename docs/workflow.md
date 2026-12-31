# How we work: phases, tasks, handoffs and gates

The plan is in [`plan.md`](plan.md), the task list in [`plan-tasks.md`](plan-tasks.md) and the live view in the
[dev dashboard](dashboard/index.html). The model below is [decision 0009](decisions/0009-plan-v2-eight-tasks-and-virtual-hardware.md),
built on the handoffs of [decision 0008](decisions/0008-tasks-and-handoffs.md).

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
| Mohamed | [@muhammeedd1](https://github.com/muhammeedd1) |

## The model

- The work is split into **seven phases, P0–P6**. Each phase has **eight tasks** (P1.1 … P1.8), one per person, a
  **gate demo** and a **report chapter**.
- A task is one cohesive job with its work, an **output** you can point at, a **"done when"** line anyone can check,
  and what it **continues from**.
- **Task 8 of P0–P5 is the virtual-hardware task.** It runs our real firmware in Wokwi or esp32sim and connects it
  to that phase's software. P6 replaces the emulated boards with real ones.
- **No dates.** The suggested pace in `plan.md` fits about 4–5 months. A phase ends when its gate passes.

## A phase, start to finish

| When | What happens |
|---|---|
| **Start** | The eight tasks are assigned, one per person. Rotate: don't take the same kind of task (security, physics, AI, dashboard, hardware, experiments) twice in a row, so everyone touches every area. The board refuses a second task for the same person in one phase. |
| **During** | Everyone works in parallel. A task's earlier-phase inputs are done (that's why it could start); read their handoffs first. **Same-phase links** never wait: build against the contract (C1–C17) or a small fixture, and say in the handoff what the join must check. |
| **Join** | A short session near the end where the owners connect the real parts in place of the fixtures and fix what doesn't fit. |
| **Review** | Each owner reviews their own finished task ([decision 0013](decisions/0013-task-owners-review-their-tasks.md)): does it fit the other tasks now that they are joined, and does it deliver its output and its "done when"? Run it with the `task-review` skill after the task and its linked tasks have merged: fixes go in a small PR, findings for other tasks go to their owners through the inbox, and the review is recorded in a `## Review` section at the end of the handoff. Ammar may review a whole phase himself instead; the gate record says who reviewed what. |
| **Gate** | Run the gate demo once, which is the previous phase's demo plus the new work. Record it in `docs/gates/P<n>.md` (command, commit, result, screenshot or log, and who reviewed each task). Check that all eight handoffs exist and the report chapter is complete. Use the `gate-check` skill, then tick the gate items on the dashboard. |

## One task, start to finish

You can do each step from the dashboard or by telling your AI agent; both go through `scripts/plan_board.py`, so the
board stays the single source of truth.

| Step | You | Board / repo |
|---|---|---|
| 1. Pick | Take your task for this phase ("Take it" on the dashboard, or tell the agent "I'm starting P1.3") | `plan_board.py assign P1.3 <name>` |
| 2. Read | Read the task, the handoffs of the tasks it continues from, and the handoffs of finished tasks that affect it | `plan_board.py show P1.3` |
| 3. Plan | Agree the plan with your agent | `tasks/P1.3-PLAN.md` for anything bigger than one sitting |
| 4. Start | Branch from `dev`, mark it in progress | `git switch -c feat/p1.3-plant-simulator` · `plan_board.py start P1.3 --owner <name>` |
| 5. Build | Code or document with tests; run pytest, ruff check, ruff format --check | |
| 6. Hand off | Write the handoff from [the template](handoff/TEMPLATE.md) and your section of the phase's report chapter | `docs/handoff/P1/P1.3.md` · `docs/report/` |
| 7. Done | Mark it done (refused until the handoff exists) | `plan_board.py done P1.3` |
| 8. PR | Merge `origin/dev` into your branch, read any newly finished handoff that affects your task, then open a PR into `dev` with `Closes #<issue>` | `plan_board.py affected P1.3` · code, handoff, report section and board change in **one** PR |
| 9. Merge | You merge on GitHub once CI is green | the task shows ✓ on the dashboard |

The dashboard prompt (**Copy prompt** on any task) gives your agent all of this in one message.

## Rules for tasks

- **Stay inside the task.** If the work needs a change in another task's area or a contract it only uses, stop and
  raise it: an issue, or a note in your PR.
- **Contracts (C1–C17)** are owned by the tasks listed in `plan-tasks.md`. Draft contracts can change with a note to
  the tasks that use them; **frozen** ones need a record in [`decisions/`](decisions/).
- **Earlier-phase inputs not done?** You may read ahead and plan, but the board refuses `start` until they are.
- **Same-phase links** are not inputs: never wait for them, and never build on their unmerged code. Use the
  contract or a fixture.
- **Finished work that affects you.** When a task is marked done, the ids that start the lines of its handoff's
  "For the next tasks" section are stored on the board. Any task named there, any task using or owning a contract
  it owns or names, and its same-phase links then show "affected by" it: in `plan_board.py show`, on the
  dashboard, in **Copy prompt** and before the PR. Nobody has to pass the message on, but the handoff has to name
  them (see [the template](handoff/TEMPLATE.md)).
- **Too big?** Split it into issues inside the same task; the task finishes when all of them are merged.
- **Can't do your task this phase?** Tell the team early. Swap tasks with someone (the board allows one task per
  person per phase, so it is a swap, not a second task). If nobody can take it, raise it before the gate.

## Report chapters

Each phase writes one chapter in [`report/`](report/README.md). Every task adds a short section: what was built,
why, and the evidence (test, run or table). The gate checks the chapter is complete. In P5 the earlier chapters get
the final numbers. In P6 the chapters are assembled into the final report (P6.8).

## Inbox: handing work to a teammate

Send work requests and notes through the **inbox** instead of a chat message, so they are tracked until done.

- **What a message is:** from one teammate to another, or to **Everyone**, either a **request** (something to do) or a **note** (for
  information). It can name a task (`P1.5`) and an issue opened for it. Ask your agent: "notify Tasbih that P1.5
  needs …", "tell Ammar what I changed". The agent shows you the draft before sending.
- **Where it shows:** the icon at the top right of the local dashboard (`plan_board.py serve`), for whoever picks
  that name in "I am". It has **Received** and **Sent**, a count of what is new, and on each message: **Copy for
  Claude**, the **Issue** link if there is one, **Mark as read**, and **Mark done** for requests. The online
  dashboard shows only that the inbox is for the project's developers.
- **Sending one:** press **New message** in the inbox, or ask your agent.
- **To Everyone:** the whole team gets it, except you. Each person marks their own copy as read, and a request as done;
  you see how many have and who is left ("DONE 3 OF 7"). A merged PR does not close it, since one person's PR does not
  mean the others have done it. Someone sees it once their clone has this feature (pull `dev`, restart the dashboard).
- **Working on a request:** press "Copy for Claude" and paste it to your agent to plan the fix. The copied text
  ends with the line `Inbox: m-<n>`; put it in the PR's description. When that PR merges, the sender sees the
  request **done**. A request finished without a PR is marked done by hand. Read marks are shared, so the sender
  sees when you have read it.
- **Where messages live:** `inbox.json` on the repo's `inbox` branch, never `dev` or `main`. The board tool reads
  and writes it with git plumbing (your checked-out branch and files are not touched), so a message reaches
  everyone within a minute with no PR and no email. The repo is public, so a message is as readable as any file
  in it: nothing private.
- **From a terminal:** `plan_board.py inbox`, `inbox read m-<n>`, `inbox send <name or Everyone> …`, `inbox mark-read m-<n>`,
  `inbox done m-<n>` (the `inbox` skill lists them).

## GitHub

- **Issues:** one per task, created when its phase starts, titled with the task id and name
  (`P1.3 Build the plant simulator (clean day)`), labelled with the phase (`P1`), its track (`sec`, `phy`, `ai`,
  `plat`, `dec`, `ui`, `exp`, `hw`) and `task`, in the phase milestone.
- **Branches:** `<type>/p<n>.<m>-<short-desc>`; types `feat`, `fix`, `docs`, `test`, `exp`, `chore`
  (`plan_board.py show` suggests one). Work that is not a task (repo tooling, docs fixes) uses a short description
  without a task id, e.g. `docs/fix-readme-links`.
- **PRs:** into `dev`, green CI, squash and merge ([`../CONTRIBUTING.md`](../CONTRIBUTING.md)).
