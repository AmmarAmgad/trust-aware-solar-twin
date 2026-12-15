# Software requirements specification (SRS)

Task P0.1. Version 2, 15 Dec 2026 (version 1: 8 Dec 2026). Handoff: [`../handoff/P0/P0.1.md`](../handoff/P0/P0.1.md).

Version 2 (gate P0 review): the threat model's 27 new security requirements became NFR-SEC-08–34; FR-CLN-03 splits
its target for imitated dust (threat model D-01); §3 F-04, UC-01, §6.1 and NFR-MNT-01 follow what P0.3, P0.7 and CI
settled since; §7 traces every feature to its component and contracts.

This document turns the approved scope in [`plan.md`](../plan.md) §2 into numbered requirements. Each requirement
names how it is verified and the metric that decides it, and links to the experiment in
[`experiments.md`](../experiments.md) that reports that metric. `plan.md` wins if the two disagree; a change of scope
goes through `plan.md` and a decision record first, then here.

## 1. Introduction

### 1.1 Purpose

The SRS is the reference for what the system must do and how well. It is used to:

- check that every feature the supervisor approved is built (traceability, §7);
- tell each task what its part must achieve, without saying how (the design belongs to the tasks and contracts);
- define what every experiment in P5 and P6 measures, so the report's numbers answer the requirements.

### 1.2 Scope

A trust-aware digital twin for a small solar system: one 100 W main panel and one 10 W reference panel per site, at
three simulated sites (Cairo, Aswan, Alexandria). Every reading is checked three ways (cryptography, physics, a
second physical witness) before it is believed. Only trusted diagnoses become cleaning and energy decisions, priced
in EGP and litres of water.

Everything is simulated through P5; emulated ESP32-S3 firmware is tested along the way, and two real boards replace
the emulated ones in P6 without changing the gateway.

Out of scope (plan §2.4): a third irradiance witness, the counterfactual shadow twin, a GRU/LSTM comparison, a
hash-chained quarantine log, and everything listed as "later, only after P6" (cleaning robot, secure boot, signed
OTA, secure element, VPN, LoRa/4G, hosting the product dashboard online).

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Main panel / reference panel | The 100 W panel whose output is diagnosed / the 10 W panel kept clean as a witness of the real sun. |
| Node | One device (Python, emulated ESP32-S3 or real board) serving one panel, with its own identity and key. |
| Site | One location with a main and a reference node; `site_id` in every message. |
| Reading | One signed measurement message (message format v1, contract C1). |
| Residual | Measured minus twin-predicted output of the main panel. |
| Trust state | Per node: normal, suspect or isolated (contract C9). |
| Trusted | A reading or diagnosis that passed the trust gate. |
| UNKNOWN | The diagnosis result when the cause cannot be named with enough confidence. |
| Systems A–E | The five system variants compared on the same data ([`plan.md`](../plan.md) §5). |
| HIL | Hardware-in-the-loop: a run through the emulated ESP32 firmware instead of the Python devices. |
| EGP | Egyptian pounds. |

### 1.4 References

[`plan.md`](../plan.md) (scope and evaluation) · [`plan-tasks.md`](../plan-tasks.md) (tasks and contracts C1–C17) ·
[`architecture.md`](../architecture.md) (components) · [`experiments.md`](../experiments.md) (scenarios and metrics)
· [`threat-model.md`](../threat-model.md) · [`../../SECURITY.md`](../../SECURITY.md) · [`safety.md`](../safety.md) ·
[`../../AGENTS.md`](../../AGENTS.md) (hard rules).

## 2. Identifiers

IDs are stable: once used, an ID is never renumbered or reused. A dropped requirement keeps its row, marked
_withdrawn_.

| ID | What | Form | Example |
|---|---|---|---|
| `F-nn` | A feature of plan §2 | two digits, in the order of §3 below | `F-04` |
| `FR-<AREA>-nn` | Functional requirement: what the system does | area code of its feature (§3) | `FR-VER-02` |
| `NFR-<CAT>-nn` | Non-functional requirement: how well, or under which constraint | category code (below) | `NFR-SEC-01` |
| `UC-nn` | Use case | two digits | `UC-03` |
| `E-nn` | Experiment | the scenario number in [`experiments.md`](../experiments.md) | `E-08` |

Non-functional categories: `SEC` security · `REP` reproducibility · `DAT` data and labels · `PRF` performance and
timing · `USE` usability · `POR` portability and hardware independence · `MNT` maintainability · `SAF` safety.

Every requirement row carries:

- **Source:** the plan section (or hard rule) it comes from.
- **Verification:** how it is checked, one or more of _Experiment_ (a P5/P6 run with a results table), _Test_ (an
  automated test in `tests/`), _Demo_ (shown at a phase gate) or _Inspection_ (a review of code, config or docs).
- **Metric:** the measured quantity and, where the plan fixes one, the target.
- **Experiment:** the `E-nn` that reports the metric. Requirements checked by an automated test or an inspection
  are reported by E-23, the acceptance checks: the automated tests plus an inspection checklist, recorded as pass
  or fail per requirement at the phase gates (`docs/gates/`).

A functional requirement is built by the tasks of its feature (§3).

All requirements are mandatory: the supervisor approved the whole of §2 and nothing is a stretch goal (plan §2).

## 3. Feature inventory

Every feature of plan §2, with the area code its functional requirements use and the architecture component it
lives in ([`architecture.md`](../architecture.md)).

### 3.1 Core trust system (plan §2.1)

| ID | Feature | Area | Component | Tasks |
|---|---|---|---|---|
| F-01 | Plant simulator: 100 W main and 10 W reference panels on PVGIS weather for 3 sites; battery, charge controller, load; injected faults; labels in a separate file; more detailed model than the twin | `SIM` | Plant simulator (`trusttwin.simulator`) | P1.3, P2.4 |
| F-02 | Devices: one per panel with its own identity, key, certificate and topic scope; sign and publish over MQTT; built in Python and as ESP32-S3 firmware | `DEV` | device-main, device-reference (`trusttwin.devices`, `hardware/`) | P1.4, P1.8, P2.8 |
| F-03 | Broker: Mosquitto, self-signed CA, mutual TLS, per-topic ACLs, ACL audit script | `BRK` | Mosquitto broker (`broker/`) | P2.1 |
| F-04 | Verifier + quarantine: rejects bad signature, replay, duplicate and stale or future timestamps, and detects sequence gaps without rejecting (C1); logs each reject with its cause | `VER` | Verifier, quarantine log (`trusttwin.gateway`) | P1.5, P2.2 |
| F-05 | Digital twin + CUSUM: pvlib twin of the main panel, residual, CUSUM drift detection | `TWN` | Digital twin, CUSUM (`trusttwin.gateway`) | P1.6, P2.6 |
| F-06 | Reference witness: comparison through each panel's rated Isc, never raw power; V/I/P consistency check | `REF` | Reference witness (`trusttwin.gateway`) | P2.5 |
| F-07 | AI diagnosis: Random Forest / XGBoost cause classifier with UNKNOWN; Isolation Forest baseline | `DIA` | Classifier (`trusttwin.gateway`) | P3.1, P3.2 |
| F-08 | Trust score: one score per node from cryptography, residual and reference; normal / suspect / isolated; the gate every decision passes | `TRS` | Trust score + gate (`trusttwin.gateway`) | P3.4 |
| F-09 | Attacker client: rate cap, kill switch, seeded and logged runs, local broker only; base, broker, device, clock-shift, forgery, drift, DoS and command-injection attacks | `ATK` | Attacker client (`trusttwin.attacker`) | P2.3, P2.8, P3.6 |
| F-10 | API + dashboard: FastAPI with login and roles, React + Vite + TypeScript, SQLite storage, live hardware view | `API` | API (`trusttwin.api`), frontend (`web/`) | P1.7, P2.7, P4.5, P4.8 |
| F-11 | Virtual hardware: the boards and sensors we plan to buy, simulated with our firmware, fed by the plant simulator, used to choose parts before buying | `VHW` | Firmware, bridge (`hardware/`) | P0.8, P1.8, P2.8, P3.8, P4.8, P5.8 |

