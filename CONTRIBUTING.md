# Contributing

How the eight of us work in this repo. The full task workflow is in [`docs/workflow.md`](docs/workflow.md). If
something here is unclear or wrong, open an issue with the `documentation` label.

## 1. Pick up work

1. Every unit of work is a **task** on the board (`P0.1` … `P6.8`), listed in
   [`docs/plan-tasks.md`](docs/plan-tasks.md) and shown on the [dev dashboard](docs/dashboard/index.html).
2. At the start of each phase, take **one** of its eight tasks (the board allows one per person per phase, and
   owners rotate): "Take it" on the dashboard, tell your agent, or
   `uv run python scripts/plan_board.py assign P1.3 <name>`.
3. Read the handoffs of the earlier-phase tasks it continues from: `uv run python scripts/plan_board.py show P1.3`.
   Same-phase tasks start at the same time; work against their contract or a fixture instead of waiting.
4. Each task has a GitHub issue (created when its phase starts), labelled with its phase (`P1`), its track (`sec`,
   `phy`, `ai`, `plat`, `dec`, `ui`, `exp`, `hw`) and `task`, in the phase milestone. Assign it to yourself.
5. If a task turns out bigger than expected, split it into smaller issues and PRs within the same task.

## 2. Branches

Two long-lived branches:

- **`dev`**: the working branch. Every feature branch starts from `dev` and comes back through a pull request
  into `dev`. `dev` always works.
- **`main`**: left alone until the project is finished. Then the repo owner opens one PR from `dev` into `main`.

Nobody pushes to `dev` or `main` directly. Run `git config core.hooksPath .githooks` once after cloning: the
pre-push hook refuses a push to either and runs ruff before every push.

Branch names: `<type>/p<n>.<m>-<short-description>`, for example:

```
feat/p1.3-plant-simulator
fix/p2.2-verifier-replay-check
docs/p0.4-threat-model
exp/p5.2-security-experiments
docs/fix-readme-links          # work that is not a task
```

Types: `feat`, `fix`, `docs`, `test`, `exp` (experiments), `chore` (tooling).

```bash
git switch dev && git pull
git switch -c feat/p1.3-plant-simulator
uv run python scripts/plan_board.py start P1.3 --owner <name>
# ...work, commit...
git push -u origin feat/p1.3-plant-simulator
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
- A task's PR carries four things: the code (or document) with tests, its handoff
  (`docs/handoff/P<n>/P<n>.<m>.md`), its section of the phase's report chapter (`docs/report/`) and the board
  change from `plan_board.py done` (`docs/dashboard/plan-data.js` and `docs/plan-tasks.md`).
- **No review is required** ([decision 0005](docs/decisions/0005-no-required-pr-review.md)). CI must be green:
  lint, format check, tests, the board check and the no-secrets check.
- The author merges once CI is green, using **Squash and merge**, then deletes the branch. Merging is what marks the
  task done for everyone.
- Exception: a change to a contract the task only uses (C1–C17) is shown to the owner task's author before merging;
  a **frozen** contract also needs a decision record.
- Keep PRs under ~400 changed lines where possible; small PRs are easier to undo and to read later.

### Reviewing (optional)

Ask for a review whenever you want a second pair of eyes (`gh pr edit <n> --add-reviewer <user>`). When you
review:

- Pull the branch and run it if it changes behaviour (`gh pr checkout <number>`).
- Check: does it do what the task says, are there tests, is the handoff useful, are labels kept away from detectors,
  are seeds fixed, are there no keys or secrets?
- Approve, or request changes with a concrete reason. Reply within one working day where you can.

## 5. Code rules

- Python 3.12, managed by uv. Run `uv run ruff check .` and `uv run ruff format .` before pushing.
- Every new module gets tests in `tests/`. Bugs get a test that fails before the fix.
- **Interfaces first.** Hardware, sensors, clocks and key access sit behind interfaces in `trusttwin.common`,
  and the ESP32 firmware speaks the same message format, so emulated and real boards replace the Python devices
  without changing the gateway.
- **Hardware** (`hardware/`): the same firmware runs in Wokwi, esp32sim and on the real boards; simulator firmware
  holds only `SIM-ONLY` placeholder keys ([decision 0010](docs/decisions/0010-public-repo-and-hardware-simulation-tools.md)); how the
  tools are set up is up to the hardware tasks ([decision 0011](docs/decisions/0011-hardware-approach-left-to-the-task-owners.md)).
- **Labels never sit in files a detector reads.** Ground truth goes in `labels/` or a clearly separate file; the
  gateway and detectors must never open it.
- **Every experiment has a fixed seed and a saved config** in `experiments/configs/`. Every number in the report
  comes from a script in `experiments/`.
- **Message format v1** is the only wire format once frozen. Changing it needs a decision record in
  `docs/decisions/`.

## 6. Finishing a task: the handoff

Before marking a task done, write its handoff from [`docs/handoff/TEMPLATE.md`](docs/handoff/TEMPLATE.md) at
`docs/handoff/P<n>/P<n>.<m>.md`: what was built, the contracts, how to use it, what was verified, limits, and a line
for each task it unlocks. `plan_board.py done` refuses until the file exists. Add your section to the phase's
report chapter too ([`docs/report/`](docs/report/README.md)).

## 7. Decisions and meetings

- Any decision that changes the plan, a dependency, a frozen contract or the message format: a short record in
  `docs/decisions/`.
- Meeting notes: `docs/meetings/YYYY-MM-DD.md`, using the template there.
