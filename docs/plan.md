# Plan of record: Trust-Aware Digital Twin for Solar Microgrids

The **scope** (sections 1–2) was agreed on 4 Dec 2026 and approved by the supervisor. The summary, updated on 8 Dec with the
new work plan, is [`references/supervisor-summary-updated-2026-12-08.pdf`](references/supervisor-summary-updated-2026-12-08.pdf).
The **structure** (sections 3–4) was revised on 8 Dec 2026 for eight people and a virtual-hardware track
([decision 0009](decisions/0009-plan-v2-eight-tasks-and-virtual-hardware.md)); the scope did not change.

- **This file** says what we build and why, how the work is split, and how we work.
- **[`plan-tasks.md`](plan-tasks.md)** lists every task with its work, output, "done when", what it continues from,
  gates and contracts. It is generated from the team board, so it always matches the
  [dev dashboard](dashboard/index.html).
- **[`workflow.md`](workflow.md)** is how a task goes from picked to merged.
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
| Plant simulator | 100 W main and 10 W reference panels on real PVGIS hourly weather for Cairo, Aswan and Alexandria; battery, charge controller and load; injected faults; labels written to a separate file. The simulator uses a more detailed model than the twin, so the twin is not checked against itself. | P1.3, P2.4 |
| Devices | One device per panel, each with its own identity, key, certificate and topic scope; sign and publish over MQTT. Built twice: in Python for speed, and as ESP32-S3 firmware that runs in emulation (Wokwi, esp32sim) and later on the real boards. | P1.4, P1.8, P2.8 |
| Broker | Mosquitto with a self-signed CA, mutual TLS, per-topic ACLs and an ACL audit script. | P2.1 |
| Verifier + quarantine | Rejects bad signature, replay, stale timestamp, sequence gap and duplicate; logs each reject with its cause. | P1.5, P2.2 |
| Digital twin + CUSUM | pvlib twin of the main panel, residual, CUSUM drift detection. | P1.6, P2.6 |
| Reference witness | Reference panel compared through each panel's rated Isc (never raw power); V/I/P consistency check. | P2.5 |
| AI diagnosis | Random Forest / XGBoost with an UNKNOWN class; Isolation Forest baseline. | P3.1, P3.2 |
| Trust score | One score per node from cryptography, residual and reference; normal / suspect / isolated; the gate every decision passes. | P3.4 |
| Attacker client | Rate cap, kill switch, seeded and logged runs, local broker only. Base, broker, device, clock-shift, forgery, drift, DoS and command-injection attacks. | P2.3, P2.8, P3.6 |
| API + dashboard | FastAPI (`src/trusttwin/api/`) with login and roles; React + Vite + TypeScript (`web/`) ([decision 0007](decisions/0007-react-fastapi-dashboard.md)); SQLite storage; a live view of the hardware. | P1.7, P2.7, P4.5, P4.8 |
| Virtual hardware | The exact boards and sensors we plan to buy, simulated with our real firmware, fed by the plant simulator, and used to choose the parts before buying them ([decision 0010](decisions/0010-public-repo-and-hardware-simulation-tools.md)). | P0.8, P1.8, P2.8, P3.8, P4.8, P5.8 |

### 2.2 The supervisor's seven features (mandatory)

| Feature | How we do it | Tasks |
|---|---|---|
| **Predictive fault detection** | Soiling-rate estimate from the twin residual and CUSUM; forecast of the days until cleaning pays off. | P3.7, P4.1 |
| **Explainable AI** | SHAP values for every diagnosis, shown as an evidence card (what the twin, reference and signatures said). | P3.3, P4.5 |
| **Uncertainty-aware diagnosis** | Conformal prediction (MAPIE) gives a set of possible causes at 90 % coverage; a wide set means UNKNOWN. | P3.3, P5.1 |
| **Federated learning** | Three simulated sites (one per city, `site_id` in every message) train a small MLP with Flower FedAvg without sharing raw data; a poisoned site is limited by median and trust-weighted aggregation. | P4.3, P4.4, P5.5 |
| **Autonomous cyber response** | Graded response from the trust score: down-weight, isolate (block the topic), continue on twin estimates, recover automatically. Key rotation waits for human approval. | P3.4, P3.5, P5.3 |
| **Intelligent cleaning optimization** | Picks the cheapest cleaning day from lost EGP, cleaning cost, water and the Open-Meteo dust-storm forecast. Never cleans when the drop is an attack. | P3.7, P4.1, P5.4 |
| **Smart energy management** | Battery and load model with a scheduler that uses trusted forecasts only; decisions on untrusted data are rejected. The schedule acts through a load relay on the main node, commanded only by the gateway through the broker ([decision 0012](decisions/0012-load-relay-on-the-main-node.md)). | P4.2, P5.4 |

