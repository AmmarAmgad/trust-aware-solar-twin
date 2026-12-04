# Plan of record: Trust-Aware Digital Twin for Solar Microgrids

Agreed 4 Dec 2026 and approved by the supervisor (summary:
[`references/supervisor-approved-summary-2026-12-04.pdf`](references/supervisor-approved-summary-2026-12-04.pdf)).
It replaces the earlier stage-based plan ([decision 0006](decisions/0006-phase-plan-and-supervisor-features.md)).

- **This file** says what we build and why, and how we work.
- **[`plan-tasks.md`](plan-tasks.md)** lists every task, its dependencies, gates and contracts. It is generated
  from the team board, so it always matches the [dev dashboard](dashboard/index.html).
- Changes to scope, phases or dependencies go through a pull request and a record in [`decisions/`](decisions/).

---

## 1. The idea

**Problem.** A small solar system loses output for many reasons: dust, shading, a wiring fault, a broken sensor, or
an attacker sending false readings. A drop in power looks the same in all of these cases. Existing tools either
diagnose faults and trust the data, or detect attacks and treat dust as noise. A wrong answer costs money: cleaning
a panel that is not dirty, or missing an attack because it looked like dust.

**Solution.** Check every reading three independent ways before believing it:

1. **Cryptography.** Each device signs its readings (HMAC-SHA256, sequence number, timestamp), over mutual TLS with
   per-topic ACLs. The main and reference panels never share a key.
2. **Physics.** A pvlib digital twin predicts what the panel should produce from the weather. A large gap
   (residual), tracked by CUSUM, means something is wrong.
3. **A second physical witness.** A small 10 W reference panel, kept clean, sees the same sun. A forged reading
   that disagrees with real sunlight is caught even when the signature is valid.

Only when a reading is trusted does the AI name the cause, and only a trusted diagnosis becomes a decision
(cleaning, energy use), priced in EGP and litres of water.

**One-line claim.** A low-cost, trust-aware digital twin for small solar systems that tells dust, shading,
electrical and sensor faults apart from cyberattacks, and turns only trusted diagnoses into decisions.

## 2. What we build

Everything in this section is committed work. Nothing is STRETCH.

### 2.1 Core trust system

| Part | What it does | Main tasks |
|---|---|---|
| Plant simulator | 100 W main and 10 W reference panels on real PVGIS hourly weather for Cairo, Aswan and Alexandria; battery and load; injected faults; labels written to a separate file. The simulator uses a more detailed model than the twin, so the twin is not checked against itself. | P1.3, P2.4 |
| Virtual devices | One device per panel, each with its own identity, key, certificate and topic scope; sign and publish over MQTT. | P1.4 |
| Broker | Mosquitto with a self-signed CA, mutual TLS, per-topic ACLs and an ACL audit script. | P2.1 |
| Verifier + quarantine | Rejects bad signature, replay, stale timestamp, sequence gap and duplicate; logs each with its cause. Optional: hash-chained log. | P1.5, P2.2 |
| Digital twin + CUSUM | pvlib twin of the main panel, residual, CUSUM drift detection. | P1.6, P2.6 |
| Reference witness | Reference panel compared through each panel's rated Isc (never raw power); V/I/P consistency check. | P2.5 |
| AI diagnosis | Random Forest / XGBoost with an UNKNOWN class; Isolation Forest baseline. Optional: GRU/LSTM comparison. | P3.1, P3.2 |
| Trust score | One score per node from cryptography, residual and reference; normal / suspect / isolated; the gate every decision passes. | P3.4 |
| Attacker client | Rate cap, kill switch, seeded and logged runs, localhost only. Base, broker, clock-shift, forgery, drift, DoS and command-injection attacks. | P2.3, P3.6 |
| API + dashboard | FastAPI (`src/trusttwin/api/`) with login and roles; React + Vite + TypeScript (`web/`). Replaces Streamlit ([decision 0007](decisions/0007-react-fastapi-dashboard.md)). SQLite storage. | P1.7, P2.7, P4.5 |

