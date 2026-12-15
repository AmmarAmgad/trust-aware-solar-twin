# 0013 — Task owners review their own finished tasks; Ammar reviewed P0

- **Date:** 2026-12-16
- **Status:** Accepted
- **Deciders:** Ammar (repo owner)

## Context
Gate P0's first item asks that "each P0 document [is] reviewed by the owner of a task that uses it". In practice the
gate P0 review (15–16 Dec 2026) was done by Ammar for all eight P0 tasks: each document was checked against the code
built on it, the findings were decided with him and fixed in PRs #55–#66. That is not what the item's wording says,
and the repo did not say who reviews a finished task in later phases. Decision 0005 (PRs merge on green CI) is about
pull-request reviews and is unchanged.

## Decision
- **Phase 0:** Ammar reviewed all eight P0 tasks. This closes gate P0's design-review item; `docs/gates/P0.md` lists
  the PR per document.
- **From Phase 1 on, the default:** **the owner of a task reviews it after it is done**: checks that it fits the
  other tasks of the phase once they are joined (contracts, handoffs, the "For the next tasks" lines that name it)
  and that it delivers its output and its "done when". The owner records the review in the phase's gate record.
- Ammar may choose to review a whole phase himself; the gate record then says so. Anyone may still ask anyone for a
  review (decision 0005).

## Consequences
Every phase gate has a named reviewer per task without waiting for other people. A self-review misses what a second
reader would see, so the gate check still reruns the tests, the "done when" and the joins, and a design question
found there goes to the phase's owners as usual. The P0 gate item's wording on the board stays as written; this
record is how it was met.