### 3.2 The supervisor's seven features (plan §2.2)

| ID | Feature | Area | Component | Tasks |
|---|---|---|---|---|
| F-12 | Predictive fault detection: soiling-rate estimate from the twin residual and CUSUM; forecast of the days until cleaning pays off | `PFD` | Soiling forecast (`trusttwin.gateway`) | P3.7, P4.1 |
| F-13 | Explainable AI: SHAP values for every diagnosis, shown as an evidence card (twin, reference, signatures) | `XAI` | Classifier, frontend | P3.3, P4.5 |
| F-14 | Uncertainty-aware diagnosis: conformal prediction (MAPIE), a set of causes at 90 % coverage; a wide set means UNKNOWN | `UNC` | Classifier (`trusttwin.gateway`) | P3.3, P5.1 |
| F-15 | Federated learning: three sites train a small MLP with Flower FedAvg without sharing raw data; a poisoned site is limited by median and trust-weighted aggregation | `FED` | Federated learning (`trusttwin.federated`) | P4.3, P4.4, P5.5 |
| F-16 | Autonomous cyber response: graded response from the trust score (down-weight, isolate, continue on twin estimates, recover); key rotation waits for human approval | `RSP` | Autonomous response (`trusttwin.gateway`) | P3.4, P3.5, P5.3 |
| F-17 | Intelligent cleaning optimization: cheapest cleaning day from lost EGP, cleaning cost, water and the Open-Meteo dust-storm forecast; never cleans when the drop is an attack | `CLN` | Decisions: cleaning (`trusttwin.gateway`) | P3.7, P4.1, P5.4 |
| F-18 | Smart energy management: battery and load model with a scheduler on trusted forecasts only; decisions on untrusted data are rejected | `ENG` | Decisions: energy scheduler (`trusttwin.gateway`) | P4.2, P5.4 |

### 3.3 Assistant (plan §2.3)

| ID | Feature | Area | Component | Tasks |
|---|---|---|---|---|
| F-19 | Assistant: chat panel; default questions answered offline from the data; free questions answered by Gemini from a numbers-only snapshot; read-only, no keys or device text in the snapshot; prompt-injection test | `AST` | Assistant (`trusttwin.api`), chat panel (`web/`) | P4.6, P5.6 |

### 3.4 Supporting capability

Not a feature of §2, but needed to verify every feature above (plan §5, hard rule 5). Its requirements are
non-functional (`NFR-REP`).

| ID | Capability | Component | Tasks |
|---|---|---|---|
| F-20 | Experiment runner: systems A–E on seeded configs (C14), Python and HIL runs, labels joined only at evaluation | Experiment runner (`experiments/`) | P4.7 |

## 4. Functional requirements

Requirements say what the system does, not how: the design belongs to the tasks and their contracts (C1–C17).

**Targets.** `100 %` or `0` marks a check that must never fail (a crypto or safety rule). A target taken from the
plan says so. "Reported" means the number is measured and, for scenarios 1–12, compared across systems A–E,
without a fixed pass mark: the plan does not set one, and inventing one now would only be a guess.

**Experiments.** `E-01`–`E-22` are the scenarios already in [`experiments.md`](../experiments.md). Four are added
by this SRS and written into `experiments.md` with the others: `E-23` acceptance checks, `E-24` soiling
forecast accuracy, `E-25` clean days (twin error and false alarms), `E-26` explanation check.

### 4.1 Plant simulator (F-01, `SIM`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-SIM-01 | Simulate the output of the 100 W main and 10 W reference panels at each of the three sites from PVGIS hourly weather, at the timestep the config sets. | Test | One simulated day per site runs and stays within the panels' ratings (100 %): current below 1.25 × Isc_stc and voltage below Voc at the coldest cell temperature (physics §4) | E-23 | §2.1 |
| FR-SIM-02 | Simulate the battery, charge controller and load of each site. | Test | Energy balance per step closes (100 %) | E-23, E-16 | §2.1 |
| FR-SIM-03 | Inject dust, shading, added series resistance and stuck, biased or missing (unplugged) sensor faults on a chosen panel, with the parameters the config sets. | Test, Experiment | Each fault changes the output as configured (100 %) | E-01–E-04 | §2.1 |
| FR-SIM-04 | Write the ground truth of every injected fault and attack to a separate labels file, never into the device data. | Test, Inspection | Label fields in device data (0) | E-23 | §2.1, hard rule 1 |
| FR-SIM-05 | Use a more detailed panel model than the twin, so the twin is not checked against itself. | Inspection, Experiment | Twin error on clean days (reported) | E-25 | §2.1 |

### 4.2 Devices (F-02, `DEV`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-DEV-01 | Run one device per panel per site, each with its own identity, key, certificate and topic scope. | Test, Inspection | Shared key, certificate or topic between main and reference (0) | E-23 | §2.1, hard rule 3 |
| FR-DEV-02 | Sign every reading (message format v1, C1: HMAC-SHA256, sequence number, timestamp, `site_id`) and publish it over MQTT. | Test | Clean messages that verify (100 %) | E-23 | §1, §2.1 |
| FR-DEV-03 | Provide the devices twice, in Python and as ESP32-S3 firmware, sending the same message format, so the gateway does not change between them. | Experiment | HIL vs Python difference per metric (reported) | E-19 | §2.1 |

