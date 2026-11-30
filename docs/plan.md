# Plan of record — Trust-Aware Digital Twin for Solar

Software-first plan by stage, updated with prior-work context and a curated set of new features.
Updated 29 Nov 2026 · 7 seats, 5 stages plus an optional one · Build the full project as software with
simulated hardware, then add the real hardware.

> This is a Markdown transcription of [`references/plan-of-record-2026-11-29.pdf`](references/plan-of-record-2026-11-29.pdf).
> **This file is the plan of record.** Changes go through a pull request and, if they change scope, an entry in
> [`decisions/`](decisions/).

Legend: **COMMIT** = small enough to do in the stage · **STRETCH** = only once the stage's gate work is done ·
**(NEW)** = added in the 29 Nov 2026 update.

---

## 0. Prior work, and what we add

**One-line claim:** a low-cost, trust-aware digital twin for small solar systems that tells dust, shading,
electrical and sensor faults apart from cyberattacks, by checking each reading against cryptography, physics and
an independent reference panel, and turns only trusted diagnoses into cleaning decisions priced in EGP.

### What already exists

Checked with a web search on 28–29 Nov 2026, not a full literature review. Every building block is standard or
already published; we do not claim any single piece as new.

| Existing field | What it does / assumes | Where it stops |
|---|---|---|
| PV fault diagnosis (digital twins, ML, GPVS-Faults) | Flags dust, shading, electrical and sensor faults from a physics twin or a classifier. | Assumes sensor data is honest: a forged reading is read as a normal fault. |
| PV cybersecurity (false-data-injection detection) | Detects tampered telemetry at the inverter or grid level. | Treats dust and shading as noise, not as a rival explanation for the same drop. |
| Soiling stations (clean vs. dirty reference cell) | Uses a kept-clean panel to measure dust loss. | Used only to measure dust, never as a security check. |
| Cleaning scheduling (cost models) | Cleans only when the loss is worth the cost. | Assumes the loss estimate itself is trustworthy. |
| IoT security (signed messages, TLS, trust scores) | Trust from cryptography and network behaviour. | Never checks the reading against physical reality (the sun, the reference panel). |

Closest published work: **EPICTWIN** (microgrid cyber-range twin; no signing, no trust score, no second physical
channel), **Jain et al.'s PV digital twin** (residual-based diagnosis; assumes honest data), a **digital-twin FDIA
detector for smart grids** (grid-scale), the **Photo-Set** and **GSBP-CP** datasets (simulated-only or without a
reference panel), and **ANCHOR-Grid** (grid frequency as a physical trust anchor, the same idea at a different
scale). None combine signed telemetry, a physics twin, a second physical panel and an attack-aware cleaning
decision in one small, low-cost node. More in [`references/similar-projects.pdf`](references/similar-projects.pdf).

### Core contribution

- **Reference panel as a security witness.** The 10 W clean panel checks soiling and also catches forged readings
  that disagree with real sunlight.
- **A hybrid trust score.** One score per node from signature checks, the twin residual and the reference panel.
- **Attack-aware cleaning.** No cleaning order (and no robot run) when the drop is caused by an attack, not dust.
- **The A-to-E ablation ladder.** Thresholds only, AI only, twin only, twin + AI, and the full system with the
  reference panel, measured on the same faults and attacks.

### Additions in this update

- **COMMIT** Split-key reference panel: own device ID, key and topic scope from Stage 1 (two boards in Stage 5).
- **COMMIT** MQTT broker attacks (retained-message injection, wildcard eavesdropping) and an ACL audit script.
- **COMMIT** Clock-shift attack on the replay-protection window, alongside the 5 s vs 30 s test.
- **COMMIT** Detector-aware stealthy attacker drifting just under the CUSUM threshold; hidden EGP loss reported.
- **STRETCH** Third irradiance witness: clear-sky model cross-checked against the BH1750 light sensor.
- **STRETCH** Hash-chained quarantine log.
- **STRETCH** Counterfactual replay through a shadow twin to separate cyber from physical causes.
- **COMMIT** Litres of water saved, next to the EGP figure.
- **COMMIT** Delay a cleaning order when a dust storm is forecast (free weather API).

Further ideas are kept for Stage 6 or later (section 6).

