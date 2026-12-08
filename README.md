# Trust-Aware Digital Twin for Solar Microgrids

**Live dev dashboard (view only):** <https://ammaramgad.github.io/trust-aware-solar-twin/>

> A low-cost, trust-aware digital twin for small solar systems that tells dust, shading, electrical and sensor
> faults apart from cyberattacks. It checks each reading against cryptography, physics and an independent
> reference panel, and turns only trusted diagnoses into cleaning and energy decisions priced in EGP.

Graduation project · 8 students · software first: the whole system runs in simulation, then real hardware
(two ESP32-S3 boards, a 100 W main panel and a 10 W reference panel) replaces the simulated parts in phase P6.
Before anything is bought, our real firmware runs on emulated boards (Wokwi and esp32sim), so the parts are tested
in simulation first.

- **Plan of record:** [`docs/plan.md`](docs/plan.md) (approved by the supervisor)
- **Tasks, dependencies, gates, contracts:** [`docs/plan-tasks.md`](docs/plan-tasks.md)
- **Dev dashboard:** [online, view only](https://ammaramgad.github.io/trust-aware-solar-twin/) · to edit, tell
  your agent "open the dashboard" ([`docs/dashboard/index.html`](docs/dashboard/index.html), see below)
- **How we work:** [`docs/workflow.md`](docs/workflow.md)

## Phases

Seven phases, eight tasks each (one per person, owners rotate), no dates. Task 8 of P0–P5 is the
virtual-hardware task. A phase ends when its gate demo passes, every task has a handoff and the phase's report
chapter is complete. Live progress is on the dashboard.

| Phase | Name | Goal |
|---|---|---|
| P0 | Foundations | Requirements, architecture, message format, threat model, data, physics spec, interfaces; the hardware-simulation baseline |
| P1 | Walking skeleton | One clean simulated day flows end to end through signed messages, from Python devices and emulated ESP32s |
| P2 | Security & detection | Reject bad messages, harden the broker, simulate faults, detect drift; secure the emulated boards |
| P3 | AI & trust | Cause, uncertainty, explanations, trust score, autonomous response, soiling forecast; hardware-in-the-loop test set |
| P4 | Decisions, federated & dashboard | Cleaning and energy decisions, federated learning, full dashboard, assistant, live hardware view |
| P5 | Experiments & software complete | Reproducible results for every layer; the software is complete; the parts list is approved for purchase |
| P6 | Real hardware & final delivery | Two ESP32-S3 boards with separate keys on real panels, sim vs real, final report and demo |

The supervisor's seven required features (predictive fault detection, explainable AI, uncertainty-aware diagnosis,
federated learning, autonomous cyber response, intelligent cleaning optimization, smart energy management) are
mapped to tasks in [`docs/plan.md`](docs/plan.md#22-the-supervisors-seven-features-mandatory).

## Architecture at a glance

```
 plant simulator ──► virtual devices ──► MQTT broker ──► gateway ──────────────────► API ──► web dashboard
 (3 sites, 100 W +    (main + reference,   (Mosquitto,    (Verifier + quarantine,      (FastAPI,  (React; XAI,
  10 W, PVGIS          own keys, signed     mutual TLS,    twin + CUSUM, reference      auth)      sites, cleaning,
  weather, faults;     messages v1)         per-topic      witness, diagnosis +                    energy, approvals,
  labels kept apart)                        ACLs)          uncertainty + SHAP, trust,              Gemini assistant)
                                              ▲            response, decisions)
                     attacker client ─────────┘   federated learning (3 sites) · experiment runner (systems A–E)
```

Details: [`docs/architecture.md`](docs/architecture.md).

## Quickstart

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv installs the right Python
version on its own.

```bash
git clone https://github.com/AmmarAmgad/trust-aware-solar-twin.git
cd trust-aware-solar-twin
uv sync                               # creates .venv with every dependency, pinned by uv.lock
git config core.hooksPath .githooks   # once: blocks direct pushes to dev/main, runs ruff before push
uv run pytest                         # run the tests
uv run ruff check .                   # lint
```

Adding a dependency: `uv add <package>` (or `uv add --dev <package>` for tools), then commit both
`pyproject.toml` and `uv.lock`.

## Dev dashboard

The team's single view of the plan: phases, the flow of each phase with arrows, every task's output and "done
when", the dependency table, contracts, gates, who owns what, and a ready-made Claude Code prompt for every task.

Easiest: tell your AI agent **"open the dashboard"** (the `dashboard` skill). It updates from `dev`, opens the
editable board in your browser, and on **"share my board changes"** turns your edits into a small PR. By hand:

```bash
uv run python scripts/plan_board.py serve --open   # http://localhost:8765, with owner/status dropdowns
```

Opening `docs/dashboard/index.html` directly gives a read-only view, and so does the online copy on GitHub Pages
(published from `dev` by `.github/workflows/pages.yml` after every merge that changes the board:
<https://ammaramgad.github.io/trust-aware-solar-twin/>). It is public to anyone with the link. The same data is
changed from the terminal or by an AI agent:

```bash
uv run python scripts/plan_board.py ready              # tasks you can start now
uv run python scripts/plan_board.py show P1.3          # inputs, handoffs to read, contracts
uv run python scripts/plan_board.py assign P1.3 Ammar  # take a task
uv run python scripts/plan_board.py done P1.3          # after writing docs/handoff/P1/P1.3.md
```

Board changes go into the same PR as the work; everyone sees them once the PR merges into `dev`.

## Repository layout

```
src/trusttwin/
  common/       shared contracts: message format, signing, KeyProvider, Sensor and Clock interfaces
  simulator/    plant simulator: panels, weather, battery, load, injected faults
  devices/      virtual ESP32 devices (main panel + reference panel)
  gateway/      Verifier, quarantine, twin, CUSUM, diagnosis, trust score, response, decisions
  attacker/     attacker client (local broker only, see SECURITY.md)
  (api/, federated/ are created by the tasks that build them)
web/            React + Vite + TypeScript dashboard (from task P1.7)
hardware/       ESP32 firmware, Wokwi project, esp32sim setup, simulator bridge, parts lists (from task P0.8)
broker/         Mosquitto config and the written ACL policy
experiments/    seeded configs and the scripts that produce every reported number
data/           datasets (downloaded, never committed)
labels/         ground-truth labels: never read by detectors
tests/          pytest suite, run by CI on every pull request
scripts/        plan_board.py (team board) and repo tooling
docs/           plan, task list, dashboard, workflow, architecture, specs, handoffs, gates, report, decisions
```

## How we work

- At the start of a phase everyone takes one of its eight tasks. Read the handoffs of the tasks yours continues
  from, branch from `dev` as `feat/p1.3-<short-desc>`, build with tests, write the handoff and your section of the
  phase's report chapter, open a PR into `dev`. Merged = done. See [`docs/workflow.md`](docs/workflow.md) and
  [`CONTRIBUTING.md`](CONTRIBUTING.md).
- Labels never sit in files a detector reads. Every experiment has a fixed seed and a saved config.
- Attacks run only against the local broker with a rate cap and a kill switch. See [`SECURITY.md`](SECURITY.md).
- No real key, certificate, API key or `.env` file is ever committed. Simulator firmware uses only `SIM-ONLY`
  placeholder keys.

## Team

Ammar ([@AmmarAmgad](https://github.com/AmmarAmgad), repo and documentation), Megz, Bondok, Omar, Asseel, Tuqa,
Tasbih and Mohamed. GitHub handles: [`docs/workflow.md`](docs/workflow.md#team).

## License

[MIT](LICENSE) ([decision 0010](docs/decisions/0010-public-repo-and-hardware-simulation-tools.md)).
