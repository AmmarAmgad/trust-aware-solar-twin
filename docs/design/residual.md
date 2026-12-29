# Residual record (contract C6)

Task P1.6. Version 1, 29 Dec 2026. Status: **draft**. Handoff: [`../handoff/P1/P1.6.md`](../handoff/P1/P1.6.md).

The digital twin predicts, from the weather alone, what each site's 100 W **main** panel should deliver, and writes
one residual record per accepted main-panel reading: measured minus predicted, and whether that comparison means
anything. CUSUM (P2.6) runs on the residual; the reference check (P2.5) adds its own evidence to the same record in a
later version; the feature table (P3.1, C7) groups records into time windows; the trust score (P3.4) reads the
statuses. The physics is in [`physics.md`](physics.md) §3, §5.3 and §7.

Code: [`src/trusttwin/gateway/twin.py`](../../src/trusttwin/gateway/twin.py) (record and `Twin.evaluate`),
[`twin_model.py`](../../src/trusttwin/gateway/twin_model.py) (prediction),
[`twin_weather.py`](../../src/trusttwin/gateway/twin_weather.py) (weather),
[`twin_params.py`](../../src/trusttwin/gateway/twin_params.py) and
[`twin.yaml`](../../src/trusttwin/gateway/twin.yaml) (parameters). Tests: `tests/test_gateway_twin*.py`.

## Rules

- **One record per accepted main-panel reading**, read from the reading store (C4, `read_readings`). The
  reference panel has no twin record: it is P2.5's witness. "Per time window" in the C6 row of the task list is
  done by P3.1 (C7), which groups these records; the twin itself never averages.
