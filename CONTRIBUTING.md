# Contributing

How the seven of us work in this repo. If something here is unclear or wrong, open an issue with the `docs` label.

## 1. Pick up work

1. Every task is a GitHub issue, labelled with its seat (`seat-1` … `seat-7`), its field (`cyber` or `iot-ai`)
   and its stage, and attached to the stage's gate milestone.
2. Assign the issue to yourself when you start it. One seat has exactly one holder per stage.
3. If a task turns out bigger than expected, split it into smaller issues rather than one giant PR.

## 2. Branches

Two long-lived branches:

- **`dev`**: the working branch. Every feature branch starts from `dev` and comes back through a pull request
  into `dev`. `dev` always works.
- **`main`**: left alone until the project is finished. Then the repo owner opens one PR from `dev` into `main`.

Nobody pushes to `dev` or `main` directly. Run `git config core.hooksPath .githooks` once after cloning: the
pre-push hook refuses a push to either and runs ruff before every push.

Branch names: `<type>/<seat>-<short-description>`, for example:

```
feat/s1-message-spec
feat/s4-plant-simulator-clean-day
fix/s2-verifier-replay-check
docs/s6-threat-model
exp/s4-attack-configs-5-10
```

Types: `feat`, `fix`, `docs`, `test`, `exp` (experiments), `chore` (tooling).

```bash
git switch dev && git pull
git switch -c feat/s1-message-spec
# ...work, commit...
git push -u origin feat/s1-message-spec
gh pr create --base dev --fill      # or on github.com; base branch: dev
```

## 3. Commits

Small commits with a clear message in the imperative mood:

```
feat(verifier): reject messages with a stale timestamp
test(cusum): add clean-day no-alarm case
docs(threat-model): list MQTT broker attackers
```

Write `Closes #12` in the PR description (not the commit) so the issue closes when the PR merges.

## 4. Pull requests

- Fill in the PR template checklist. It is short, and every item matters.
- **No review is required** ([decision 0005](docs/decisions/0005-no-required-pr-review.md)). CI must be green:
  lint, format check, tests, and the no-secrets check.
- The author merges once CI is green, using **Squash and merge**, then deletes the branch.
- Exception: a change to another seat's contract (message spec, KeyProvider, Sensor/Clock) is shown to that seat's
  holder before merging.
- Keep PRs under ~400 changed lines where possible; small PRs are easier to undo and to read later.

### Reviewing (optional)

Ask for a review whenever you want a second pair of eyes (`gh pr edit <n> --add-reviewer <user>`). When you
review:

- Pull the branch and run it if it changes behaviour (`gh pr checkout <number>`).
- Check: does it do what the issue says, are there tests, are labels kept away from detectors, are seeds fixed,
  are there no keys or secrets?
- Approve, or request changes with a concrete reason. Reply within one working day where you can.

## 5. Code rules

- Python 3.12, managed by uv. Run `uv run ruff check .` and `uv run ruff format .` before pushing.
- Every new module gets tests in `tests/`. Bugs get a test that fails before the fix.
- **Interfaces first.** Hardware, sensors, clocks and key access sit behind interfaces in `trusttwin.common`,
  so real parts replace simulated ones in Stage 5 without changing the pipeline.
- **Labels never sit in files a detector reads.** Ground truth goes in `labels/` or a clearly separate file; the
  gateway and detectors must never open it.
- **Every experiment has a fixed seed and a saved config** in `experiments/configs/`. Every number in the report
  comes from a script in `experiments/`.
- **Message format v1** (frozen in Stage 2) is the only wire format. Changing it needs a decision record in
  `docs/decisions/` and the Seat 1 holder's review.

## 6. End of a stage: handover

Before the gate, each seat holder writes a handover note for the next holder of that seat, using
[`docs/handover/TEMPLATE.md`](docs/handover/TEMPLATE.md), saved as `docs/handover/stage-N/seat-M.md`.
It covers: what works, how to run its tests, what is unfinished, and known problems.

## 7. Decisions and meetings

- Any decision that changes the plan, an interface or the message format: a short record in `docs/decisions/`.
- Meeting notes: `docs/meetings/YYYY-MM-DD.md`, using the template there.
