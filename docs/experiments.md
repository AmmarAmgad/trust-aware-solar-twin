# Experiments

All in simulation (P5), with a subset rerun on hardware in P6. Every result comes from a script and a seeded config
in `experiments/` (contract C14). The runner is built in P4.7. The fault and security experiments run twice: on the
Python devices and through the emulated ESP32 firmware (hardware-in-the-loop, HIL; test set from P3.8).

## Scenarios

| # | Scenario | Type | Task | Config |
|---|---|---|---|---|
| 1 | Dust: slow uniform loss on the main panel only | fault | P5.1 | |
| 2 | Shading: sudden partial loss, reference panel unaffected or also affected | fault | P5.1 | |
| 3 | Added series resistance | fault | P5.1 | |
| 4 | Stuck or biased sensor | fault | P5.1 | |
| 5 | No credentials | attack | P5.2 | |
| 6 | Tampered value without re-signing | attack | P5.2 | |
| 7 | Replay, delay and burst | attack | P5.2 | |
| 8 | Valid-key forgery with slow drift, including detector-aware drift (single-key and full-key) | attack | P5.3 | |
| 9 | Capped DoS on MQTT | attack | P5.2 | |
| 10 | Command injection on the relay | attack | P5.2 | |
| 11 | MQTT retained-message injection and wildcard-subscription eavesdropping | attack | P5.2 | |
| 12 | Clock-shift replay against the timestamp window | attack | P5.2 | |
| 13 | Uncertainty: conformal coverage and UNKNOWN rate on held-out days | diagnosis | P5.1 | |
| 14 | Autonomous response: time to isolation, recovery, correct actions | response | P5.3 | |
| 15 | Cleaning decisions vs fixed-interval cleaning, with and without attack and dust-storm forecast | decision | P5.4 | |
| 16 | Energy management on trusted vs forged forecasts | decision | P5.4 | |
| 17 | Federated: local vs FedAvg vs median vs trust-weighted, with and without a poisoned site | federated | P5.5 | |
| 18 | Assistant: answer accuracy against snapshots, prompt-injection attempts | assistant | P5.6 | |
| 19 | HIL: scenarios 1–12 repeated through the emulated firmware, compared with the Python runs | HIL | P5.1, P5.2 | |
| 20 | Device attacks on the emulated boards: clock shift, reboot, unplugged sensor | attack | P5.2 | |
| 21 | Attack subset rerun on the real boards, compared with simulation | hardware | P6.6 | |
| 22 | Simulation vs reality: readings, timing and faults (for example, covering the panel) | hardware | P6.7 | |

## Systems compared on the same data

| System | Description |
|---|---|
| A | Thresholds with ordinary security |
| B | AI only |
| C | Twin only |
| D | Twin + AI |
| E | Full system with the reference panel and trust score |

## Metrics

F1 per cause · UNKNOWN rate · conformal coverage · attack detection rate · false-positive rate · false-rejection
rate on clean traffic · forgery miss rate (single-key, full-key) · time to isolation · EGP recovered vs
fixed-interval cleaning · litres of water saved · rejected bad decisions · federated F1 per method · assistant
accuracy and injection success rate · HIL vs Python difference per metric · sim-vs-real error.

## Results

| # | A | B | C | D | E |
|---|---|---|---|---|---|
| 1–12 | | | | | |

Experiments 13–22 get their own tables. _Filled in P5 from `experiments/results/`; never by hand._