### 2.3 Assistant

A chat panel in the dashboard so anyone can understand the system's state in plain words:

- Default questions ("Why is output low today?", "Is anything under attack?") answered offline from the data.
- Free questions answered by **Gemini** from a numbers-only snapshot of the system state.
- Read-only: it explains, it never acts. No keys, no free text from devices in the snapshot, and a
  prompt-injection test in the experiments. The API key lives in `.env` only (see `SECURITY.md`).

Tasks: P4.6, P5.6.

### 2.4 Dropped and later

- **Dropped:** clear-sky / BH1750 third irradiance witness; counterfactual shadow twin (decision 0006);
  the optional GRU/LSTM comparison and hash-chained quarantine log (decision 0009, to fit 4–5 months).
- **Later, only after P6:** cleaning robot, secure boot and signed OTA, secure element, VPN, LoRa or 4G, hosting
  the product dashboard online. (The dev dashboard of the team board is online already; that is a different thing.)

## 3. Phases

Seven phases, **eight tasks each, one per team member**; owners rotate from phase to phase. There are no dates; the
suggested pace fits about 4–5 months. A phase is done when its gate demo passes, every task has a handoff and the
phase's report chapter is complete. Task details: [`plan-tasks.md`](plan-tasks.md).

| Phase | Name | The phase is done when… (gate demo) | Report chapter | Suggested pace |
|---|---|---|---|---|
| P0 | Foundations | The design pack is reviewed, the contracts are drafted, and our firmware runs in Wokwi and esp32sim from the repo, reproducing the message spec's test vector. | Introduction, requirements, design | ~2 weeks |
| P1 | Walking skeleton | One command runs a clean simulated day: simulator → devices (Python **and** emulated ESP32) → broker → verifier → SQLite → API → browser chart. | The skeleton; the simulated hardware | ~3 weeks |
| P2 | Security & detection | Attacks are rejected and logged with the right cause over mTLS (including against the emulated ESP32s). Four faults are simulated, and CUSUM alarms on dust and stays silent on clean days. | Security design and detection | ~3 weeks |
| P3 | AI & trust | Each diagnosis comes with its cause, conformal set and SHAP evidence. The trust score isolates forgeries, the soiling forecast works, and the results are also scored on data that went through the real firmware. | AI and trust | ~3 weeks |
| P4 | Decisions, federated & dashboard | Cleaning and energy decisions are made on trusted data only; the 3-site federated model trains and a poisoned site is down-weighted; the full dashboard has a live hardware view and the assistant works. | Decisions, federated, dashboard, assistant | ~3 weeks |
| P5 | Experiments & software complete | Every results table reproduces from a clean clone, the software prototype is complete, and a final, simulation-validated parts list and schematic are approved for purchase. | Experiments and results; limits | ~2–3 weeks |
| P6 | Real hardware & final delivery | Two real ESP32-S3 boards run the same firmware, send signed real readings to the same verifier, and match the simulation within a measured band. The final report and live demo are done. | Hardware; final assembly | ~2–3 weeks + shipping |

**Task 8 of P0–P5 is the virtual-hardware task.** It simulates the exact hardware we plan to buy, runs our real
firmware, and connects it to that phase's software. Real parts are bought only at the start of P6, after the
simulation has shown which ones we need. P6 then swaps the emulated boards for real ones without changing the
pipeline.

