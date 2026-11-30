# Task plans

A plan file for any task that is bigger than one sitting or touches several files: `tasks/<SHORT-NAME>-PLAN.md`,
for example `tasks/S2-VERIFIER-PLAN.md`. The agent writes it before coding (see the `seat-task-start` skill), keeps
it ticked as work lands, and the next session reads it to pick up exactly where the last one stopped.

Small tasks don't need one; a short plan in the chat is enough.

## Template

```markdown
# <Task> — plan

- **Issue:** #N · **Seat:** N · **Stage:** N · **Branch:** <type>/s<seat>-<desc>
- **Status:** planning | in progress | in review (PR #) | done

## Goal
One or two sentences: what's true when this is done.

## Acceptance criteria
- [ ] From the issue and the seat's row in docs/plan.md, each one testable.

## Out of scope
- Other seats' contracts this must not change.

## Steps
- [ ] 1. … (test: …)
- [ ] 2. … (test: …)

## Decisions and findings
- Date: what was decided or discovered, and why.

## Next step
The single next action.
```

When the task merges, set the status to `done`. Delete plans that are done and no longer useful at the end of the
stage.
