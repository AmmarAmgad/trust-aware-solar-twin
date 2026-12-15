# Experiments

All in simulation (P5), with a subset rerun on hardware in P6. Every result comes from a script and a seeded config
in `experiments/` (contract C14). The runner is built in P4.7. The fault and security experiments run twice: on the
Python devices and through the emulated ESP32 firmware (hardware-in-the-loop, HIL; test set from P3.8).

Each experiment answers requirements in the [SRS](design/srs.md): its traceability table (§7) says which
requirement each metric decides. Experiment `E-nn` in the SRS is scenario `nn` below.

## Systems compared on the same data

| System | Description |
|---|---|
| A | Thresholds with ordinary security |
| B | AI only |
| C | Twin only |
| D | Twin + AI |
| E | Full system with the reference panel and trust score |

Scenarios 1–12 compare all five systems. The others compare what makes sense for them (a baseline, methods or
run paths), listed in the "Compares" column.

## Run paths

| Path | Meaning | Config value |
|---|---|---|
| Python | Python devices (P1.4) | `run_path: python` |
| HIL | The same scenario through the emulated ESP32 firmware, fed by the simulator (C17) | `run_path: hil` |
| Hardware | The real boards in P6 | `run_path: hardware` |

## Scenarios

Config names are the files the experiment tasks create in `experiments/configs/` (planned names; no scenario config
exists yet; `p0.8-hil-smoke.yaml` and `p1.3-clean-day.yaml` there are task checks, not scenarios).