### 2.2 The supervisor's seven features (mandatory)

| Feature | How we do it | Tasks |
|---|---|---|
| **Predictive fault detection** | Soiling-rate estimate from the twin residual and CUSUM; forecast of the days until cleaning pays off. | P3.7, P4.1 |
| **Explainable AI** | SHAP values for every diagnosis, shown as an evidence card (what the twin, reference and signatures said). | P3.3, P4.5 |
| **Uncertainty-aware diagnosis** | Conformal prediction (MAPIE) gives a set of possible causes at 90 % coverage; a wide set means UNKNOWN. | P3.3, P5.1 |
| **Federated learning** | Three simulated sites (one per city, `site_id` in every message) train a small MLP with Flower FedAvg without sharing raw data; a poisoned site is limited by median and trust-weighted aggregation. | P4.3, P4.4, P5.5 |
| **Autonomous cyber response** | Graded response from the trust score: down-weight, isolate (block the topic), continue on twin estimates, recover automatically. Key rotation waits for human approval. | P3.4, P3.5, P5.3 |
| **Intelligent cleaning optimization** | Picks the cheapest cleaning day from lost EGP, cleaning cost, water and the Open-Meteo dust-storm forecast. Never cleans when the drop is an attack. | P3.7, P4.1, P5.4 |
| **Smart energy management** | Battery and load model with a scheduler that uses trusted forecasts only; decisions on untrusted data are rejected. | P4.2, P5.4 |

### 2.3 Assistant

A chat panel in the dashboard so anyone can understand the system's state in plain words:

- Default questions ("Why is output low today?", "Is anything under attack?") answered offline from the data.
- Free questions answered by **Gemini** from a numbers-only snapshot of the system state.
- Read-only: it explains, it never acts. No keys, no free text from devices in the snapshot, and a
  prompt-injection test in the experiments. The API key lives in `.env` only (see `SECURITY.md`).

Tasks: P4.6, P5.6.

### 2.4 Optional, dropped and later

- **Optional (kept, done inside their task if time allows):** hash-chained quarantine log (P2.2), GRU/LSTM
  comparison against the classifier (P3.2).
- **Dropped:** clear-sky / BH1750 third irradiance witness; counterfactual shadow twin.
- **Later, only after P6:** cleaning robot, secure boot and signed OTA, secure element, VPN, LoRa or 4G, hosting
  the dashboard online.

## 3. Phases

Seven phases, each with exactly seven tasks and a gate. **There are no dates.** A phase is done when its gate passes
with evidence and every task in it has a handoff. Task details, dependencies and gate checklists:
[`plan-tasks.md`](plan-tasks.md).

| Phase | Name | Goal |
|---|---|---|
| P0 | Analysis & design | Agree on what we build and how the parts talk before writing code: requirements, architecture, message format draft, threat model, data sources, physics spec, interfaces and UML. |
| P1 | Walking skeleton | One clean simulated day flows end to end through a signed message to the dashboard. |
| P2 | Security & detection | Reject bad messages, harden the broker, simulate faults, check against the reference panel, detect drift. |
| P3 | AI & trust | Name the cause, know how sure we are, explain it, score trust and respond to attacks; advanced attacks; soiling forecast. |
| P4 | Decisions, federated & dashboard | Cleaning and energy decisions, federated learning and its security, the full dashboard and assistant, the experiment runner. |
| P5 | Experiments & report | Prove each layer's value with reproducible numbers. **The software prototype is complete here.** |
| P6 | Hardware | Replace the simulated parts with two ESP32-S3 boards, safely, and repeat the key results on real data. |

### Contracts between tracks