## 1. Already decided

1. **Approach:** full project as software first, hardware simulated, real hardware at the end.
2. **Panels:** one 100 W main panel and one 10 W reference panel.
3. **Gateway:** a team laptop for now. No Raspberry Pi yet.
4. **Dates and prices:** real calendar deadlines; unit prices left out on purpose.
5. **Cleaning robot:** optional.
6. **Repo and documentation:** handled by Ammar. Not a team role.
7. **Roles:** seven seats. Each stage, each student holds one seat; every seat has one cybersecurity task and one
   IoT/AI task. Students switch seats between stages.
8. **Sources:** the original presentation, the first PDF plan, a friend's Word roadmap and the later
   feature-comparison analysis. None is binding by itself; this document is the plan of record.

## 2. What gets built

1. **Plant simulator:** 100 W and 10 W panels, weather, battery and load, with injected faults and separate labels.
2. **Virtual devices:** simulated sensors, signing, buffering, publishing over MQTT, one for the main panel and
   **(NEW)** a second one with its own identity and key for the reference panel.
3. **Broker:** Mosquitto with TLS and per-topic ACLs, on a laptop, **(NEW)** with an ACL audit script.
4. **Gateway:** Verifier and quarantine, digital twin, CUSUM, AI diagnosis, trust score, **(NEW)** a clear-sky
   cross-check and a hash-chained log.
5. **Dashboard:** status, evidence, cause with confidence, loss in EGP, **(NEW)** litres of water saved and a
   dust-storm-aware cleaning delay.
6. **Attacker client and experiment runner** for experiments and systems A to E, **(NEW)** extended with the
   clock-shift and MQTT broker attacks.

## 3. Working rules

- Each feature on its own branch, merged into `dev` by pull request once CI is green; reviews are optional
  (decision 0005).
- Labels never sit in files a detector reads. Every experiment has a fixed seed and a saved config.
- Attacks run only on an isolated network, with a rate cap, a kill switch and one student supervising, including
  the clock-shift, MQTT and stealthy-drift attacks.
- Hardware, sensors and key access sit behind interfaces so real parts replace simulated ones without changing the
  pipeline.

> **Electrical safety, for the hardware stage.** Earlier documents describe running the reference panel at short
> circuit and a 10 Ω load. This plan does not confirm that is safe. Before any wiring, check every part against the
> panel datasheet V<sub>oc</sub> and I<sub>sc</sub>, fuse the circuit, never connect the battery directly, and have an
> instructor or qualified person review the wiring and supervise the first power-up. See [`safety.md`](safety.md).

## 4. Seats and rotation

A seat is a set of tasks, not a person. See [`seats-and-rotation.md`](seats-and-rotation.md) for the rotation table.

| Seat | Area |
|---|---|
| 1 | Message format and CUSUM |
| 2 | Verifier and digital twin |
| 3 | Broker security and virtual devices |
| 4 | Attacker and plant simulator |
| 5 | Trust response and cause classifier |
| 6 | Security evaluation and dashboard |
| 7 | Keys and AI baseline |

**Rotation:** in Stage 1 student N takes seat N; each next stage everyone moves one seat up (student 7 wraps to
seat 1), so nobody repeats a seat in Stages 1–5. Any order works if each seat has exactly one student per stage.
**Handover:** the outgoing holder writes a short note for the next holder: what works, how to run its tests, what
is unfinished. **Keep or change:** staying on a seat for a second stage is fine as long as no seat is double-held.

---

## Stage 1 — Contracts and walking skeleton

**Deadline:** end of Week 2 — **12 December 2026**

**Goal:** message format, KeyProvider, sensor and clock interfaces. One thin end-to-end path in software: plant
simulator, virtual devices, MQTT, Verifier, twin, dashboard.

**Gate 1:** a clean simulated day goes from plant simulator to dashboard through a signed message, and a README
lets every student run it.

This stage is the tightest on the calendar; the baseline tasks are the priority. Only one addition is folded in now.