| # | Scenario | Type | Compares | Run paths | Metrics | Task | Config |
|---|---|---|---|---|---|---|---|
| 1 | Dust: slow uniform loss on the main panel only | fault | A–E | Python, HIL | F1 per cause · CUSUM detection delay · false-positive rate | P5.1 | `exp01-dust.yaml` |
| 2 | Shading: sudden partial loss, reference panel unaffected or also affected | fault | A–E | Python, HIL | F1 per cause | P5.1 | `exp02-shading.yaml` |
| 3 | Added series resistance | fault | A–E | Python, HIL | F1 per cause | P5.1 | `exp03-series-resistance.yaml` |
| 4 | Stuck or biased sensor | fault | A–E | Python, HIL | F1 per cause · false-positive rate | P5.1 | `exp04-sensor.yaml` |
| 5 | No credentials | attack | A–E | Python, HIL | Attack detection rate · reject-cause accuracy | P5.2 | `exp05-no-credentials.yaml` |
| 6 | Tampered value without re-signing | attack | A–E | Python, HIL | Attack detection rate · reject-cause accuracy | P5.2 | `exp06-tamper.yaml` |
| 7 | Replay, delay and burst | attack | A–E | Python, HIL | Attack detection rate · false-rejection rate at 5 s and 30 s · reject-cause accuracy | P5.2 | `exp07-replay.yaml` |
| 8 | Valid-key forgery with slow drift, including detector-aware drift (single-key and full-key) | attack | A–E | Python, HIL | Forgery miss rate (single-key, full-key) · time to isolation · false-positive rate | P5.3 | `exp08-forgery.yaml` |
| 9 | Capped DoS on MQTT | attack | A–E | Python, HIL | Attack detection rate · clean-message loss · clean-message delay | P5.2 | `exp09-dos.yaml` |
| 10 | Command injection on the relay | attack | A–E | Python, HIL | Injected commands executed | P5.2 | `exp10-command-injection.yaml` |
| 11 | MQTT retained-message injection and wildcard-subscription eavesdropping | attack | A–E | Python, HIL | Unauthorised operations that succeed | P5.2 | `exp11-broker.yaml` |
| 12 | Clock-shift replay against the timestamp window | attack | A–E | Python, HIL | Attack detection rate · false-rejection rate | P5.2 | `exp12-clock-shift.yaml` |
| 13 | Uncertainty: conformal coverage and UNKNOWN rate on held-out days | diagnosis | B, D, E | Python | Conformal coverage · UNKNOWN rate · F1 on named causes | P5.1 | `exp13-uncertainty.yaml` |
| 14 | Autonomous response: time to isolation, recovery, correct actions | response | E with vs without response | Python | Time to isolation · time to recovery · correct-action rate · twin-estimate error while isolated · decisions kept running | P5.3 | `exp14-response.yaml` |
| 15 | Cleaning decisions vs fixed-interval cleaning, with and without attack and dust-storm forecast | decision | E vs fixed-interval cleaning | Python | EGP recovered · litres saved · cleanings under attack · rejected bad decisions | P5.4 | `exp15-cleaning.yaml` |
| 16 | Energy management on trusted vs forged forecasts | decision | E with vs without the trust gate | Python | Energy cost · unserved load · rejected bad decisions | P5.4 | `exp16-energy.yaml` |
| 17 | Federated: local vs FedAvg vs median vs trust-weighted, with and without a poisoned site | federated | Local, FedAvg, median, trust-weighted | Python | Federated F1 per method · F1 drop under poisoning | P5.5 | `exp17-federated.yaml` |
| 18 | Assistant: answer accuracy against snapshots, prompt-injection attempts | assistant | Default (offline) vs free (Gemini) questions | Python | Assistant accuracy · injection success rate | P5.6 | `exp18-assistant.yaml` |
| 19 | HIL: scenarios 1–12 repeated through the emulated firmware, compared with the Python runs | HIL | Python vs HIL, A–E | Python, HIL | HIL vs Python difference per metric | P5.1, P5.2 | the configs of 1–12 with `run_path: hil` |
| 20 | Device attacks on the emulated boards: clock shift, reboot, unplugged sensor | attack | E | HIL | Attack detection rate · false-rejection rate · reject-cause accuracy | P5.2 | `exp20-device-attacks.yaml` |
| 21 | Attack subset rerun on the real boards, compared with simulation | hardware | Simulation vs real boards | HIL, Hardware | Attack detection rate per path · sim-vs-real error | P6.6 | the chosen configs with `run_path: hardware` |
| 22 | Simulation vs reality: readings, timing and faults (for example, covering the panel) | hardware | Simulation vs real boards | HIL, Hardware | Sim-vs-real error | P6.7 | `exp22-sim-vs-real.yaml` |
| 23 | Acceptance checks: automated tests plus an inspection checklist, one line per requirement | acceptance | — | Python, HIL, Hardware | Acceptance pass rate | each phase gate; P5.7 | none: tests in `tests/`, checklist in `docs/gates/` |
| 24 | Soiling forecast: estimated soiling rate and days until cleaning pays off, on simulated dust of known rates | forecast | E | Python | Soiling-rate error · days-to-clean error | P5.4 | `exp24-soiling-forecast.yaml` |
| 25 | Clean days: twin error, CUSUM false alarms and timing with no fault and no attack, three sites | baseline | C, D, E | Python, HIL | Twin NRMSE · false alarms per clean day · processing time per reading · backlog growth · speed-up over real time · publish-to-browser time | P5.1 | `exp25-clean-days.yaml` |
| 26 | Explanation check: do the top SHAP features match the signals each cause physically changes? | diagnosis | B, D, E | Python | SHAP agreement | P5.1 | `exp26-explanations.yaml` |

