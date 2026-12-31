# Experiments

**Every number in the report comes from a script in this folder.** Every run uses a seeded config saved in
`configs/`, and produces its tables in `results/`.

- `configs/`: one YAML file per scenario. Must include `seed`. Committed.
- `results/`: final tables and figures used in the report. Committed.
- `runs/`: raw run output and logs. Not committed.
- `twin_residuals.py`: runs the digital twin over a run's reading store and writes `residuals.csv` next to it
  (P1.6, contract C6, [`docs/design/residual.md`](../docs/design/residual.md)).
- `twin_clean_day.py`: the twin's clean-day check (P1.6): simulator -> Python devices -> Verifier -> a new store ->
  twin, then `results/<experiment>.md`. Needs the six `TRUSTTWIN_DEV_KEY_*` variables (SIM-ONLY values, P1.2) and
  the PVGIS files.

**Every run writes to its own new reading store** (gate P0 review, 15 Dec 2026). The same config and seed give the
same messages byte for byte, which is what makes a run reproducible, so a second run into a store that already
holds the first would be, correctly, rejected as replays. This holds for every run path, `hil` included: the
emulated boards repeat their `boot_id` from one run of a config to the next (`hardware/README.md`). Never reuse a
store between runs; the run's script creates it in the run's folder under `runs/`.

The experiments and systems A–E are listed in [`docs/experiments.md`](../docs/experiments.md).

## Config format (contract C14)

Owner: P0.1. Status: draft (see `docs/plan-tasks.md` § Cross-track contracts). The full example is
[`configs/_example.yaml`](configs/_example.yaml); `tests/test_experiment_configs.py` checks every config here
against it. One schema: the fields below are required, every section after them is optional and kept only when the
experiment needs it. Unknown keys are rejected, so a typo cannot silently drop a setting; a task that needs a new
field adds it to the example, this table and the test, with a note to the tasks that use C14.

| Field | Required | Meaning |
|---|---|---|
| `experiment` | yes | Experiment id, the file name without `.yaml`; written into every result. |
| `seed` | yes | Integer seed for every random choice in the run (hard rule 5). |
| `systems` | yes | Systems to run on the same seeded data, from `A`–`E` ([`docs/experiments.md`](../docs/experiments.md)). |
| `sites` | yes | Sites to simulate, from `cairo`, `aswan`, `alexandria`. |
| `duration_days`, `timestep_s` | yes | Simulated length and step. |
| `run_path` | yes | `python` (Python devices), `hil` (emulated firmware) or `hardware` (real boards, P6). |
| `description` | no | One line for humans. |
| `timestamp_window_s` | no | Verifier timestamp window; default 5. |
| `late_max_s` | no | How old a reading resent after a link loss may be and still be stored, marked late (message spec "Late readings"); default 900, at least the window. |
| `broker` | with attacks | `host`, `port`, `isolated_network`. Attacks may target only `localhost`, `127.0.0.1` or `::1`, or a host with `isolated_network: true` ([`SECURITY.md`](../SECURITY.md)). |
| `faults` | no | Faults the simulator injects: `type` (`dust`, `shading`, `series_resistance`, `sensor`), `site`, `panel` (`main`, `reference`), timing and parameters. A `sensor` fault has `mode`: `stuck`, `bias` or `missing` (unplugged: the value is sent empty, message spec "Missing measurements"). Ground truth goes to `labels/`, never to detectors. |
| `attacks` | no | Attacks the attacker client runs: `type`, `site`, `node`, timing, parameters and **`rate_cap_per_s` (required)**. |
| `response` | no | `enabled`: autonomous response on or off (E-14). |
| `prices` | no | `electricity_egp_per_kwh`, `cleaning_egp`, `water_l_per_cleaning`. In the config so every result records the prices behind it. **Example values are placeholders.** |
| `cleaning` | no | `baseline_fixed_interval_days`, `dust_storm_forecast`, `trust_gate` (E-15). |
| `energy` | no | `battery_wh` (must equal the physics spec's battery, 480 Wh, until P4.2 makes it a per-run setting), `load_profile` (`small_home`, physics §10.4), `trust_gate` (E-16). |
| `federated` | no | `rounds`, `aggregation` methods, `poisoned_sites` (E-17). |
| `assistant` | no | `question_set` (`default`, `free`, `injection`), `answerer` (`offline`, `gemini`) (E-18). |
| `hil` | with `run_path: hil` | `nodes` (`site/device`, sites from `sites`), `readings` per node, `epoch_s` (the emulated network's clock at power-on), optional `temperature_c` (what the emulated DS18B20 reads, default 25.0). Read by `hardware/esp32sim/sim.py` (P0.8). With `feed: simulator` it is read by `hardware/bridge/bridge.py` instead (P1.8, contract C17): the simulator drives the sensors, so no `temperature_c`; optional `time_scale` (whole number, default 1) and `link_drop` (`after_s`, `for_s`). |
| `twin` | no | `noise_band_isc` (optional, default 0.05, in (0, 1]): the clean-day acceptance band of the digital twin, as a fraction of the main panel's Isc; at least 95 % of checked steps must be inside it. Read by `experiments/twin_clean_day.py` (P1.6, [`docs/design/residual.md`](../docs/design/residual.md)). |

The parameter names inside `faults` and `attacks` entries are examples: the simulator (P2.4) and attacker (P2.3)
tasks fix them, and the test checks only `rate_cap_per_s`. The supervising student is recorded in the run log, not
in the config, because it changes per run.

Rules:
- Labels come from `labels/` and are joined **only** at evaluation time, never passed to a detector.
- Attack runs follow [`SECURITY.md`](../SECURITY.md): isolated network, rate cap, kill switch, supervisor.
- Gate P5: the full demo and every table reproduce from a clean checkout.