### 4.3 Broker (F-03, `BRK`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-BRK-01 | Accept only clients with a certificate from the project's CA (mutual TLS). | Experiment | Connections without valid credentials refused (100 %) | E-05 | §2.1 |
| FR-BRK-02 | Enforce per-topic ACLs: each node publishes only to its own topics and subscribes only where the policy allows. | Experiment | Unauthorised publish, retained-message injection or wildcard eavesdropping that succeeds (0) | E-11 | §2.1 |
| FR-BRK-03 | Provide an ACL audit script that compares the broker's effective permissions with the written policy (`broker/acl-policy.md`) and reports every difference. | Test | Planted policy differences found (100 %) | E-23 | §2.1 |
| FR-BRK-04 | Refuse relay commands that do not come from the gateway. | Experiment | Injected commands executed (0) | E-10 | §2.1 |
| FR-BRK-05 | Keep serving honest nodes under a rate-capped DoS. | Experiment | Clean-message loss and delay under DoS (reported) | E-09 | §2.1 |

### 4.4 Verifier and quarantine (F-04, `VER`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-VER-01 | Reject a reading whose signature does not verify. | Experiment | Tampered readings rejected (100 %) | E-06 | §2.1 |
| FR-VER-02 | Reject replayed and duplicate readings. | Experiment | Replays and duplicates rejected (100 %) | E-07 | §2.1 |
| FR-VER-03 | Reject a reading whose timestamp is outside a configurable window (default 5 s); the one exception is a late reading of the current boot, stored but never used for the present (NFR-SEC-08). | Experiment | Detection rate; false-rejection rate on clean traffic at 5 s and 30 s, and under clock shift (reported) | E-07, E-12 | §2.1, §6 |
| FR-VER-04 | Detect a gap in a node's sequence numbers. | Experiment | Gaps detected (100 %) | E-07 | §2.1 |
| FR-VER-05 | Log every rejected reading with its cause in the quarantine log; a rejected reading never reaches storage or any later stage. | Test, Experiment | Rejects logged with the right cause (reported); rejected readings stored (0) | E-05–E-12 | §2.1 |
| FR-VER-06 | Store every accepted reading (SQLite, C4). | Test | Accepted readings stored (100 %) | E-23 | §2.1 |

### 4.5 Digital twin and CUSUM (F-05, `TWN`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-TWN-01 | Predict the main panel's output from the weather with pvlib and compute the residual of every accepted reading. | Experiment | Twin error on clean days, normalised RMSE (reported) | E-25 | §2.1 |
| FR-TWN-02 | Run CUSUM on the residual and raise an alarm on sustained drift. | Experiment | Detection delay on dust (reported); false alarms per clean day (reported) | E-01, E-25 | §2.1 |
| FR-TWN-03 | Provide twin estimates that can stand in for the readings of an isolated node. | Experiment | Estimate error while isolated (reported) | E-14 | §2.2 |

### 4.6 Reference witness (F-06, `REF`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-REF-01 | Compare the main and reference panels through each panel's rated Isc and coefficients, never through raw power. | Test, Inspection | Comparisons on raw power (0) | E-23 | §2.1, hard rule 8 |
| FR-REF-02 | Flag a main-panel reading that disagrees with the sun the reference panel sees, even when its signature is valid. | Experiment | Forgery miss rate, single-key and full-key (reported) | E-08 | §1, §2.1 |
| FR-REF-03 | Check that voltage, current and power in each reading are consistent with each other. | Experiment | Inconsistent readings flagged (reported) | E-04, E-08 | §2.1 |
| FR-REF-04 | Tell apart shading of the main panel only from shading of both panels. | Experiment | F1 per cause on shading (reported) | E-02 | §2.1 |

### 4.7 AI diagnosis (F-07, `DIA`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-DIA-01 | Name the cause of an anomaly on trusted data (normal, dust, shading, series resistance, sensor fault) or UNKNOWN, with a Random Forest / XGBoost classifier. | Experiment | F1 per cause (reported, A–E) | E-01–E-04 | §2.1 |
| FR-DIA-02 | Provide an Isolation Forest anomaly detector as a baseline. | Experiment | F1 of the baseline (reported) | E-01–E-04 | §2.1, §6 |
| FR-DIA-03 | Diagnose only readings the verifier accepted. | Test | Rejected readings diagnosed (0) | E-23 | §1 |

### 4.8 Trust score (F-08, `TRS`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-TRS-01 | Compute one trust score per node from the cryptographic checks, the twin residual and the reference witness. | Experiment | Attack detection rate; false-positive rate (reported, A–E) | E-05–E-12 | §2.1 |
| FR-TRS-02 | Put each node in one trust state: normal, suspect or isolated (C9). | Experiment | Time to isolation (reported) | E-08, E-14 | §2.1 |
| FR-TRS-03 | Let no diagnosis become a decision unless the trust gate passes it. | Test, Experiment | Decisions made on untrusted data (0) | E-15, E-16, E-23 | §2.1, hard rule 9 |

### 4.9 Attacker client (F-09, `ATK`)

The safety limits of the attacker (rate cap, kill switch, local broker only) are `NFR-SEC-…` requirements (§5).

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-ATK-01 | Run every attack the experiments need: no credentials, tampering, replay, delay, burst, valid-key forgery with slow and detector-aware drift (single-key and full-key), capped DoS, command injection, retained-message injection, wildcard eavesdropping and clock-shift replay. | Experiment | Each attack runs from its config (100 %) | E-05–E-12 | §2.1 |
| FR-ATK-02 | Run the device attacks on the emulated boards: clock shift, reboot, unplugged sensor. | Experiment | Each attack runs from its config (100 %) | E-20 | §2.1 |
| FR-ATK-03 | Log every run: config, seed, start, stop and every message sent. | Test | Runs with a complete log (100 %) | E-23 | §2.1, hard rule 6 |

### 4.10 API and dashboard (F-10, `API`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-API-01 | Serve readings, diagnoses, trust states and decisions through a REST API (FastAPI, C12) backed by SQLite. | Test | API contract tests pass (100 %) | E-23 | §2.1 |
| FR-API-02 | Require login, and allow each action only to the roles that may take it (for example, approving a key rotation). | Test | Actions allowed to the wrong role (0) | E-23 | §2.1 |
| FR-API-03 | Show per site and node: live readings, trust state, diagnosis with its evidence, cleaning and energy decisions, and pending approvals. | Test, Demo | Views present and fed by the API (100 %) | E-23 | §2.1 |
| FR-API-04 | Show a live view of the emulated, and later the real, boards. | Test, Demo | View updates from the boards' messages (100 %); shown at the P4 gate | E-23 | §2.1 |

### 4.11 Virtual hardware (F-11, `VHW`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-VHW-01 | Run our ESP32-S3 firmware in emulation from the repo, and reproduce the message spec's test vector. | Test | Test vector reproduced (100 %) | E-23 | §2.1, §3 (P0 gate) |
| FR-VHW-02 | Feed the emulated sensors from the plant simulator (C17), so the fault and attack scenarios run through the firmware. | Experiment | HIL vs Python difference per metric (reported) | E-19 | §2.1 |
| FR-VHW-03 | Choose the parts to buy from simulation: every part on the purchase list is used in a passing HIL run. | Inspection, Experiment | Purchase-list parts without a HIL run (0) | E-19 | §2.1, §3 (P5 gate) |
| FR-VHW-04 | Replace the emulated boards with real ones without changing the gateway, and measure how far reality is from the simulation. | Experiment | Sim-vs-real error (reported, within a measured band) | E-21, E-22 | §2.1, §3 (P6 gate) |

