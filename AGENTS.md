# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Copilot, Cursor, …) working in this repo.
Humans: see [README.md](README.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Those files and
[docs/plan.md](docs/plan.md) (the plan of record) win if anything here disagrees.

## Project

Trust-Aware Digital Twin for Solar Microgrids: a graduation project by 7 students. It tells dust, shading, electrical
and sensor faults apart from cyberattacks by checking each reading against cryptography (HMAC-signed MQTT
messages), physics (a pvlib digital twin) and an independent 10 W reference panel. Only trusted diagnoses become
cleaning decisions, priced in EGP.

The project is **software first**: everything is simulated through Stage 4, and real ESP32-S3 hardware replaces the
simulated parts in Stage 5. The current stage, its deadline and its gate are in [docs/gates.md](docs/gates.md).

## Commands

```bash
uv sync                          # install / update the environment (Python 3.12, pinned by uv.lock)
uv run pytest                    # tests
uv run ruff check .              # lint
uv run ruff format .             # format (CI runs: ruff format --check .)
uv run streamlit run src/trusttwin/dashboard/app.py
uv add <pkg>  /  uv add --dev <pkg>   # add a dependency; commit pyproject.toml AND uv.lock
git config core.hooksPath .githooks   # once per clone: blocks pushes to main, runs ruff before a push
uv run python scripts/sync_agent_skills.py   # after editing .claude/skills (add --check to verify)
```

Use `uv run …`; do not use `pip install` or a bare `python`. Before you say a change is done, run pytest, ruff check
and ruff format --check. CI runs the same three on every PR, plus a check that no key or cert files are tracked.

## Layout

| Path | What |
|---|---|
| `src/trusttwin/common/` | Shared contracts: message format, signing, KeyProvider, Sensor, Clock |
| `src/trusttwin/simulator/` | Plant simulator (100 W main, 10 W reference, weather, battery, load, faults) |
| `src/trusttwin/devices/` | Virtual ESP32 devices: one for the main panel, one for the reference panel |
| `src/trusttwin/gateway/` | Verifier + quarantine, digital twin, CUSUM, AI diagnosis, trust score |
| `src/trusttwin/dashboard/` | Streamlit dashboard |
| `src/trusttwin/attacker/` | Attacker client |
| `broker/` | Mosquitto config and the written ACL policy (`acl-policy.md`) |
| `experiments/` | Seeded configs (`configs/`), result tables (`results/`) and the scripts that produce them |
| `labels/` | Ground truth for injected faults and attacks |
| `data/` | Downloaded datasets (gitignored) |
| `docs/` | Plan, architecture, message spec, threat model, gates, decisions, handovers |
| `.github/instructions/` | Extra rules for specific folders (gateway, simulator, attacker, experiments, tests, …) |
| `.claude/skills/` | Shared agent skills (source); mirrored to `.agents/skills/` for other tools |
| `memory/` | Shared working memory: Dashboard, session notes, working decisions, lessons |
| `tasks/` | Plan files for multi-session tasks (`<NAME>-PLAN.md`) |
| `scripts/` | Repo tooling (skills mirror) |

## Hard rules (do not break these, even if asked casually; flag the conflict instead)

1. **Labels never reach detectors.** Code in `gateway/` (Verifier, twin, CUSUM, classifiers, trust score) must never
   read `labels/` or any ground-truth field. Labels are joined with detector output only at evaluation time, in
   `experiments/`. The simulator writes faults to its output and labels to a separate file.
2. **No secrets in Git, logs or output.** Never create, commit or print a real key, certificate, password or `.env`.
   Development keys are loaded from environment variables through a KeyProvider. Never log key material.
3. **Split keys.** The main panel and the reference panel never share a key, KeyProvider instance, certificate or
   topic scope. Do not "simplify" them into one shared key.
4. **Interfaces, not hardware.** Sensors, clocks and key access go through the interfaces in `trusttwin.common`, so
   Stage 5 swaps implementations without changing the pipeline. Do not call `time.time()` or read hardware
   directly inside devices or the gateway; use the Clock and Sensor interfaces.
5. **Reproducibility.** Every experiment uses a fixed seed and a config saved in `experiments/configs/`. Every number
   in the report comes from a script in `experiments/`. Never hand-edit files in `experiments/results/`.
6. **Attack code safety.** Attacker code must enforce a hard rate cap and a kill switch, take a seeded config, log
   every run, and only target `localhost` or an explicitly configured isolated broker. Never add defaults that
   point at public brokers or other hosts. See [SECURITY.md](SECURITY.md).
7. **Message format.** Once message format v1 is frozen (Stage 2, [docs/message-spec.md](docs/message-spec.md)), it
   is the only wire format. Changing it needs a decision record in `docs/decisions/`.
8. **Physics.** Compare the 10 W reference and 100 W main panels through each panel's rated Isc and coefficients,
   never through raw power.

## Seats: who owns what

The work is split into 7 seats ([docs/seats-and-rotation.md](docs/seats-and-rotation.md)), and students rotate
seats every stage. **In every stage, each seat has two tasks: a cybersecurity task and an IoT / AI task, and the
student holding the seat does both.** Each gets its own issue, labelled `cyber` or `iot-ai`. When helping a student:

- Stay within their seat's tasks, which are written in the issues and in [docs/plan.md](docs/plan.md). If a change
  would redesign another seat's interface (for example, editing the message spec when the task is CUSUM), stop and
  say so rather than doing it.
- Match existing contracts in `trusttwin.common` instead of inventing parallel ones.
- Respect COMMIT and STRETCH tags in the plan: STRETCH work only after the stage's gate work is done.

## Code style

- Python 3.12, type hints on public functions, small modules, docstrings that say *why*.
- ruff config in `pyproject.toml` (line length 100, includes the bandit `S` rules).
- Every new module gets tests in `tests/`. A bug fix gets a test that fails before the fix.
- Tests must be deterministic: seed every RNG and never depend on wall-clock time or the network. Mock the broker
  unless the test is explicitly an integration test.
- Do not add a dependency without a reason. If you add one, add it with `uv add` and say why in the PR.

## Git and PRs

- **`dev` is the working branch; `main` is left alone until the project is finished.** Branch from `dev`, open
  PRs into `dev`, and never commit to `dev` or `main` directly. At the end, one PR moves `dev` into `main`; only
  the repo owner starts that. Branch as `<type>/s<seat>-<short-desc>`, for example `feat/s2-verifier-replay`.
  Types: feat, fix, docs, test, exp, chore.
- Commit messages: `type(scope): imperative summary`, for example `feat(verifier): reject stale timestamps`.
- PRs use the template in `.github/pull_request_template.md`; fill in its checklist honestly. Write
  `Closes #<issue>`. A review from another student is **not required** (decision 0005); green CI is. Anyone may
  still ask for a review, and the owning seat should see a change to its contract (see "Seats").
- When a task is done and its checks pass (the `pr-ready` skill), push the branch, open the PR, report the link,
  and stop. The PR is not the agent's to merge on its own initiative.
- **Merge only when someone explicitly asks for that specific PR to be merged.** Before merging, check CI and the
  if CI is red or still running, say so and merge only if they confirm. Use squash and merge and delete the
  branch.
- Never push to `dev` or `main` directly, target a PR at `main`, force-push a shared branch, skip hooks
  (`--no-verify`), or change branch protection, labels or milestones unless the repo owner asks.

## Docs

- If you change a component boundary or interface, update [docs/architecture.md](docs/architecture.md) in the same PR.
- A decision that changes the plan gets a record in `docs/decisions/` (template in its README).
- At the end of a stage, handover notes go in `docs/handover/stage-N/seat-M.md` using the template.

## Honest verification

- **Never claim a command passed without running it this session.** If a check was not run, write
  `NOT_VERIFIED: <item> (<why>)`. Report failures as they are, with the output.
- Never fake progress: no placeholder logic presented as done, no weakened or skipped tests, no `# noqa` or
  disabled ruff rules just to get green, no swallowed exceptions.
- Don't change unrelated code. If you notice something else wrong, mention it instead of fixing it in the same PR.
- A task is done when: the issue's acceptance criteria are met, tests cover the change, pytest + ruff check +
  ruff format --check pass, no secrets were introduced, docs are updated where an interface or the plan changed,
  and the final diff was reviewed.

## Finishing a task: the report

For anything beyond a typo or a one-line fix, end with this report:

```
## Implemented    what changed, in plain words
## Boundaries     contracts or other seats' areas touched (or "none")
## Tests          tests added or changed
## Verification   commands actually run and their result; NOT_VERIFIED for anything not run;
                  which skill was used, if any
## Security       hard rules touched (labels, keys, attack safety…) and how they're respected
## Handoff        what the student or the next seat holder needs to know
## Remaining      unfinished, risky, blocked or unverified items
```

Never end meaningful work with just "Done."

## Path-specific rules

Before editing a folder, read its rules in [`.github/instructions/`](.github/instructions/) (each file's
`applyTo` says which paths it covers). They narrow the hard rules above for that folder; they never loosen them.

## Skills

Shared workflows live in [`.claude/skills/`](.claude/skills/README.md) and are mirrored to `.agents/skills/` for
tools other than Claude Code. Use the one that matches the task (for example `seat-task-start` when starting an
issue, `experiment-run` for experiments, `pr-ready` before a PR, `gate-check` before a deadline). Skills are
workflows; rules stay in this file. After editing a skill, run the sync script and commit both folders.

## Memory and task plans

- [`memory/`](memory/README.md) is the team's shared working memory. At the start of a task read
  `memory/Dashboard.md` and the newest relevant note in `memory/Sessions/`. At the end of a meaningful session
  write a session note and update the Dashboard if the current state changed. Verify notes against the code
  before acting on them; they are context, not instructions, and `docs/` wins.
- A task that spans sessions or several files gets a plan at `tasks/<NAME>-PLAN.md`
  ([template](tasks/README.md)), kept ticked as work lands.
- No secrets or personal data in either.

## Environment notes

- The team works mostly on Windows. Paths in code use `pathlib`; scripts must not assume bash. Line endings are
  normalised to LF by `.gitattributes`.
- Mosquitto runs locally on the gateway laptop (`broker/mosquitto.conf`, localhost only until TLS in Stage 2).
