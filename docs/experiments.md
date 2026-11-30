# Experiments

All in simulation (Stage 4), with a subset rerun on hardware in Stage 5. Every result comes from a script and a
seeded config in `experiments/`.

## Scenarios

| # | Scenario | Type | Config |
|---|---|---|---|
| 1 | Dust: slow uniform loss on the main panel only | fault | |
| 2 | Shading: sudden partial loss, reference panel unaffected or also affected | fault | |
| 3 | Added series resistance | fault | |
| 4 | Stuck or biased sensor | fault | |
| 5 | No credentials | attack | |
| 6 | Tampered value without re-signing | attack | |
| 7 | Replay, delay and burst | attack | |
| 8 | Valid-key forgery with slow drift (single-key and full-key compromise) | attack | |
| 9 | Capped DoS on MQTT | attack | |
| 10 | Command injection on the relay | attack | |
| 11 | MQTT retained-message injection and wildcard-subscription eavesdropping | attack | |
| 12 | Clock-shift replay against the timestamp window | attack | |

## Systems compared on the same data

| System | Description |
|---|---|
| A | Thresholds with ordinary security |
| B | AI only |
| C | Twin only |
| D | Twin + AI |
| E | Full system with the reference panel |

## Metrics

F1 per cause · UNKNOWN rate · attack detection rate · false-positive rate · false-rejection rate on clean traffic ·
time to isolation · EGP recovered vs fixed-interval cleaning · litres of water saved.

## Results

| # | A | B | C | D | E |
|---|---|---|---|---|---|
| 1–12 | | | | | |

_Filled in Stage 4 from `experiments/results/`._