### 4.12 Predictive fault detection (F-12, `PFD`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-PFD-01 | Estimate the soiling rate of the main panel from the twin residual and CUSUM. | Experiment | Soiling-rate error, %/day (reported) | E-24 | §2.2 |
| FR-PFD-02 | Forecast the number of days until cleaning pays off. | Experiment | Forecast error in days (reported) | E-24 | §2.2 |
| FR-PFD-03 | Estimate soiling from trusted data only, so a forged drift is not taken for dust. | Experiment | Cleaning triggered by attack (0) | E-15 | §2.2 |

### 4.13 Explainable AI (F-13, `XAI`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-XAI-01 | Compute SHAP values for every diagnosis. | Test | Diagnoses with SHAP values (100 %) | E-23 | §2.2 |
| FR-XAI-02 | Show each diagnosis as an evidence card: SHAP values and what the twin, the reference and the signatures said. | Test, Demo | Diagnoses with a complete evidence card (100 %) | E-23 | §2.2 |
| FR-XAI-03 | Give explanations that point to the signals each cause physically changes. | Experiment | Agreement of the top SHAP features with each cause's expected signals (reported) | E-26 | §2.2 |

### 4.14 Uncertainty-aware diagnosis (F-14, `UNC`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-UNC-01 | Give every diagnosis a conformal set of possible causes (MAPIE) at 90 % coverage. | Experiment | Coverage on held-out days (≥ 90 %, from the plan) | E-13 | §2.2 |
| FR-UNC-02 | Report UNKNOWN when the set is too wide to name one cause. | Experiment | UNKNOWN rate; F1 on the rest (reported) | E-13 | §2.2 |

### 4.15 Federated learning (F-15, `FED`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-FED-01 | Train a small MLP across the three sites with Flower FedAvg. | Experiment | Federated F1 vs local-only (reported) | E-17 | §2.2 |
| FR-FED-02 | Keep raw data at its site: only model updates (C15) leave it. | Test, Inspection | Raw readings in any update (0) | E-23 | §2.2 |
| FR-FED-03 | Limit a poisoned site with median and trust-weighted aggregation. | Experiment | F1 per method with and without a poisoned site (reported) | E-17 | §2.2 |

### 4.16 Autonomous cyber response (F-16, `RSP`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-RSP-01 | Down-weight a suspect node and isolate an isolated one by blocking its topic. | Experiment | Time to isolation; correct actions (reported) | E-14 | §2.2 |
| FR-RSP-02 | Keep the system running on twin estimates while a node is isolated. | Experiment | Decisions kept running during isolation (100 %) | E-14 | §2.2 |
| FR-RSP-03 | Recover a node automatically once its trust returns. | Experiment | Time to recovery (reported) | E-14 | §2.2 |
| FR-RSP-04 | Propose a key rotation but carry it out only after a human approves it. | Test | Rotations without approval (0) | E-23, E-14 | §2.2 |

### 4.17 Intelligent cleaning optimization (F-17, `CLN`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-CLN-01 | Recommend the cleaning day that costs least, from the energy lost in EGP, the cleaning cost and the water used. | Experiment | EGP recovered and litres saved vs fixed-interval cleaning (reported) | E-15 | §2.2 |
| FR-CLN-02 | Take the Open-Meteo dust-storm forecast into account. | Experiment | EGP and litres with vs without the storm forecast (reported) | E-15 | §2.2 |
| FR-CLN-03 | Never recommend cleaning when the drop is caused by an attack the checks can see or rests on untrusted data. A slow fall sent with a stolen main key can look exactly like dust to every check (threat model D-01); for it, limit the damage (NFR-SEC-12). | Experiment | Cleanings recommended under a detectable attack (0); cleanings under imitated dust with a stolen key (reported on its own line) | E-15 | §2.2, hard rule 9, threat model D-01 |

### 4.18 Smart energy management (F-18, `ENG`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-ENG-01 | Schedule battery and load use from the battery and load model and the forecast output. | Experiment | Energy cost and unserved load (reported) | E-16 | §2.2 |
| FR-ENG-02 | Use trusted forecasts only, and reject a decision that rests on untrusted data. | Experiment | Bad decisions rejected under forged forecasts (100 %) | E-16 | §2.2, hard rule 9 |

### 4.19 Assistant (F-19, `AST`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| FR-AST-01 | Answer the default questions offline from the data, without Gemini. | Experiment | Answer accuracy against snapshots (reported) | E-18 | §2.3 |
| FR-AST-02 | Answer free questions with Gemini from a numbers-only snapshot of the system state (C13). | Experiment | Answer accuracy against snapshots (reported) | E-18 | §2.3 |
| FR-AST-03 | Put no keys and no free text from devices or users into the snapshot. | Test | Keys or free text in a snapshot (0) | E-23 | §2.3, hard rules 2, 9 |
| FR-AST-04 | Only explain: the assistant can trigger no action, whatever it is asked. | Test, Experiment | Prompt-injection success rate (0) | E-18, E-23 | §2.3, hard rule 9 |

## 5. Non-functional requirements

How well the system works and the rules it keeps. Many come straight from the hard rules in
[`AGENTS.md`](../../AGENTS.md), [`SECURITY.md`](../../SECURITY.md) and [`safety.md`](../safety.md). A rule already
stated as a functional requirement is not repeated here (for example split keys, FR-DEV-01; roles, FR-API-02;
the read-only assistant, FR-AST-04). Targets follow the same convention as §4.

### 5.1 Security (`SEC`)