- **Times are integer milliseconds since the Unix epoch, UTC** (`ts_ms`, the reading's own timestamp; C3).
- **`None` means "could not be computed"** (no weather, or a measurement sent empty under C1's missing-value rule),
  never zero.
- **Filter on `status`, never on whether `residual` is set.** Predicted values and the residual are filled in
  wherever they can be computed, also on `not_checked` steps, because P2.5's one-sided bound on controller-limited
  steps (physics §7.3, threat model D-02) needs them.
- **A `not_checked` step never counts as passed** (threat model SR-22). It never raises trust.
- **The twin gives no verdict.** It does not say "fault" or "attack" and has no threshold per step; CUSUM and the
  reference check decide. The noise band in the experiment config is used only by the clean-day acceptance check.
- **Weather only.** The prediction uses the PVGIS weather and the panel's datasheet values, never the reading's
  DS18B20 temperature (physics §5.4): a forged temperature cannot move the twin (tested). The reading's voltage is
  used only to detect a throttling controller (§7.3).
- **No ground truth.** The twin never reads `labels/` or the simulator's `plant-truth.csv`, and the gateway never
  imports the simulator (hard rule 1, `tests/test_architecture.py`).
- **Late readings** (resent after a link loss, C1) are evaluated like any other and keep `late = true`; trust and
  decisions must drop them.

## Status and reasons

`status` is `checked` or `not_checked`. A `not_checked` step has exactly one `reason`: the **first** in this order
that applies. Reasons outside the node's control come first, so a skip is put down to the node only when nothing
external explains it.

| Order | `reason` | When | Can the node cause it? |
|---|---|---|---|
| 1 | `no_weather` | No PVGIS hours around `ts_ms`: a date outside 2019-2023 (hardware smoke runs, real boards), an hour missing from the file, or no weather file for the site | No |
| 2 | `weather_gap` | One of the two PVGIS hours around `ts_ms` is a data gap: zero irradiance with the sun above `gap_min_elevation_deg` (5°). Reaches up to ±1 h | No |
| 3 | `low_sun` | Sun below `min_sun_elevation_deg` (10°) or plane-of-array irradiance below `min_poa_w_m2` (50 W/m²) | No |
| 4 | `missing_value` | A value the comparison needs is empty: current or voltage (PWM), power (MPPT) | Yes |
| 5 | `controller_limited` | PWM only: `voltage_meas_v ≥ V_abs(T_a) − 0.2 V`, `V_abs(T_a) = 14.4 − 0.024 × (T_a − 25)` with T_a from the weather (§7.3). At 30 °C: 14.08 V. Equal to the threshold within 1e-9 V counts as limited | Yes: decided by the node's own voltage, so a forger with the main key can trigger it (D-02) |

A missing **temperature** never stops the comparison: the twin does not use it.

## Fields

| Field | Unit | Meaning | `None` when |
|---|---|---|---|
| `site_id`, `device_id`, `boot_id`, `seq`, `ts_ms` | — | The reading's identity, as stored (C1, C4); `device_id` is always `main` | never |
| `late` | — | The reading was resent after a link loss | never |
| `status` | — | `checked` or `not_checked` | never |
| `reason` | — | One of the reasons above | `status` is `checked` |
| `mode` | — | Controller type from `twin.yaml`: `pwm` (default) or `mppt` | never |
| `compared` | — | `current` (pwm) or `power` (mppt): the quantity in `residual` | never |
| `poa_w_m2` | W/m² | Twin's plane-of-array irradiance (isotropic, no incidence loss) | no weather |
| `temp_air_c` | °C | Weather air temperature at 2 m | no weather |
| `temp_cell_twin_c` | °C | Twin's cell temperature, Ross with NOCT (§5.3) | no weather |
| `current_twin_a` | A | `I_twin`, the PWM operating point (§7.2) | no weather |
| `power_twin_w` | W | `P_twin`, PVWatts maximum power (§7.1) | no weather |
| `voltage_meas_v`, `current_meas_a`, `power_meas_w` | V, A, W | The reading's values; `power_meas_w` is the INA226's own power register | sent empty |
| `limited_threshold_v` | V | `V_abs(T_a) − 0.2` used for `controller_limited` | MPPT mode, or no weather |
| `residual` | A or W | Measured − predicted of the `compared` quantity | either side is `None` |
| `residual_norm` | — | `residual / Isc_stc` (current) or `residual / Pmp_stc` (power): a fraction of the panel's rating | `residual` is `None` |

Both predictions are made on every step; `mode` only decides which one is compared. Energy forecasts (P4.2) and
the stand-in estimates for an isolated node (FR-TWN-03, P3.5) can use `power_twin_w` and `current_twin_a`
whatever the mode.

## How the prediction is made

1. **Weather at the reading's time** (§3.3, §3.4): the two PVGIS hours around `ts_ms`; clear-sky index
   k = GHI / GHI_clear and diffuse share DHI / GHI interpolated, taken only from hours with the sun above 10° and
   held from the nearest such hour elsewhere (rule G6); air temperature linear; sun position recomputed; DNI with
   `dni_clear`; **isotropic** transposition to the panel plane (the simulator uses Perez on purpose, D3).
2. **Cell temperature**, Ross (§5.3): `T_c = T_a + (NOCT − 20) / 800 × G` (`pvlib.temperature.ross`).
3. **Current** (§7.2): `I_twin = κ × Isc_stc × G / 1000 × (1 + α_Isc × (T_c − 25))`, κ = 0.985 constant.
4. **Power** (§7.1): `P_twin = Pmp_stc × G / 1000 × (1 + γ_Pmp × (T_c − 25))` (`pvlib.pvsystem.pvwatts_dc`).

**Worked example** (placeholder main panel, `tests/test_gateway_twin_model.py`), G = 900 W/m², T_a = 30 °C:

| Quantity | Calculation | Value |
|---|---|---|
| T_c | 30 + 25 / 800 × 900 | 58.125 °C |
| I_twin | 0.985 × 5.90 × 0.9 × (1 + 0.0005 × 33.125) | 5.3170 A |
| P_twin | 100 × 0.9 × (1 − 0.0040 × 33.125) | 78.075 W |
| A reading of 5.4170 A | residual = 5.4170 − 5.3170; residual_norm = 0.100 / 5.90 | 0.100 A; 0.0169 |

## Parameters

- **`src/trusttwin/gateway/twin.yaml`**: sites, the main panel, the controller rule and when to compare. The gateway
  may not import the simulator, so the values it shares with `src/trusttwin/simulator/plant.yaml` are written again
  under the same key names; `tests/test_gateway_twin_params.py` fails if the two files disagree. Replacing a
  placeholder part (P4.8 / P5.8) means editing both. Unknown or missing keys are refused.
- **Weather**: the P0.5 PVGIS files in `data/pvgis/` (`scripts/download_data.py pvgis`), passed in as a folder by
  the caller; the twin never downloads anything.
- **Noise band** (experiment config, C14): `twin.noise_band_isc`, default 0.05. Used only by the clean-day
  acceptance check (P1.6 "done when", `experiments/twin_clean_day.py`, table in
  `experiments/results/p1.6-twin-clean-day.md`): at every site, at least 95 % of checked steps have
  |residual_norm| ≤ the band. Not-checked steps are never counted: on the clean day the controller-limited ones
  alone (about 325 per site) would fail it. This is an additive change to C14 (P0.1, see Open questions).

## File: `residuals.csv`

`experiments/twin_residuals.py` (P1.6) runs the twin over one run's reading store and writes its records to
`residuals.csv` next to the store, for experiments and CUSUM development:

```bash
uv run python experiments/twin_residuals.py --config experiments/configs/<run>.yaml \
    --store experiments/runs/<run>/store.sqlite [--weather-dir data/pvgis] [--out PATH] [--force]
```

The sites are the experiment config's `sites` (C14). The store is only read: a missing store or one of another
schema version is refused. A site without its weather file is still written, every step `no_weather`, with a
warning. An existing `residuals.csv` is replaced only with `--force`.

- UTF-8, LF line ends, one header line, then one line per record: site by site in the config's `sites` order,
  and within a site in the store's order (by `ts_ms`, then arrival; `read_readings`).
- Columns: the fields above, in the order of the table.
- `None` is an empty cell. Booleans are `true` / `false`. `status`, `reason`, `mode` and `compared` are their text
  values. Numbers are written with Python's `repr` (shortest text that reads back to the same float), so a run
  rewritten from the same store is byte-for-byte the same.

## Versions and who changes C6

C6 is a draft. P1.6 defines the twin's part (version 1). P2.5 adds the reference agreement and V/I/P fields in a
new version and keeps these fields as they are; CUSUM (P2.6) and P3.1 read them. A field is removed or renamed only
with a note to every user of C6 (P2.5, P2.6, P3.1, P3.3, P3.4, P3.7, P6.5) while it is a draft, and with a decision
record once it is frozen.

## Open questions

| # | Question | For |
|---|---|---|
| Q1 | Physics §7.3 gives the battery-full rule only for PWM. Under MPPT the panel sits near 17-18 V, above the 14.2 V threshold, so the twin applies no `controller_limited` rule in MPPT mode and a full battery would show as a large negative residual. Is an MPPT rule needed before an MPPT experiment? | P0.6 (Tuqa), P2.5 |
| Q2 | `twin.noise_band_isc` is a new, optional C14 field (default 0.05). Accept it in `_example.yaml`? | C14 owner (P0.1, Ammar) |
| Q3 | The C6 row on the board says "per time window"; the record is per reading and windows are C7's. Reword the row (the board tool sets only a contract's status, so the board owner changes it)? | Board (Ammar), P3.1 |
| Q4 | Rule G6 holds the nearest-in-time valid hour; the simulator fills forward then back inside its run window. They differ only with the sun below 10°, where the twin does not compare. Align them? | P1.3 (Mohamed) |
| Q5 | Real boards (P6) need live weather; until a task adds it, every P6 reading is `no_weather`. | P6 tasks |
