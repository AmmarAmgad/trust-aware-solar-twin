---
name: pr-ready
description: Final readiness check before opening or updating a pull request — runs the repo's checks and reports what actually passed. Use right before pushing a branch for the first time, or before asking for review again after addressing feedback.
---

# PR Ready

The gate between "I think this is done" and "I opened the PR". Every line of the report says what was actually
run. `NOT_VERIFIED` is the honest answer for a check that was not run this session — never silence, never an
assumed pass (`AGENTS.md`, "Honest verification").

## Procedure

0. **Catch up with work merged since this branch started** (task PRs). Other tasks may have finished while
   this one was in progress, and their handoffs may change what this task must do.

   ```bash
   git fetch origin
   git diff --name-only HEAD...origin/dev -- docs/handoff/   # handoffs merged into dev since the branch started
   git merge origin/dev                                      # never rebase a pushed branch; never force-push
   uv run python scripts/plan_board.py affected P1.3         # done tasks that affect this one, and why
   ```

   Read every handoff that is in **both** lists: new since the branch started, and affecting this task. Check the
   work against it (a renamed field, a changed contract, a note addressed to this task) and fix what it changes
   before going on. Say in the PR which handoffs you read this way, or "none new". If the merge conflicts on
   `docs/dashboard/plan-data.js` or `docs/plan-tasks.md`, keep both sides' board changes and run
   `plan_board.py export` and `check`.

1. `git status` and `git diff origin/dev...HEAD`: the diff is exactly the intended change. Remove anything unrelated
   before continuing; don't explain it away in the PR description.
2. Check the branch name: `<type>/p<n>.<m>-<short-desc>` (for example `feat/p2.2-verifier-replay`); non-task
   work drops the id.
3. For a task PR, check it carries the handoff (`docs/handoff/P<n>/P<n>.<m>.md`), its section of the phase's
   report chapter (`docs/report/`) and the board change (`docs/dashboard/plan-data.js` + `docs/plan-tasks.md` from
   `plan_board.py done`).
4. Run the checks below. They are cheap here, so run all three for any code change.
5. Walk the PR template checklist (`.github/pull_request_template.md`) against the diff, item by item.
6. Fill in the report exactly as it ran.

## Checks

| Check | Command | When |
|---|---|---|
| Tests | `uv run pytest` | Any change under `src/`, `tests/`, `experiments/` |
| Lint | `uv run ruff check .` | Any `.py` change |
| Format | `uv run ruff format --check .` | Any `.py` change |
| Lockfile | `uv lock --check` | `pyproject.toml` changed |
| Board | `uv run python scripts/plan_board.py check` | `docs/dashboard/plan-data.js` changed |
| No secrets | `git diff origin/dev...HEAD --name-only` shows no `.pem/.key/.crt/.p12/.pfx/.der/.csr/.env` | Always |
| Experiment reproduces | run the experiment script from its saved config and diff `experiments/results/` | Any change under `experiments/` that touches results |

CI (`.github/workflows/ci.yml`) runs tests, lint, format, the board check and the secrets check on every PR. Local runs are the
fast feedback; CI is the authority.

## Repo-specific things to look for in the diff

- **Labels:** nothing under `src/trusttwin/gateway/` opens `labels/` or reads a ground-truth field.
- **Keys:** no key material in code, tests, logs or fixtures; main and reference panels still use separate
  KeyProvider instances; firmware under `hardware/` holds only `SIM-ONLY-NOT-A-REAL-KEY` placeholders.
- **Interfaces:** devices and gateway use the `Clock` and `Sensor` interfaces, not `time.time()` or hardware.
- **Task scope:** the change stays inside the task. A change to a contract the task only uses (C1–C17) is
  flagged in the PR, not slipped in; a frozen contract also needs a decision record.
- **Docs:** an interface change updates `docs/architecture.md`; a plan change has a record in `docs/decisions/`.

## Report

```
## PR readiness — <branch>
Caught up: merged origin/dev at <sha> — affecting handoffs read: <ids> | none new
Diff: <files changed, lines> — unrelated changes: none | <removed>
Tests:   PASSED (N passed) | FAILED (<summary>) | NOT_VERIFIED: <why>
Lint:    PASSED | FAILED | NOT_VERIFIED: <why>
Format:  PASSED | FAILED | NOT_VERIFIED: <why>
Secrets: none in diff | FOUND: <file>
Handoff + report section + board: present | missing (<what>) | n/a (not a task PR)
Template checklist: <items ticked honestly; items that don't apply say so>
Ready: YES | NO — <what blocks>
```

Then open the PR **into `dev`** (`gh pr create --base dev`) with the template filled in and `Closes #<issue>`, report the link, and stop. Do not merge it
unless someone explicitly asks for that PR to be merged (`AGENTS.md`, "Git and PRs").