Sixteen contracts (C1–C16) fix the interfaces one task produces and others use: message format, KeyProvider,
Sensor and Clock, store schema, labels, residual record, feature window, diagnosis result, trust state, response
API, soiling forecast, REST API, assistant snapshot, experiment config, federated update, topics and ACL. Each has
an owner task and a file; once **frozen** it changes only through a decision record. List:
[`plan-tasks.md` § Cross-track contracts](plan-tasks.md#cross-track-contracts).

## 4. How we work

Full workflow: [`workflow.md`](workflow.md). In short:

1. **Pick a task** whose inputs are done (dashboard "Ready", or `plan_board.py ready`). Anyone can take any task;
   there is no fixed rotation ([decision 0008](decisions/0008-tasks-and-handoffs.md)).
2. **Read the handoffs** of every task it depends on (`plan_board.py show <id>` lists them).
3. **Branch** from `dev` as `feat/p1.3-plant-simulator`, plan, build with tests.
4. **Write the handoff** at `docs/handoff/P<n>/P<n>.<m>.md`, mark the task done on the board, open a PR into `dev`.
5. **Merge** = the task is done; the dashboard shows it and the next tasks become ready.

Rules that never change: labels never reach detectors; no secrets in Git, logs or output; the main and reference
panels never share a key; hardware sits behind interfaces; every experiment is seeded; attack code has a rate cap
and kill switch and targets localhost only. See [`../AGENTS.md`](../AGENTS.md) and [`../SECURITY.md`](../SECURITY.md).

## 5. Evaluation

Systems A to E on the same data, so each layer's value is measured:

| System | Description |
|---|---|
| A | Thresholds with ordinary security |
| B | AI only |
| C | Twin only |
| D | Twin + AI |
| E | Full system with the reference panel and trust score |

Fault, security, forgery, response, decision, federated and assistant experiments are listed in
[`experiments.md`](experiments.md). A forgery consistent with the physics on every path may go undetected: it is
tested, and its miss rate is reported as a limit (single-key and full-key compromise separately).

## 6. Technical choices

| Area | Choice |
|---|---|
| Language and tooling | Python 3.12, uv, ruff, pytest, GitHub Actions ([0002](decisions/0002-python-uv-monorepo.md)) |
| Physics | pvlib; PVGIS hourly weather for Cairo, Aswan, Alexandria; GPVS-Faults dataset |
| AI | scikit-learn, XGBoost, MAPIE (conformal), SHAP, Flower (federated) |
| Backend / frontend | FastAPI + SQLite; React + Vite + TypeScript ([0007](decisions/0007-react-fastapi-dashboard.md)) |
| Assistant | Gemini API, read-only, numbers-only snapshot |
| Weather forecast | Open-Meteo (dust storm) |
| Messaging | Mosquitto MQTT, HMAC-SHA256, mutual TLS |
| Hardware (P6) | ESP32-S3 per panel, separate eFuse keys; INA226 current sensor ([0004](decisions/0004-ina226-current-sensor.md)); DS18B20 temperature |

Recommendations carried over:

- **Physics first, then AI:** twin residual and CUSUM, then Isolation Forest, then the cause classifier with
  UNKNOWN. GRU/LSTM only if it beats the baseline by a preset margin. Report the result even if AI adds nothing.
- **Timestamp window:** configurable, default 5 s; tested at 5 s, 30 s and under a clock-shift attack.
- **Panel comparison:** through each panel's rated Isc and coefficients, never raw power. Placeholders until the
  datasheets arrive.
- **Keys:** development keys from environment variables now; a separate eFuse key per board in P6, tried on a spare
  board first.

## 7. Safety

Hardware work starts only after an instructor or qualified person reviews the wiring and supervises the first
power-up (P6.1, [`safety.md`](safety.md)). Attacks run only against the local broker with a rate cap and kill switch
([`../SECURITY.md`](../SECURITY.md)).

## 8. Still open

- Datasheets of the 100 W and 10 W panels (Voc, Isc, Pmax, coefficients).
- Whether a battery and load are part of the real prototype, and their voltage.
- The university's deliverables and their dates ([`university/`](university/)).