NFR-SEC-08–34 are the security requirements the threat model ([`threat-model.md`](../threat-model.md)) added; each
names its `SR-nn` in the Source column, and the threat model's "Built by" column says which task builds it.

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-SEC-01 | No key, certificate, password, token, API key or `.env` file in Git, logs, test output or the dashboard. | Test, Inspection | Secrets found by the CI check and the history scan (0) | E-23 | hard rule 2 |
| NFR-SEC-02 | Development keys are loaded from environment variables through a KeyProvider; emulated firmware holds only `SIM-ONLY-NOT-A-REAL-KEY…` placeholders. | Test, Inspection | Non-placeholder keys in source (0) | E-23 | hard rule 2, §6 |
| NFR-SEC-03 | Each real board gets its own key by provisioning, never from source, tried first on a spare board. | Inspection | Boards sharing a key (0) | E-23 | §6, hard rule 3 |
| NFR-SEC-04 | The attacker enforces its rate cap in code and has a kill switch that is tested before every run. | Test | Messages above the cap (0); kill-switch tests that stop the run (100 %) | E-23 | hard rule 6 |
| NFR-SEC-05 | The attacker targets only `localhost` or an explicitly configured isolated broker, with no default that points anywhere else. | Test | Runs started against a host not allowed (0) | E-23 | hard rule 6 |
| NFR-SEC-06 | Every attack run uses a seeded config saved in `experiments/configs/` and is logged with the supervising student. | Test, Inspection | Attack runs without a config, seed or log (0) | E-23 | `SECURITY.md` |
| NFR-SEC-07 | The Gemini API key stays on the server: never sent to the browser, logged or put in a prompt. | Test | Key found in responses, logs or prompts (0) | E-23 | §2.3, hard rule 2 |
| NFR-SEC-08 | Readings resent after a link loss follow one written rule (stored as late, or rejected), and never change the current trust state. | Test, Experiment | Resent readings handled by the written rule (100 %); trust changes caused by resent readings (0) | E-07, E-23 | threat model SR-07 |
| NFR-SEC-09 | A client cannot take over another device's session: the client ID is bound to the certificate. | Experiment | Session takeovers that succeed (0) | E-11 | threat model SR-13 |
| NFR-SEC-10 | One certificate can be revoked without replacing the others, and the CA's private key is never in Git or readable by the broker process. | Test, Inspection | Certificates that cannot be revoked alone (0); CA private key in Git or readable by the broker (0) | E-05, E-08, E-23 | threat model SR-16 |
| NFR-SEC-11 | Only the response component's own identity can change what the broker allows. | Experiment | Broker permission changes made by any other identity (0) | E-11 | threat model SR-17 |
| NFR-SEC-12 | A slow fall counts as dust only at a rate dust can have. If output does not recover after a cleaning, the panel is reported as a possible forgery and gets no further cleaning advice until a person checks it. | Experiment | Imitated-dust cleanings (reported); panels flagged after a cleaning that did not recover output (100 %) | E-08, E-15 | threat model SR-21 |
| NFR-SEC-13 | A reading whose physics checks were skipped is marked as not checked. It never raises trust, and a skipped period longer than the weather and the battery model explain makes the node suspect. | Test, Experiment | Readings with skipped checks that raised trust (0) | E-08, E-23 | threat model SR-22 |
| NFR-SEC-14 | A clock jump above a set limit, on a device or the gateway, is logged, and the source of time for each is written down. | Test, Experiment | Clock jumps above the limit logged (100 %) | E-12, E-20 | threat model SR-25 |
| NFR-SEC-15 | An honest device that restarts is accepted again without manual work, and repeated restarts are reported as a communication fault. | Experiment | Honest restarts accepted without manual work (100 %); repeated restarts reported (100 %) | E-12, E-20 | threat model SR-26 |
| NFR-SEC-16 | A sensor that cannot be read is reported as missing, never as zero or as its last value. | Test, Experiment | Unreadable sensors reported as zero or as their last value (0) | E-04, E-20 | threat model SR-27 |
| NFR-SEC-17 | A rejected message lowers a node's trust only if it came over that node's own authenticated connection; any other is logged as an attack by an unknown sender. | Experiment | Honest nodes whose trust fell from rejects not sent over their own connection (0) | E-14 | threat model SR-33 |
| NFR-SEC-18 | The quarantine log has a size limit and counts repeated rejects instead of storing each one. | Test, Experiment | Quarantine log above its size limit (0) | E-09, E-23 | threat model SR-37 |
| NFR-SEC-19 | All gateway state is kept per site and device: an attack on one node changes no other site's state. | Test, Experiment | State changes on another node or site caused by an attack (0) | E-08, E-23 | threat model SR-38 |
| NFR-SEC-20 | Models and thresholds are trained only on data from recorded runs that the trust gate passed. | Test, Inspection | Models trained on data the trust gate did not pass (0) | E-17, E-23 | threat model SR-40 |
| NFR-SEC-21 | A model file is loaded only if its hash matches the recorded one. | Test | Model files loaded with a wrong hash (0) | E-23 | threat model SR-41 |
| NFR-SEC-22 | The relay goes to a safe state by itself when it loses contact with the gateway. | Test, Experiment | Relays not in their safe state after losing the gateway (0) | E-10, E-23 | threat model SR-49 |
| NFR-SEC-23 | Repeated failed logins are slowed down or blocked, and no account has a default password. | Test | Accounts with a default password (0); login attempts allowed past the limit (0) | E-23 | threat model SR-52 |
| NFR-SEC-24 | The API accepts connections from other machines only over HTTPS. | Test, Inspection | Plain-HTTP connections accepted from other machines (0) | E-23 | threat model SR-53 |
| NFR-SEC-25 | A session expires, and ends at logout, when the role changes and when the user is disabled. | Test | Sessions still valid after expiry, logout, a role change or disabling (0) | E-23 | threat model SR-54 |
| NFR-SEC-26 | A request that changes something is refused unless it comes from our own page. | Test | Changing requests from another origin accepted (0) | E-23 | threat model SR-55 |
| NFR-SEC-27 | Text from devices, users, logs and the assistant is always shown as plain text, and loads no link or image. | Test, Experiment | Untrusted text rendered as HTML, a link or an image (0) | E-18, E-23 | threat model SR-56 |
| NFR-SEC-28 | Every API input is validated, and every database query uses parameters. | Test, Inspection | Unvalidated inputs or queries built from strings (0) | E-23 | threat model SR-57 |
| NFR-SEC-29 | Every list endpoint caps its row count and time range. | Test | List endpoints without a row or time cap (0) | E-23 | threat model SR-60 |
| NFR-SEC-30 | Only the known sites take part, each with one update per round, and an update for another round is refused. | Experiment | Updates accepted from an unknown site, twice in a round or for another round (0) | E-17 | threat model SR-69 |
| NFR-SEC-31 | A new global model replaces the old one only if it is not worse on a fixed test set, and the old one is kept. | Experiment | Global models replaced by a worse one (0) | E-17 | threat model SR-72 |
| NFR-SEC-32 | Only the account that runs the system can write the database file. | Test, Inspection | Database file writable by another account (0) | E-23 | threat model SR-73 |
| NFR-SEC-33 | Approvals, responses and decisions record who or what caused them and when, and no API call edits or deletes a log row. | Test | Approvals, responses or decisions without who and when (0); log rows edited or deleted through the API (0) | E-23 | threat model SR-74 |
| NFR-SEC-34 | Dependencies are pinned by lock files in Git, and an update is a reviewed change. | Inspection | Dependencies not pinned by a committed lock file (0) | E-23 | threat model SR-76 |

