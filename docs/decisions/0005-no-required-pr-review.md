# 0005 — PRs merge on green CI; reviews are optional

- **Date:** 2026-11-30
- **Status:** Accepted
- **Deciders:** Ammar (repo owner)

## Context
The plan and CONTRIBUTING.md required one review from another student, ideally from the other field, before any
PR merged. The team decided this is more process than it needs.

## Decision
A review is no longer required. A PR into `dev` merges once CI is green (lint, format check, tests, no-secrets
check); the author squash-merges it. Anyone can still ask for a review. A change to another seat's contract
(message spec, KeyProvider, Sensor/Clock) is still shown to that seat's holder before it merges, and a message
format change still needs a decision record and seat 1's review (`docs/message-spec.md`).

## Consequences
Faster merges. CI, the pre-push hook, the PR checklist and the hard rules in AGENTS.md carry more of the weight,
so fill in the checklist honestly. Mistakes are caught later, so keep PRs small and easy to revert.