| Seat | Cybersecurity task | IoT / AI task |
|---|---|---|
| 1 Message format and CUSUM | Write the message spec (topic, fields, canonical string order, HMAC-SHA256, sequence number, timestamp rule) and a shared signing library with unit tests. | Write the CUSUM function on a mock residual series, with unit tests. |
| 2 Verifier and digital twin | Build the Verifier with one unit test per reject case: bad signature, replay, stale timestamp, gap, duplicate. | Build the pvlib twin for the 100 W panel and validate it on one clean simulated day. |
| 3 Broker security and virtual devices | Run a plain Mosquitto broker on the laptop with a publisher and subscriber test. | Build the virtual ESP32 publishing mock readings, with sensor and clock behind small interfaces. |
| 4 Attacker and plant simulator | Build the attacker client skeleton: seeded config, hard rate cap, kill switch, every run logged. | Build the plant simulator for a clean day (100 W main, 10 W reference); labels in a separate file. |
| 5 Trust response and cause classifier | Define the trust score interface and the three states: normal, suspect, isolated (stub only). | List the features per time window and write a rule-only diagnosis for the clear cases. |
| 6 Security evaluation and dashboard | Draft the threat model: assets, attackers, the attack list. | Create the SQLite schema and a dashboard running on mock data. |
| 7 Keys and AI baseline | Write the KeyProvider interface with a development-only key, kept out of Git and logs. **(NEW) COMMIT** Issue one key per device identity from day one: the reference panel gets its own KeyProvider instance, never the main panel's. | Download the GPVS-Faults dataset and build the labels table. |

## Stage 2 — Detection layers

**Deadline:** end of Week 4.5 — **30 December 2026**

**Goal:** TLS and ACLs on the broker, quarantine log, reference-panel channel, CUSUM, dust, shading and
series-resistance scenarios, the three base attacks.

**Gate 2:** every base attack is rejected and logged with the right cause, clean traffic passes, CUSUM raises an
alarm on simulated dust and not on clean days.

| Seat | Cybersecurity task | IoT / AI task |
|---|---|---|
| 1 | Freeze message format v1 and make every other seat's code use it. | Run CUSUM on simulated dust: alarm on dust, no alarm on clean days. Show loss in EGP on the dashboard. |
| 2 | Add the quarantine log and map outcomes to INTEGRITY_VIOLATION or COMM_FAULT. **(NEW) STRETCH** Hash-chain the log entries. | Add the reference-panel channel to the twin, normalised by each panel's rated I<sub>sc</sub>. **(NEW) STRETCH** Cross-check the reference panel's I<sub>sc</sub> against a clear-sky irradiance estimate as a third witness. |
| 3 | TLS with a self-signed CA, one certificate per virtual device, per-topic ACLs. **(NEW) COMMIT** Reference panel gets its own certificate and topic scope; add an ACL audit script checking live ACLs against the written policy. | Link-drop buffering and in-order resend on the virtual device. **(NEW) COMMIT** Two broker attack scenarios: a retained stale-reading message that survives a restart, and a wildcard subscription reading another device's topic. |
| 4 | Implement the three base attacks: no credentials, tampered value, replay. | Add dust, shading and series-resistance scenarios with stored labels. |
| 5 | Compute the trust score on the simulated base attacks. | Extract window features from Verifier and twin outputs. |
| 6 | Measure detection rate and false-positive rate on the base attacks. | Show quarantine log, residual and status live on the dashboard. **(NEW) COMMIT** Show which panel (main/reference) each piece of evidence came from. |
| 7 | Write and test a key rotation procedure, for the main and reference keys separately. | Train Isolation Forest on healthy data only and report the result on the dataset. |

## Stage 3 — AI and trust

**Deadline:** end of Week 7.5 — **20 January 2027**

**Goal:** Isolation Forest, forecast baseline, Random Forest and XGBoost with UNKNOWN, trust score and response,
advanced attacks (valid-key forgery with slow drift, capped DoS, command injection).

**Gate 3:** the classifier reports cause and confidence on held-out days, and the trust response triggers on the
forgery scenarios the physics and the reference panel can contradict. A forgery consistent with the physics on
every path may go undetected: it is tested, and the miss rate is recorded as a limit, not promised away.