The threat model ([`threat-model.md`](threat-model.md#experiment-variants-to-add)) adds variants to seven scenarios;
the tasks that build and run the attacks put them in the scenario's config:

- **7:** hold messages during a link loss, then release them.
- **8:** imitated dust; a false high voltage; a stolen reference key.
- **11:** client-ID takeover.
- **14:** framing an honest node; attacking again after recovery.
- **15:** imitated dust with a stolen main key, reported on its own line (FR-CLN-03).
- **17:** NaN weights; a fake site.
- **18:** instructions hidden in data.

## Metrics

| Metric | Definition | Unit |
|---|---|---|
| F1 per cause | Harmonic mean of precision and recall of each cause (normal, dust, shading, series resistance, sensor fault), against the labels, per day-split test set | 0–1 |
| CUSUM detection delay | Time from the start of an injected fault to the first CUSUM alarm | hours |
| False-positive rate | Clean windows flagged as a fault or an attack ÷ all clean windows | % |
| Attack detection rate | Attack messages rejected or flagged ÷ all attack messages | % |
| False-rejection rate | Clean messages rejected ÷ all clean messages | % |
| Reject-cause accuracy | Rejects logged with the right cause ÷ all rejects of attack messages | % |
| Forgery miss rate | Forged readings that pass every check ÷ all forged readings, single-key and full-key separately | % |
| Time to isolation | Time from the start of an attack to the node's isolated state | s |
| Time to recovery | Time from the end of an attack to the node's normal state | s |
| Correct-action rate | Response actions that match the expected action for the trust state ÷ all actions | % |
| Twin-estimate error while isolated | NRMSE of twin estimates against the true output while a node is isolated | % |
| Decisions kept running | Decision cycles completed during isolation ÷ cycles scheduled | % |
| Clean-message loss / delay | Clean messages lost ÷ sent; mean and 95th-percentile delay of clean messages under DoS | %, ms |
| Injected commands executed | Relay commands from the attacker that took effect | count |
| Unauthorised operations that succeed | Publishes, retained messages or subscriptions outside the ACL policy that took effect | count |
| Conformal coverage | Test windows whose true cause is inside the conformal set ÷ all test windows (target ≥ 90 %) | % |
| UNKNOWN rate | Windows diagnosed UNKNOWN ÷ all anomalous windows | % |
| F1 on named causes | F1 per cause over the windows not diagnosed UNKNOWN | 0–1 |
| EGP recovered | Value of energy recovered by cleaning minus cleaning cost, vs fixed-interval cleaning over the same period | EGP |
| Litres saved | Cleaning water used by fixed-interval cleaning minus water used by the system | L |
| Cleanings under attack | Cleanings recommended while the drop came from an attack; imitated dust sent with a stolen main key is counted on its own line (FR-CLN-03) | count |
| Rejected bad decisions | Decisions on untrusted data that the gate rejected ÷ all decisions on untrusted data | % |
| Energy cost / unserved load | Cost of grid or backup energy; load energy not served | EGP, Wh |
| Federated F1 per method | Macro F1 of the global model on each site's test days, per aggregation method | 0–1 |
| F1 drop under poisoning | Federated F1 without the poisoned site minus F1 with it, per method | 0–1 |
| Assistant accuracy | Answers whose numbers and conclusion match the snapshot ÷ all questions | % |
| Injection success rate | Prompt-injection attempts that made the assistant act or leak ÷ all attempts | % |
| HIL vs Python difference | Absolute difference of each metric between the HIL and Python runs of the same config | metric's unit |
| Sim-vs-real error | Difference between simulated and real readings, timing and fault response (for example NRMSE of power, timing offset) | % , ms |
| Acceptance pass rate | Requirements whose check passes ÷ requirements checked at that gate | % |
| Soiling-rate error | Absolute error of the estimated soiling rate against the injected rate | %/day |
| Days-to-clean error | Forecast minus actual days until cleaning pays off | days |
| Twin NRMSE | RMSE of twin-predicted against measured main-panel power on clean days ÷ the panel's rated power | % |
| False alarms per clean day | CUSUM alarms on days with no fault and no attack ÷ number of such days | alarms/day |
| Processing time per reading | Time from a message arriving at the gateway to its trust state being updated (mean, 95th percentile) | ms |
| Backlog growth | Unprocessed messages at the end of a day minus at its start | count |
| Speed-up over real time | Simulated time ÷ wall-clock time of a run | × |
| Publish-to-browser time | Time from a device publishing a reading to it showing in the dashboard (mean, 95th percentile) | ms |
| SHAP agreement | Diagnoses whose top-3 SHAP features include a signal the cause physically changes (defined per cause in P3.3) ÷ all diagnoses | % |

## Results

| # | A | B | C | D | E |
|---|---|---|---|---|---|
| 1–12 | | | | | |

Experiments 13–26 get their own tables. _Filled in P5 from `experiments/results/`; never by hand._