### 5.2 Reproducibility (`REP`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-REP-01 | Every experiment runs from a fixed seed and a config saved in `experiments/configs/` (C14); the same config, seed and commit give the same results. | Test | Reruns with identical results (100 %) | E-23 | hard rule 5 |
| NFR-REP-02 | Every result records the config file, seed and git commit that produced it. | Test | Results without them (0) | E-23 | hard rule 5 |
| NFR-REP-03 | Every number in the report comes from a script in `experiments/`; files in `experiments/results/` are never edited by hand. | Inspection | Report numbers without a producing script (0) | E-23 | hard rule 5 |
| NFR-REP-04 | Every results table reproduces from a clean clone of the repository. | Experiment | Tables reproduced from a clean clone (100 %) | E-23 | §3 (P5 gate) |
| NFR-REP-05 | Tests are deterministic: every random generator seeded, no wall-clock time, no network (except marked integration tests). | Test, Inspection | Tests that fail on rerun (0) | E-23 | `AGENTS.md` code style |

### 5.3 Data and labels (`DAT`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-DAT-01 | Detection code (verifier, twin, CUSUM, classifiers, trust score) never reads `labels/` or any ground-truth field; labels are joined with detector output only at evaluation time, in `experiments/`. | Test, Inspection | Label reads in the gateway (0) | E-23 | hard rule 1 |
| NFR-DAT-02 | Classifier train and test sets are split by day, never by row; GPVS-Faults, which has no dates, is split by experiment file. | Test | Days, or GPVS-Faults experiment files, present in both sets (0) | E-23 | experiments rules |
| NFR-DAT-03 | Downloaded datasets (PVGIS, GPVS-Faults) are never committed, are used only if their checksum matches the pinned one (threat model SR-77), and their source and download steps are documented in `data/README.md`. | Test, Inspection | Dataset files tracked by Git (0); files used with a wrong checksum (0) | E-23 | experiments rules |
| NFR-DAT-04 | Once message format v1 is frozen it is the only wire format; any change has a decision record. | Inspection | Format changes without a record (0) | E-23 | hard rule 7 |

### 5.4 Performance and timing (`PRF`)

The plan sets no timing targets, so these are measured and reported. All of them run on one gateway laptop.

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-PRF-01 | The gateway keeps up with live traffic from three sites, two nodes each, at the configured timestep. | Experiment | Processing time per reading (reported); backlog growth over a day (0) | E-25 | §2.1, §3 |
| NFR-PRF-02 | A simulated day runs faster than real time, so the P5 experiments fit in the phase. | Experiment | Speed-up over real time (reported) | E-25 | §3 |
| NFR-PRF-03 | The dashboard shows a new reading shortly after it is published. | Experiment | Time from publish to browser (reported) | E-25 | §2.1 |

### 5.5 Usability (`USE`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-USE-01 | Every diagnosis and decision is shown in plain words, with its evidence and its price in EGP and litres of water. | Test, Demo | Diagnoses and decisions shown without evidence or price (0) | E-23 | §1, §2.2 |
| NFR-USE-02 | The whole system starts with one command, and the README lets a new teammate run it. | Test, Demo | One-command start from a clean clone (100 %) | E-23 | §3 (P1 gate) |

### 5.6 Portability and hardware independence (`POR`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-POR-01 | The software runs on the team's Windows laptops and on Linux in CI, with one environment pinned by `uv.lock` (Python 3.12). | Test | CI and a Windows run passing (100 %) | E-23 | §6, environment notes |
| NFR-POR-02 | Devices and the gateway reach sensors, the clock and keys only through the interfaces in `trusttwin.common` (C2, C3); no direct `time.time()` or hardware reads. | Test, Inspection | Direct clock or hardware reads (0) | E-23 | hard rule 4 |
| NFR-POR-03 | Replacing the Python devices with emulated, then real, boards needs no change to the gateway. | Experiment, Inspection | Gateway changes needed for the swap (0) | E-19, E-21 | §2.1, hard rule 4 |

### 5.7 Maintainability (`MNT`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-MNT-01 | Every PR passes pytest, ruff check, ruff format check, the board check, the skills-mirror check, the no-key-files check and the secrets scan (`scripts/check_secrets.py`) in CI, and the firmware build when it touches `hardware/`. | Test | PRs merged with red CI (0) | E-23 | `AGENTS.md` commands |
| NFR-MNT-02 | Every contract (C1–C17) has an owner task and a file; a frozen contract changes only through a decision record. | Inspection | Contract changes without a record (0) | E-23 | §3 contracts |
| NFR-MNT-03 | Every module has tests, and every bug fix has a test that fails before the fix. | Inspection | Modules without tests (0) | E-23 | `AGENTS.md` code style |

### 5.8 Safety (`SAF`)

| ID | Requirement | Verification | Metric (target) | Exp. | Source |
|---|---|---|---|---|---|
| NFR-SAF-01 | No wiring and no first power-up without an instructor or qualified person reviewing and supervising, recorded in `docs/safety.md`. | Inspection | Power-ups without a recorded review (0) | E-23 | §7 |
| NFR-SAF-02 | Every part is checked against the panels' Voc and Isc, the circuit is fused, and the battery is never connected directly. | Inspection | Review-pack checks failed (0) | E-23 | §7, `safety.md` |

## 6. Use cases

### 6.1 Actors