| Seat | Cybersecurity task | IoT / AI task |
|---|---|---|
| 1 | Test the timestamp window as a parameter: 5 s against 30 s. **(NEW) COMMIT** Clock-shift scenario: shift the device clock a few seconds and check whether a replay slips inside the window. Report both together. | Tune CUSUM against the slow-drift scenario. **(NEW) STRETCH** Randomise the CUSUM threshold slightly between runs. |
| 2 | Add the trust gate: suspicious data is down-weighted in the twin. | Physics consistency check of V, I and P. **(NEW) STRETCH** Counterfactual replay through a shadow twin when the residual jumps. |
| 3 | Test mutual TLS against the attacker with no credentials. | Add stuck-sensor and biased-sensor faults to the virtual device. |
| 4 | Add delay, burst and command-injection (simulated relay) scenarios. **(NEW) COMMIT** Make the slow-drift attacker detector-aware: drift just under the current CUSUM threshold. | Seeded scenario configs for every fault type, including the detector-aware drift. |
| 5 | Implement the trust response: continue on predicted values, raise an alert, isolate the node if it persists. | Train Random Forest and XGBoost with an UNKNOWN class; split by day, never by random row. |
| 6 | Build the ablation harness: the system with and without AI. | Build the experiment runner for systems A to E on the same data. |
| 7 | Design and run the valid-key forgery and slow-drift scenarios against all layers. **(NEW) COMMIT** Run under single-key compromise (main only) and full compromise (both keys); report the two miss rates separately. | Build the ARX or XGBoost forecast baseline. |

## Stage 4 — Experiments and report

**Deadline:** end of Week 10 — **6 February 2027**

**Goal:** the experiments in simulation, systems A to E on the same data, security and diagnosis metrics, ablation
without AI, report with a limits section.

**Gate 4:** A-to-E tables are complete, every number comes from a script in `experiments/`, and the full demo runs
from a clean checkout. **This is the finished software prototype.**

| Seat | Cybersecurity task | IoT / AI task |
|---|---|---|
| 1 | Write up the timestamp-window result and final value, including the clock-shift test. | Cleaning-rule experiment: EGP recovered vs fixed-interval cleaning. **(NEW) COMMIT** Litres-of-water-saved figure; delay an approved cleaning order when a weather API flags an incoming dust storm. |
| 2 | Measure the false-rejection rate on clean traffic. | Run twin-only (system C) on all scenarios. |
| 3 | Measure broker behaviour under capped DoS. | Measure data loss and resend delay when the link drops. |
| 4 | Run the attack configs for experiments 5 to 10. **(NEW) COMMIT** Also #11 MQTT retained-message/wildcard and #12 clock-shift replay. | Run the physical fault configs for experiments 1 to 4. |
| 5 | Measure trust-response time to isolation. | Report F1 per cause and the UNKNOWN rate. |
| 6 | Security metrics tables and the limits section, split by single-key vs full-key compromise. **(NEW) COMMIT** Extend the table from 10 to 12 scenarios. | Result tables for all scenarios from scripts in `experiments/`. |
| 7 | Record the valid-key forgery miss rate as a limit (single-key and full-compromise, separately). | Systems B and D results; decide on GRU or LSTM against the agreed margin. |

The 12 experiments and systems A–E: see [`experiments.md`](experiments.md).

## Stage 5 — Hardware integration

**Deadline:** end of Week 14 — **estimated 6 March 2027**; confirm once Stage 4 dates firm up.

**Shared prerequisite for every seat:** an instructor or qualified person reviews the wiring and supervises the
first power-up. No hardware task starts before that.

**Goal:** safety review, confirm sensors against the real panel datasheets, ESP32 firmware behind the same
interfaces, key moved to eFuse, wiring, calibrate the twin on clean real days, rerun a subset of experiments on
hardware.

**Gate 5:** signed real readings reach the same Verifier, and the twin residual on clean real days is within a
measured noise band.