### Contracts between tasks

Seventeen contracts (C1–C17) fix the interfaces one task produces and others use: message format, KeyProvider,
Sensor and Clock, store schema, labels, residual record, feature window, diagnosis result, trust state, response
API, soiling forecast, REST API, assistant snapshot, experiment config, federated update, topics and ACL, and the
hardware bridge feed. Each has an owner task and a file; once **frozen** it changes only through a decision record.
List: [`plan-tasks.md` § Cross-track contracts](plan-tasks.md#cross-track-contracts).

## 4. How we work

Full workflow: [`workflow.md`](workflow.md). In short:

1. **Phase start.** The eight tasks are assigned, one per person, rotating so everyone works on security, physics,
   AI, the dashboard and the hardware over the project.
2. **Read** the handoffs of the earlier-phase tasks yours continues from (`plan_board.py show <id>`).
3. **Same-phase links** go through a contract or a fixture: all eight tasks start together and nobody waits.
4. **Build** on a branch from `dev` with tests; write the handoff and your section of the phase's report chapter;
   mark the task done on the board; open a PR into `dev`. Merged = done.
5. **Join and gate.** At the end of the phase the owners connect the real parts in place of the fixtures, run the
   gate demo once and record it in `docs/gates/P<n>.md`.

Rules that never change: labels never reach detectors; no secrets in Git, logs or output (simulator firmware uses
only `SIM-ONLY` placeholder keys); the main and reference panels never share a key; hardware sits behind interfaces;
every experiment is seeded; attack code has a rate cap and kill switch and targets the local broker only. See
[`../AGENTS.md`](../AGENTS.md) and [`../SECURITY.md`](../SECURITY.md).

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
[`experiments.md`](experiments.md). The fault and security experiments run twice: on the Python devices and through
the emulated firmware (hardware-in-the-loop, HIL), so results hold on data with the real sensor resolution, timing
and reboots. A subset is repeated on the real boards in P6, and the simulation is compared with reality. A forgery
consistent with the physics on every path may go undetected: it is tested, and its miss rate is reported as a limit
(single-key and full-key compromise separately).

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
| Hardware | One ESP32-S3 per panel, firmware in `hardware/`; INA226 current sensor ([0004](decisions/0004-ina226-current-sensor.md)); DS18B20 temperature; final parts chosen in P5.8 |
| Hardware simulation | Starting from Wokwi for VS Code (live, visual) and esp32sim (scripted, seeded runs), both running the same firmware ([0010](decisions/0010-public-repo-and-hardware-simulation-tools.md)). How they are set up, or whether other tools replace them, is up to the hardware tasks ([0011](decisions/0011-hardware-approach-left-to-the-task-owners.md)) |

Recommendations carried over:

- **Physics first, then AI:** twin residual and CUSUM, then Isolation Forest, then the cause classifier with
  UNKNOWN. Report the result even if AI adds nothing.
- **Timestamp window:** configurable, default 5 s; tested at 5 s, 30 s and under a clock-shift attack.
- **Panel comparison:** through each panel's rated Isc and coefficients, never raw power. Placeholders until the
  datasheets arrive.
- **Keys:** development keys from environment variables in Python; fixed `SIM-ONLY` placeholder keys in the
  emulated firmware; a separate key provisioned on each real board in P6.4, tried on a spare board first.

## 7. Safety

Hardware work starts only after an instructor or qualified person reviews the wiring and supervises the first
power-up (P6.1, [`safety.md`](safety.md)); P5.8 prepares the review pack. Attacks, including the device attacks in
emulation, run only against the local broker with a rate cap and kill switch ([`../SECURITY.md`](../SECURITY.md)).

## 8. Still open

- Datasheets of the 100 W and 10 W panels (Voc, Isc, Pmax, coefficients): placeholders until P5.8 picks the panels.
- Battery, charge controller and load of the real prototype: chosen in P4.8, confirmed in P5.8.
- The university's deliverables and their dates ([`university/`](university/)); a phase gate can be lined up with
  them.
