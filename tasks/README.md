# Task plans

A plan file for any task that is bigger than one sitting or touches several files: `tasks/P<n>.<m>-PLAN.md`,
for example `tasks/P2.2-PLAN.md`. The agent writes it before coding (see the `task-start` skill), keeps
it ticked as work lands, and the next session reads it to pick up exactly where the last one stopped.

Small tasks don't need one; a short plan in the chat is enough.

## Template

```markdown
# <Task> — plan

- **Task:** P<n>.<m> · **Issue:** #N · **Owner:** <name> · **Branch:** <type>/p<n>.<m>-<desc>
- **Status:** planning | in progress | in review (PR #) | done

## Goal
One or two sentences: what's true when this is done.

## Acceptance criteria
- [ ] From the task's "done when" line and the issue, each one testable.

## Inputs read
- Handoffs of the input tasks this plan relies on (docs/handoff/P<n>/P<n>.<m>.md).

## Out of scope
- Contracts this task only uses (must not change), and other tasks' areas.

## Steps
- [ ] 1. … (test: …)
- [ ] 2. … (test: …)

## Decisions and findings
- Date: what was decided or discovered, and why.

## Next step
The single next action.
```

When the task merges, set the status to `done`. Delete plans that are done and no longer useful at the end of the
phase.