| Seat | Cybersecurity task | IoT / AI task |
|---|---|---|
| 1 | Test message format v1 and the timestamp window with real ESP32 clocks (NTP); widen the window only if the measured clock error needs it. | Check INA226 range and shunt against the real 100 W panel datasheet (V<sub>oc</sub>, I<sub>sc</sub>). |
| 2 | Run the Verifier on real signed readings from both boards. | Calibrate the twin on clean real days, using both panels' readings. |
| 3 | Signing and TLS in the ESP32 firmware behind the same interfaces. **(NEW) COMMIT** Two boards, not one: the reference panel gets its own ESP32 and certificate. | ESP32 sensor and clock drivers replacing the virtual ones, for both boards. |
| 4 | Rerun a subset of attacks on hardware, isolated network only, including clock-shift and MQTT attacks. | Replace placeholder plant parameters with the real 100 W and 10 W datasheet values. |
| 5 | Retune trust thresholds on real data. | Recalibrate the classifier on real data. |
| 6 | Rerun the security metrics subset on hardware. | Dashboard on real readings from both boards. |
| 7 | Move the key to eFuse, first on a spare board. **(NEW) COMMIT** Burn a separate key into each board's eFuse. | Rerun the anomaly baseline on real clean data. |

## Stage 6 — Optional, only if time allows

Cleaning robot, secure boot and signed OTA, secure element, VPN and network separation, LoRa or 4G. None are required.

**Done when (every stage):** the gate is passed with evidence (test output or a recorded run) and the handover
notes are written.

---

## 5. Recommendations

- **R1 — Current sensor: INA226.** 16-bit, 0.1 % max gain error, bus voltage up to 36 V (vs INA219's 12-bit,
  0.3–0.5 %, 26 V). Behind an interface; confirm against the panel datasheet at Stage 5.
- **R2 — Key storage:** development key now, ESP32-S3 eFuse later (HMAC peripheral), separately for each board.
  eFuse burning is permanent: try a spare board first.
- **R3 — Security features in the software stage:** HMAC, sequence numbers, timestamps, quarantine, mutual TLS,
  per-topic ACLs, trust score and the MQTT/clock attacks stay in Stages 1–4. Secure boot and signed OTA stay in Stage 6.
- **R4 — AI order:** physics first (twin residual, CUSUM), then Isolation Forest, an ARX or XGBoost forecast, then
  Random Forest/XGBoost for the cause with UNKNOWN. GRU/LSTM only if it beats the baseline by a preset margin.
  Report the result even if AI adds nothing.
- **R5 — Timestamp window:** configurable, default 5 s. Test 5 s, 30 s and the clock-shift scenario. Real Wi-Fi and
  NTP may need a wider window at Stage 5.
- **R6 — 10 W reference next to 100 W main:** compare through each panel's own I<sub>sc</sub> and coefficients, not
  raw power; normalise the main/reference ratio by rated I<sub>sc</sub>. Needs both datasheets; placeholders until then.
- **R7 — Why only these additions:** each reuses a part already on the list (BH1750, two ESP32 boards, a free weather
  API) or is pure software. None needs a new stage, seat or deadline.

## 6. Ideas kept for later (not on the critical path)

Revisit after Gate 4 or Gate 5. Details in [`references/ideas-to-add.pdf`](references/ideas-to-add.pdf).

- Conformal prediction bands on the residual instead of a hand-tuned CUSUM threshold.
- A Bayesian/Beta trust score with memory that decays over clean days.
- Cost-aware isolation: expected EGP loss vs the cost of a false isolation.
- A predictive cleaning policy using soiling rate and tariff.
- A reference-panel health check: dusty reference panel vs an attack on it.
- Twin-poisoning defense: calibrate only on trust-cleared windows, with a held-out clean period.
- Remote attestation: the ESP32-S3 proves its firmware hash and key before its first reading is accepted.
- A two-site federated twin, testing whether poisoning spreads.
- An attention-guided, physics-embedded Neural ODE classifier.
- An LLM operator layer with a hard gate, read-only by default.

## Sources

- TI INA226 datasheet: ti.com/lit/ds/symlink/ina226.pdf
- TI INA219 datasheet: ti.com/lit/ds/symlink/ina219.pdf
- Espressif ESP-IDF HMAC peripheral, ESP32-S3: docs.espressif.com
- Open-Meteo free weather/clear-sky API: open-meteo.com

## Still open

- Whether the supervisor requires particular models, experiments or security features.
- Datasheets of the 100 W and 10 W panels (V<sub>oc</sub>, I<sub>sc</sub>, P<sub>max</sub>, coefficients).
- Whether a battery and load are part of the real prototype, and their voltage.
- Hardware safety: instructor or qualified person reviews the wiring and supervises the first power-up.
- Confirming the Stage 5 date once Stage 4 is finished.
