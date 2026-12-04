---
name: pr-review
description: Read-only first-pass review of another student's branch or PR against dev. Reviews are optional in this repo; use when someone asks for a review of a teammate's work or wants an unmerged branch checked without changing it.
---

# PR Review

A read-only first pass that produces a recommendation. Reviews are optional here (decision 0005), so this runs
only when someone asks for one; the author still decides what to change. Do not rewrite the author's
implementation.

## Setup: inspect without changing either branch

```bash
gh pr view <n>                      # description, linked issue, task id
gh pr checks <n>                    # CI state; base should be dev
git fetch origin pull/<n>/head
git switch --detach FETCH_HEAD
git diff origin/dev...FETCH_HEAD    # exactly what the PR changes
uv sync && uv run pytest            # run it if behaviour changed
```

Return when done: `git switch -`.

Work from the diff, not the description. The description is a claim; the diff is the evidence.

## What to check

1. **Task.** Does the diff meet the task's "done when" (`plan_board.py show <id>`) and the linked issue? Anything
   claimed but missing (a test, a config, a doc update, the handoff, the board change)?
2. **Correctness.** Trace the logic against a concrete input, including the unhappy path: a rejected message, a
   missing reading, a clock jump, an empty day.
3. **Hard rules** (`AGENTS.md`):
   - Labels never reach detectors — nothing in `gateway/` reads `labels/` or a ground-truth field.
   - No secrets in code, tests, logs or output.
   - Main and reference panels never share a key, KeyProvider, certificate or topic scope.
   - Devices and gateway use the `Clock`/`Sensor` interfaces.
   - Experiments have a fixed seed and a saved config; nothing in `experiments/results/` was hand-edited.
   - Attacker code keeps its rate cap, kill switch and localhost-only target.
   - The wire format matches `docs/message-spec.md`; a change to it has a decision record.
   - Panels are compared through rated Isc and coefficients, never raw power.
   - Decisions act only on trusted data; the assistant stays read-only and never sees keys.
4. **Task boundaries.** Does the PR change a contract the task only uses? If so, was the owner task's author told,
   and is there a decision record if the contract is frozen?
5. **Tests.** Deterministic (seeded, no wall clock, no network unless marked integration)? A bug fix has a test that
   would have failed before the fix? A trust boundary has a negative test (forged, replayed, stale input rejected)?
6. **Docs.** Interface change → `docs/architecture.md`. Plan change → `docs/decisions/`. Task PR → a handoff that
   the next tasks can actually use.
7. **Unintended changes.** Unrelated formatting, a committed `.env` or key, a debug `print`, a data file.

## Output

```
## Summary
[what the PR actually does, in your own words]

## Findings
[most important first: file:line, what's wrong, a concrete failure scenario]

## Verdict
APPROVE | REQUEST_CHANGES | BLOCKED_NEEDS_DECISION
```

- **APPROVE**: no blocking findings; optional suggestions marked non-blocking.
- **REQUEST_CHANGES**: a concrete, fixable problem, named precisely.
- **BLOCKED_NEEDS_DECISION**: depends on a decision the reviewer can't make alone (an interface owned by another
  task, a plan change). Say what decision and who makes it.

Never downgrade a finding to let a PR through. If unsure whether something blocks, say so.