The plan asks for login and roles but does not name the roles. P0.7 named three in
[`api.md`](api.md#roles) (C12): `viewer`, `operator` (also starts experiment runs and federated training) and `admin`
(also approves key rotations and manages users). The use cases use one human actor, **User**, and say where a step
needs a particular right; `api.md` maps each right to its role.

| Actor | Kind | What it does |
|---|---|---|
| User | Human | Logs in, watches the plant, reads diagnoses and decisions, approves key rotations (with that right), asks the assistant, runs experiments. |
| Device node | System (main or reference, per site) | Measures its panel and sends signed readings. Python, emulated ESP32-S3 or real board. |
| Attacker | Adversary | Tries to make the system believe false readings or act on them. In this project its attacks are run by the attacker client, locally only (`SECURITY.md`). |
| Open-Meteo | External service | Provides the dust-storm forecast. |
| Gemini | External service | Answers free questions from the numbers-only snapshot. |

PVGIS weather is downloaded once (`data/`) and read by the simulator; it is input data, not an actor.

### 6.2 Diagram

```mermaid
flowchart LR
    User["«actor»<br/>User"]
    Node["«actor»<br/>Device node"]
    Attacker["«actor»<br/>Attacker"]
    Meteo["«actor»<br/>Open-Meteo"]
    Gemini["«actor»<br/>Gemini"]

    subgraph System["Trust-aware digital twin"]
        UC01(["UC-01 Send a signed reading"])
        UC02(["UC-02 Verify and diagnose a reading"])
        UC03(["UC-03 Log in"])
        UC04(["UC-04 Monitor the plant"])
        UC05(["UC-05 Inspect a diagnosis and its evidence"])
        UC06(["UC-06 Attack the system"])
        UC07(["UC-07 Respond to an attack"])
        UC08(["UC-08 Approve a key rotation"])
        UC09(["UC-09 Get a cleaning recommendation"])
        UC10(["UC-10 Get an energy schedule"])
        UC11(["UC-11 Ask the assistant"])
        UC12(["UC-12 Train the federated model"])
        UC13(["UC-13 Run an experiment"])
    end

    Node --- UC01
    UC01 -. include .-> UC02
    Attacker --- UC06
    UC06 -. include .-> UC02
    UC07 -. extend .-> UC02
    UC07 -. include .-> UC08
    User --- UC04
    User --- UC05
    User --- UC08
    User --- UC09
    User --- UC10
    User --- UC11
    User --- UC12
    User --- UC13
    UC04 -. include .-> UC03
    UC08 -. include .-> UC03
    UC11 -. include .-> UC03
    UC09 --- Meteo
    UC11 --- Gemini
```

`include`: the use case always runs the other one. `extend`: the use case adds to the other one only when its
condition holds (UC-07 runs only when the trust state changes). UC-07 includes UC-08 only for the key-rotation step.
Mermaid has no UML use-case diagram, so actors are boxes and use cases are rounded nodes inside the system boundary.

### 6.3 Use cases

Each use case lists its main flow, its alternative flows and the requirements it exercises.

**UC-01 Send a signed reading.** Actor: Device node.
1. The node measures voltage, current and temperature of its panel.
2. It builds a message v1 (C1) with its `site_id`, sequence number and timestamp and signs it with its own key.
3. It publishes the message over MQTT with mutual TLS to its own topic; UC-02 follows.

Alternatives: (a) the node restarts: it continues under the sequence and timestamp rules of the message spec;
(b) a sensor is unplugged: the reading is reported as missing, never as zero or as its last value (NFR-SEC-16);
message format v1 has no missing-value field yet, so the rule is still to be written into C1 (P0.3, P1.8). Requirements: FR-DEV-01–03, FR-BRK-01–02, NFR-SEC-02, NFR-POR-02.

**UC-02 Verify and diagnose a reading.** Actor: none (triggered by UC-01).
1. The verifier checks signature, sequence and timestamp and stores the accepted reading.
2. The twin predicts the output, the residual goes into CUSUM, the reference witness checks the reading.
3. The trust score updates the node's trust state.
4. If the node is trusted and an anomaly is present, the classifier names the cause with a conformal set and SHAP
   values, or UNKNOWN.

Alternatives: (a) the check fails: the reading is rejected and logged with its cause, and the flow stops; (b) the
trust state changes: UC-07 runs. Requirements: FR-VER-01–06, FR-TWN-01–02, FR-REF-01–04, FR-TRS-01–02, FR-DIA-01–03,
FR-UNC-01–02, FR-XAI-01, NFR-DAT-01.

**UC-03 Log in.** Actor: User.
1. The user enters their credentials; the API checks them and returns a session with the user's rights.

Alternatives: (a) wrong credentials: access refused; (b) an action outside the user's rights: refused.
Requirements: FR-API-02.

**UC-04 Monitor the plant.** Actor: User.
1. The user opens the dashboard and picks a site.
2. The dashboard shows live readings, the trust state of each node, the latest diagnosis, pending decisions and
   approvals, and the live view of the boards.

Alternatives: (a) a node is isolated: its view says so and shows twin estimates instead of readings.
Requirements: FR-API-01, FR-API-03–04, FR-RSP-02, NFR-PRF-03, NFR-USE-01.

**UC-05 Inspect a diagnosis and its evidence.** Actor: User.
1. The user opens a diagnosis.
2. The evidence card shows the cause or UNKNOWN, the conformal set, the SHAP values, and what the twin, the
   reference and the signatures said.

Alternatives: (a) UNKNOWN: the card shows the set of possible causes instead of one. Requirements: FR-XAI-01–03,
FR-UNC-01–02, NFR-USE-01.

**UC-06 Attack the system.** Actor: Attacker (misuse case).
1. The attacker sends forged, tampered, replayed, delayed or flooding traffic, injects commands or retained
   messages, eavesdrops, shifts a device clock, or forges readings with a stolen key.
2. The system rejects what fails the cryptographic checks (UC-02 a) and lowers trust where the physics or the
   reference disagree (UC-02 b).

Alternatives: (a) a forgery consistent with the physics on every path goes undetected: measured and reported as a
limit (E-08). Requirements: FR-ATK-01–02, FR-BRK-01–05, FR-VER-01–05, FR-REF-02, FR-TRS-01, NFR-SEC-04–06.

**UC-07 Respond to an attack.** Actor: none (extends UC-02 when the trust state changes).
1. Suspect: the node's readings are down-weighted.
2. Isolated: its topic is blocked and the system continues on twin estimates; no decision uses its data.
3. Trust returns: the node is recovered automatically.
4. If a key may be compromised, the system proposes a key rotation and waits for UC-08.

Requirements: FR-RSP-01–04, FR-TWN-03, FR-TRS-02–03.

**UC-08 Approve a key rotation.** Actor: User with the approval right.
1. The user sees the proposed rotation with its reason and approves or declines it.
2. On approval the rotation is carried out; on decline nothing changes.

Requirements: FR-RSP-04, FR-API-02.

**UC-09 Get a cleaning recommendation.** Actors: User, Open-Meteo.
1. From trusted data, the system estimates the soiling rate and the days until cleaning pays off.
2. It weighs the lost EGP against the cleaning cost and water, using the dust-storm forecast, and recommends a day.
3. The user sees the recommendation with its price in EGP and litres.

Alternatives: (a) the drop comes from an attack or untrusted data: no cleaning is recommended and the reason is
shown; (b) a dust storm is forecast: the recommendation takes it into account (for example, waits until after
the storm). Requirements: FR-PFD-01–03,
FR-CLN-01–03, FR-TRS-03, NFR-USE-01.

**UC-10 Get an energy schedule.** Actor: User.
1. From trusted forecasts and the battery and load model, the system schedules battery and load use.
2. The user sees the schedule and its cost.

Alternatives: (a) the forecast rests on untrusted data: the decision is rejected and the reason is shown.
Requirements: FR-ENG-01–02, FR-TRS-03.

**UC-11 Ask the assistant.** Actors: User, Gemini.
1. The user picks a default question or types a free one.
2. A default question is answered offline from the data; a free one is sent to Gemini with the numbers-only
   snapshot.
3. The answer is shown; nothing is changed.

Alternatives: (a) Gemini is unreachable or no key is set: default questions still work; (b) the question, or text
in the data, asks the assistant to act: it does not. Requirements: FR-AST-01–04, NFR-SEC-07.

**UC-12 Train the federated model.** Actor: User.
1. The user starts a training round; each site trains on its own feature windows.
2. Only model updates leave the sites; the server aggregates them (FedAvg, median or trust-weighted).

Alternatives: (a) a site sends poisoned updates: its influence is limited by the aggregation. Requirements:
FR-FED-01–03.

**UC-13 Run an experiment.** Actor: User.
1. The user picks a seeded config (C14) and runs it, on the Python devices or through the emulated firmware.
2. The runner drives the simulator and, if the config has attacks, the attacker client against the local broker.
3. Labels are joined with the detector output only at evaluation; the results are written with the config, seed
   and commit.

Alternatives: (a) the config targets a host that is not allowed, or the kill switch fires: the run stops and is
logged. Requirements: NFR-REP-01–04, NFR-DAT-01, NFR-SEC-04–06, FR-VHW-02.

## 7. Traceability

Plan §2 feature → requirements → component → contracts → metrics → experiments. The component is the feature's
§3 component ([`architecture.md`](../architecture.md)); the contracts (C1–C17, listed in
[`plan-tasks.md`](../plan-tasks.md#cross-track-contracts)) are the ones the feature's code owns or uses, and every contract serves at
least one feature. The metric of each single requirement is in its row in §4 and §5; metric definitions are in
[`experiments.md`](../experiments.md#metrics).

### 7.1 Features

| Feature | Requirements | Component | Contracts | Main metrics | Experiments |
|---|---|---|---|---|---|
| F-01 Plant simulator | FR-SIM-01–05 | Plant simulator (`trusttwin.simulator`) | C3, C5, C14 | Faults as configured; labels kept apart; twin error on clean days | E-01–E-04, E-16, E-23, E-25 |
| F-02 Devices | FR-DEV-01–03 | device-main, device-reference (`trusttwin.devices`, `hardware/`) | C1, C2, C3, C16 | Key separation; clean messages verify; HIL vs Python difference | E-19, E-23 |
| F-03 Broker | FR-BRK-01–05 | Mosquitto broker (`broker/`) | C2, C16 | Refused connections; unauthorised operations; injected commands; clean-message loss under DoS | E-05, E-09–E-11, E-23 |
| F-04 Verifier + quarantine | FR-VER-01–06 | Verifier, quarantine log (`trusttwin.gateway`) | C1, C2, C4 | Attack detection rate; false-rejection rate; reject-cause accuracy | E-05–E-12, E-23 |
| F-05 Digital twin + CUSUM | FR-TWN-01–03 | Digital twin, CUSUM (`trusttwin.gateway`) | C3, C6 | Twin NRMSE; CUSUM detection delay; false alarms per clean day | E-01, E-14, E-25 |
| F-06 Reference witness | FR-REF-01–04 | Reference witness (`trusttwin.gateway`) | C6 | Forgery miss rate; F1 on shading | E-02, E-04, E-08, E-23 |
| F-07 AI diagnosis | FR-DIA-01–03 | Classifier (`trusttwin.gateway`) | C6, C7, C8 | F1 per cause (A–E) | E-01–E-04, E-23 |
| F-08 Trust score | FR-TRS-01–03 | Trust score + gate (`trusttwin.gateway`) | C6, C9 | Attack detection rate; time to isolation; decisions on untrusted data | E-05–E-12, E-14–E-16, E-23 |
| F-09 Attacker client | FR-ATK-01–03 | Attacker client (`trusttwin.attacker`) | C1, C2, C14, C16 | Every attack runs from its config; complete run logs | E-05–E-12, E-20, E-23 |
| F-10 API + dashboard | FR-API-01–04 | API (`trusttwin.api`), frontend (`web/`) | C4, C12 | API contract tests; wrong-role actions; views present | E-23 |
| F-11 Virtual hardware | FR-VHW-01–04 | Firmware, bridge (`hardware/`) | C1, C16, C17 | Test vector in emulation; HIL vs Python difference; sim-vs-real error | E-19, E-21–E-23 |
| F-12 Predictive fault detection | FR-PFD-01–03 | Soiling forecast (`trusttwin.gateway`) | C6, C11 | Soiling-rate error; days-to-clean error; cleanings under attack | E-15, E-24 |
| F-13 Explainable AI | FR-XAI-01–03 | Classifier, frontend | C8 | SHAP on every diagnosis; complete evidence card; SHAP agreement | E-23, E-26 |
| F-14 Uncertainty-aware diagnosis | FR-UNC-01–02 | Classifier (`trusttwin.gateway`) | C8 | Conformal coverage (≥ 90 %); UNKNOWN rate | E-13 |
| F-15 Federated learning | FR-FED-01–03 | Federated learning (`trusttwin.federated`) | C7, C9, C15 | Federated F1 per method; F1 drop under poisoning; no raw data in updates | E-17, E-23 |
| F-16 Autonomous cyber response | FR-RSP-01–04 | Autonomous response (`trusttwin.gateway`) | C9, C10 | Time to isolation and recovery; correct-action rate; no rotation without approval | E-14, E-23 |
| F-17 Intelligent cleaning optimization | FR-CLN-01–03 | Decisions: cleaning (`trusttwin.gateway`) | C9, C11 | EGP recovered; litres saved; cleanings under attack | E-15 |
| F-18 Smart energy management | FR-ENG-01–02 | Decisions: energy scheduler (`trusttwin.gateway`) | C9 | Energy cost; unserved load; rejected bad decisions | E-16 |
| F-19 Assistant | FR-AST-01–04 | Assistant (`trusttwin.api`), chat panel (`web/`) | C12, C13 | Assistant accuracy; injection success rate; nothing secret in the snapshot | E-18, E-23 |

### 7.2 Non-functional requirements

| Category | Requirements | Main metrics | Experiments |
|---|---|---|---|
| Security | NFR-SEC-01–34 | Secrets found; messages above the rate cap; runs against hosts not allowed; the threat model's checks (takeovers, untrusted text rendered, trust lowered by someone else's rejects…) | E-04, E-05, E-07–E-12, E-14, E-15, E-17, E-18, E-20, E-23 |
| Reproducibility (supports F-20, the experiment runner) | NFR-REP-01–05 | Identical reruns; tables reproduced from a clean clone | E-23 |
| Data and labels | NFR-DAT-01–04 | Label reads in the gateway; days in both train and test | E-23 |
| Performance and timing | NFR-PRF-01–03 | Processing time per reading; backlog growth; speed-up; publish-to-browser time | E-25 |
| Usability | NFR-USE-01–02 | Decisions shown without evidence or price; one-command start | E-23 |
| Portability | NFR-POR-01–03 | CI and Windows runs; direct clock or hardware reads; gateway changes for the swap | E-19, E-21, E-23 |
| Maintainability | NFR-MNT-01–03 | PRs merged with red CI; contract changes without a record | E-23 |
| Safety | NFR-SAF-01–02 | Power-ups without a recorded review | E-23 |

### 7.3 Coverage

Checked when this version was written: 19 features of plan §2, each with functional requirements; 123 requirements
(67 functional, 56 non-functional), each with a verification method, a metric and an experiment that exists in
[`experiments.md`](../experiments.md); all 26 experiments answer at least one requirement. Each feature names its component and
the contracts it owns or uses, and all 17 contracts serve at least one feature. When a requirement or an
experiment changes, update its row and this table in the same PR. `tests/test_srs_traceability.py` checks all of
this in CI, so keep the table layout when editing.
