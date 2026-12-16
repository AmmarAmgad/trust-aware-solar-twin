---
name: task-review
description: Review a finished plan task as its owner (decision 0013) — check it against its "done when", its contracts, the tasks it joins and the hard rules, fix what belongs to the task, hand other owners their findings through the inbox, and record the review in the handoff. Use when someone says "review my task", "review P1.5", "I need to review P1.4 before the gate", or when gate-check reports a task without a review.
---

# Task review

From P1 on, **each owner reviews their own finished task** ([decision 0013](../../../docs/decisions/0013-task-owners-review-their-tasks.md)):
does it fit the other tasks now that they are joined, and does it deliver its output and its "done when"? This is the
review Ammar ran for every P0 task, as a repeatable workflow. It is not `pr-review` (an optional read of one PR):
it looks at the whole task as it stands on `dev`.

**When:** after the task is merged and the same-phase tasks it links to have landed, any time before the phase
gate. If a linked task is still open, say so: the review can run, but the fit with that task is `NOT_VERIFIED`.

## 1. Gather

Work on an up-to-date `dev` (`git switch dev && git pull --ff-only`; do not switch away from a branch with work in
it without asking).

```bash
uv run python scripts/plan_board.py show P1.5       # done-when, output, links, contracts, handoffs to read
uv run python scripts/plan_board.py affected P1.5   # finished tasks that affect it, and why
```

Read:
- the task's handoff (`docs/handoff/P<n>/P<n>.<m>.md`), its report section (`docs/report/`) and its code and tests;
- every contract it **owns or uses**, from its file (`docs/message-spec.md`, `docs/store.md`, `docs/api.md`,
  `docs/interfaces.md`, …);
- the handoffs of its inputs, of its same-phase links and of every task `affected` lists;
- the newest gate record (`docs/gates/`) and decisions in `docs/decisions/` newer than the task: rules that changed
  after the task was written are the most common finding;
- the folder rules in `.github/instructions/` for the paths the task touched.

## 2. Check (the same depth as the P0 reviews)

| Check | How |
|---|---|
| "Done when" met, output exists | Point at the file, test or run for each part of the line |
| Contracts match the code | Each rule in each owned/used contract: is it enforced, and tested? Note rules the code adds that the contract does not say |
| Fits the joined tasks | Do the linked tasks call it the way it works? Read their code where they use it; run their tests |
| Hard rules (AGENTS.md) | Labels never reach `gateway/`; no keys, certs or `.env` tracked or logged; main and reference never share a key; Clock/Sensor/KeyProvider only (no `time.time()` in devices or gateway); seeds and saved configs; message format v1 only |
| Tests and checks | Run `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run python scripts/plan_board.py check`. Note skipped tests and why they skip |
| Docs current | Handoff, report section, `docs/architecture.md` if a boundary changed; stale handoff text is a finding |
| Security requirements | SR-ids in `docs/threat-model.md` that name this task: is there evidence for each? |

Classify each finding: **High** (wrong behaviour, a broken hard rule, a contract violated), **Medium** (missing
evidence, a gap a later task will hit), **Low** (stale text, naming, small cleanups). Every finding needs evidence:
`file:line`, a command and its output, or the contract line. A suspicion without evidence is a question, not a
finding.

## 3. Report

```
## Review of P<n>.<m> <title> — <owner>, <date>
Checked: done-when · contracts <C-ids> · joined with <task ids> · hard rules · tests (<result>) · docs
| # | Severity | Finding | Evidence | Belongs to |
|---|---|---|---|---|
Open decisions: …
```

"Belongs to" is the task (and so the owner) whose code or doc must change: this task, a linked task, a later task,
or a contract (its owner task).

## 4. Decide, then fix this task's findings

- Ask every open decision as options with a recommendation before changing anything that has more than one sane
  fix. Do not redesign a contract the task only uses; a frozen contract needs a decision record.
- Fix the findings that belong to **this task** on a branch `fix/p<n>.<m>-review`: a bug fix gets a test that fails
  before the fix; docs and report change in the same PR.
- Run the checks again, then `pr-ready`, push, open the PR into `dev`, give the link and stop.

## 5. Hand the other findings to their owners

Findings that belong to someone else's task go through the **`inbox` skill, "Hand findings to their owners"**: one
set of drafts, one approval, then send. Never edit another owner's task yourself.

## 6. Record the review in the handoff

Append to the task's handoff, after "For the next tasks" (a new `## ` heading, so the board does not read it as
task ids), in the review PR:

```markdown
## Review (<date>, <reviewer>)

- **Checked:** done-when; contracts C…; joined with P…; hard rules; `uv run pytest` (<n> passed, <k> skipped: why);
  ruff; board check.
- **Findings:** <n> (High <a>, Medium <b>, Low <c>).
- **Fixed in this task:** #<PR> — <one line each>.
- **Sent to other owners:** m-<id> to <name> (<task>): <title>; issue #<n> if one was opened.
- **Open:** what is still not done, and who has it. `NOT_VERIFIED` items with the reason.
```

If the review finds nothing, still write the section ("Findings: none") so the gate can see the review happened.
gate-check reads these sections for its per-task review table.
