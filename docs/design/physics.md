# Physics spec

- **Task:** P0.6 · **Owner:** Tuqa · **Status:** draft, complete (all 13 sections); revised by the gate P0 review
  (15 Dec 2026, Ammar): P1.3's rules G1–G9 accepted, the battery settled at 480 Wh, a one-sided reference check on
  controller-limited steps (§7.3), missing values (§8.2), and §13 brought up to date
- **Used by:** P0.8 and P5.8 (panel and sensor ratings), P1.3 (plant simulator), P1.6 (digital twin), P2.4 (fault
  injection), P2.5 (reference and V/I/P checks), P2.6 (CUSUM), P4.2 and P4.8 (battery, controller, load).
- **Contracts:** this document is not a contract (C1–C17). It is the physics reference the contracts and the code
  build on. A change to a number here is a normal PR; a change that would move a contract goes through that
  contract's owner.

Every value marked **`PLACEHOLDER`** stands in until P5.8 picks the real parts and their datasheets. Code must read
these values from config, never hard-code them, so replacing a placeholder needs no code change.

## 1. Purpose and how to use this document

The project tells faults apart from attacks by checking each reading against physics. That only works if the
simulator, the twin and the reference check agree on one set of models and numbers. This document is that set:

| Section | What it fixes | Who builds on it |
|---|---|---|
| 2 | Units, symbols, conventions | everyone |
| 3 | Weather input and the panel plane | P1.3, P1.6 |
| 4 | Panel parameters (100 W main, 10 W reference) | P0.8, P1.3, P1.6, P2.5, P5.8 |
| 5 | Cell temperature models | P1.3, P1.6 |
| 6 | Simulator panel model (detailed) | P1.3, P2.4 |
| 7 | Twin model (simpler) | P1.6, P2.6 |
| 8 | Isc normalisation, worked example, V/I/P check | P2.5, P0.8 |
| 9 | Fault models | P2.4, P2.6, P3.1 |
| 10 | Battery, charge controller, load | P1.3, P4.2, P4.8 |
| 11 | Sensors as the simulator models them | P1.3, P1.8, P0.8 |
| 12 | Parameter summary | everyone |
| 13 | Open questions per task | everyone |

Design decisions taken for this spec (Tuqa, 12 Dec 2026, recorded in `tasks/P0.6-PLAN.md`):

- **D1.** The 10 W reference panel runs **short-circuited through its current shunt**, so its current is ≈ Isc and
  proportional to irradiance. The main panel is compared through its expected current at that irradiance (§8).
- **D2.** The main panel charges the battery through a **PWM** charge controller by default; MPPT is a parameter.
- **D3.** Simulator: single-diode model (De Soto) with Perez transposition, incidence-angle losses, Faiman cell
  temperature and seeded sensor noise. Twin: PVWatts power with isotropic transposition and the Ross cell
  temperature. The twin is therefore never the simulator's own model (FR-SIM-05).
- **D4.** Typical 12 V, 36-cell panels as placeholders (§4).
- **D5.** Fixed, south-facing, tilt ≈ site latitude; both panels on the same plane.

## 2. Units, symbols and conventions

SI units throughout, except where the industry habit is stronger (°C, Wh, Ah, %/°C), which the table says.

| Symbol | Meaning | Unit |
|---|---|---|
| STC | Standard test conditions: 1000 W/m², cell temperature 25 °C, AM1.5 spectrum | — |
| G_poa | Plane-of-array (POA) irradiance, total | W/m² |
| G_eff | Effective irradiance reaching the cells, after incidence-angle, soiling and shading losses | W/m² |
| GHI, DNI, DHI | Global horizontal, direct normal, diffuse horizontal irradiance | W/m² |
| T_a | Air temperature (PVGIS: 2 m) | °C |
| T_c | Cell temperature | °C |
| T_m | Module back-surface temperature (what a DS18B20 on the back reads) | °C |
| ws | Wind speed (PVGIS: 10 m; models need module height, see §5) | m/s |
| Isc, Voc | Short-circuit current, open-circuit voltage | A, V |
| Imp, Vmp, Pmp | Current, voltage, power at the maximum power point | A, V, W |
| α_Isc | Temperature coefficient of Isc | %/°C (code: 1/°C) |
| β_Voc | Temperature coefficient of Voc | %/°C (code: 1/°C) |
| γ_Pmp | Temperature coefficient of Pmp | %/°C (code: 1/°C) |
| N_s | Number of cells in series | — |
| subscript `_ref` / `_main` | The 10 W reference panel / the 100 W main panel | — |
| subscript `_stc` | Value at STC (datasheet value) | — |

Conventions:

- **Angles** follow pvlib: surface azimuth 180° = facing south; tilt 0° = horizontal; solar zenith = 90° − sun
  height.
- **Time** is UTC everywhere in the physics (PVGIS and pvlib are UTC). Local time (Egypt, `Africa/Cairo`, which
  observes summer time) is used only where behaviour follows the clock on the wall: the load profile (§10). Code
  converts with the IANA zone, never with a fixed offset.
- **Percent coefficients** are written as %/°C in tables and stored as a fraction per °C in config
  (−0.40 %/°C → `-0.0040`), because pvlib expects fractions.
- **Signs:** current flowing out of the panel is positive; battery current is positive when charging.
- **Randomness:** every random draw (sensor noise, fault onset jitter) comes from a `numpy.random.Generator` seeded
  from the experiment config (hard rule 5). This document gives distributions and their parameters, never seeds.

## 3. Sites, weather input and the panel plane

### 3.1 Sites

Coordinates are the ones P0.5 pinned in `scripts/data_checksums.json` (city-centre points, not real installations).
Tilt follows D5 (≈ latitude, rounded); both panels at a site share the plane.

| Site (`site_id`) | Latitude | Longitude | Tilt β | Surface azimuth | Albedo ρ |
|---|---|---|---|---|---|
| `cairo` | 30.0444° N | 31.2357° E | 30° | 180° (south) | 0.25 (range 0.20–0.35) |
| `aswan` | 24.0889° N | 32.8998° E | 24° | 180° | 0.25 (range 0.20–0.35) |
| `alexandria` | 31.2001° N | 29.9187° E | 31° | 180° | 0.25 (range 0.20–0.35) |

Albedo is a placeholder: 0.25 is pvlib's default; dry sand runs higher. At these tilts the ground-reflected part is
a few percent of G_poa, so the exact value matters little; it is a config value per site.

### 3.2 What PVGIS gives us

P0.5 downloads PVGIS 5.3 `seriescalc` hourly data, 2019–2023, **on a horizontal plane** (`angle=0`), with
`components=1` and `usehorizon=1` (`data/README.md`). `pvlib.iotools.read_pvgis_hourly` returns:

| pvlib column | PVGIS field | Meaning here | Unit |
|---|---|---|---|
| `poa_direct` | `Gb(i)` | Beam irradiance **on the horizontal** = beam horizontal irradiance, not DNI | W/m² |
| `poa_sky_diffuse` | `Gd(i)` | Diffuse on the horizontal = DHI | W/m² |
| `poa_ground_diffuse` | `Gr(i)` | Ground-reflected; always 0 on a horizontal plane | W/m² |
| `solar_elevation` | `H_sun` | Sun height | ° |
| `temp_air` | `T2m` | Air temperature at 2 m | °C |
| `wind_speed` | `WS10m` | Wind speed at 10 m | m/s |
| `Int` | `Int` | PVGIS reconstruction flag (1 = value reconstructed) | — |

The column names say `poa_*` because pvlib names them for an inclined plane; with `angle=0` the "plane" is the
horizontal. **Do not feed them to the model as if they were on the tilted panel.**

PVGIS timestamps are `YYYYMMDD:HHMM` with a site-dependent minute (for example `:09`), parsed as UTC. They are
instantaneous satellite-based values at that minute, one per hour.

### 3.3 From horizontal to the panel plane

Both the simulator and the twin start from the same three horizontal quantities:

```
GHI = Gb(i) + Gd(i)        DHI = Gd(i)        DNI = Gb(i) / cos(θz)
```

1. **Sun position** from `pvlib.solarposition.get_solarposition(times, lat, lon)` at the PVGIS timestamps (PVGIS
   gives no solar azimuth, so take both angles from pvlib for consistency). Check: pvlib's apparent elevation and
   PVGIS `H_sun` agree within 1° for elevation above 5° (P1.3 test).
2. **DNI** with `pvlib.irradiance.dni(ghi, dhi, zenith, dni_clear=...)`. It returns 0 when the sun is within 2°
   of the horizon (zenith > 88°), and, when `dni_clear` is passed (clear-sky DNI from
   `Location.get_clearsky`), limits DNI to 1.1 × clear-sky for zenith > 80°, where dividing by cos θz blows up.
   Always pass `dni_clear`.
3. **Transposition to the plane** with `pvlib.irradiance.get_total_irradiance(tilt, azimuth, zenith, azimuth_sun,
   dni, ghi, dhi, albedo=ρ, ...)`:
   - simulator: `model="perez"` (needs `dni_extra` from `get_extra_radiation` and relative air mass): anisotropic
     sky, more detailed (D3);
   - twin: `model="isotropic"`: simpler, and different from the simulator on purpose.

   Both return `poa_global`, `poa_direct`, `poa_diffuse`; the ground-reflected part is computed here from ρ.
4. **Angle of incidence** (`pvlib.irradiance.aoi`) feeds the incidence-angle loss in the simulator only (§6).

### 3.4 From hourly data to the simulator timestep

The simulator runs at `timestep_s` from the experiment config (C14), which is usually much shorter than an hour.
Resampling is P1.3's choice; this spec only sets the rules it must respect:

- Interpolate the **clear-sky index** (k = GHI / GHI_clear-sky, with `pvlib.location.Location.get_clearsky`),
  not raw irradiance, then multiply back by the clear-sky value at each step. Raw linear interpolation flattens
  sunrise and sunset and puts energy at the wrong time.
- Temperature and wind: linear interpolation.
- Sub-hourly cloud variability is not in PVGIS. If P1.3 adds it, it is seeded noise on k, and it is applied to both
  panels at a site identically (they see the same sky), never to one only.
- After resampling, recompute sun position at each step; do not interpolate angles.
- **G6 (from P1.3, accepted):** take k and the diffuse share DHI / GHI only from hours with the sun above 10°
  (`index_min_elevation_deg`). Nearer the horizon the clear-sky value is tiny and k can reach 15; hold the nearest
  valid value there instead.

### 3.5 Does the physics need anything else?

Answer to the P0.5 handoff's question: **no further downloads are needed**. Horizontal beam and diffuse, air
temperature and wind are enough for both models. Clear-sky irradiance and sun position come from pvlib. Two things
are model parameters instead of data: albedo (§3.1) and the wind-height correction (§5).

## 4. Panel parameters

Both panels are typical 12 V-class monocrystalline panels with 36 cells in series (D4). They use the same cell
technology, so their per-cell behaviour and temperature coefficients are the same; they differ in cell area, and
therefore in current. **All values below are `PLACEHOLDER`** (typical datasheet values for this panel class) until
P5.8 replaces them with the chosen panels' datasheets.

| Parameter | 100 W main | 10 W reference | Unit | Note |
|---|---|---|---|---|
| Pmp_stc | 100 | 10 | W | nameplate |
| Vmp_stc | 18.0 | 18.0 | V | |
| Imp_stc | 5.56 | 0.56 | A | Imp·Vmp ≈ Pmp |
| Voc_stc | 22.0 | 21.6 | V | |
| Isc_stc | 5.90 | 0.62 | A | **the normalisation constant (§8)** |
| N_s | 36 | 36 | — | cells in series |
| α_Isc | +0.05 | +0.05 | %/°C | config: `0.0005` |
| β_Voc | −0.30 | −0.30 | %/°C | config: `-0.0030` |
| γ_Pmp | −0.40 | −0.40 | %/°C | config: `-0.0040` |
| NOCT | 45 | 45 | °C | used by the twin's temperature model (§5) |
| Module area | 0.67 | 0.09 | m² | ≈ 1.0 × 0.67 m and ≈ 0.35 × 0.25 m |
| STC efficiency | 15 | 11 | % | Pmp_stc / (1000 W/m² × area) |
| Max system voltage | 600 | 600 | V DC | far above our 12 V system |
| Series fuse rating | 10 | 2 | A | from datasheet; used by the safety checks (NFR-SAF-02) |

Checks every replacement datasheet must pass before P5.8 swaps it in:

- Isc_stc × 1.25 is below the current sensor's full-scale range and the fuse rating (NEC-style margin for
  irradiance above 1000 W/m² and edge-of-cloud enhancement).
- Voc at the coldest expected cell temperature (≈ 5 °C in Alexandria in winter) stays below every part's voltage
  rating: Voc(5 °C) = Voc_stc × (1 + β_Voc × (5 − 25)) ≈ 22.0 × 1.06 = 23.3 V for the placeholder.
- Same N_s and cell type for both panels, or §8's normalisation needs a per-panel correction (noted there).

Values the single-diode model needs (photocurrent, saturation current, series and shunt resistance, ideality
factor) are **derived** from this table in §6, not looked up separately.

## 5. Cell temperature

Two different models, one for each side (D3). Both take G_poa, T_a and, for the simulator, wind.

### 5.1 Wind speed at module height

PVGIS wind is at 10 m; the panels sit about 1.5 m above ground. Correct with the power law
(`pvlib.atmosphere.windspeed_powerlaw`):

```
ws_module = ws_10m × (h_module / 10 m) ^ a,     h_module = 1.5 m,  a = 1/7 ≈ 0.143
```

which gives ws_module ≈ 0.76 × ws_10m. The exponent is a placeholder (open terrain); `a` is a config value.

### 5.2 Simulator: Faiman model

`pvlib.temperature.faiman(poa_global, temp_air, wind_speed=ws_module, u0, u1)`:

```
T_c = T_a + G_poa / (u0 + u1 × ws_module)
```

| Parameter | Value | Unit | Source |
|---|---|---|---|
| u0 | 25.0 | W/(m²·K) | pvlib default (Faiman, 7 silicon modules, open rack, Negev desert) |
| u1 | 6.84 | W·s/(m³·K) | pvlib default |

**Reference panel correction (follows from D1).** A panel that delivers power turns part of the absorbed light into
electricity; a short-circuited panel delivers none, so all of it becomes heat and the panel runs slightly warmer.
The simulator adds that difference to the reference panel:

```
T_c,ref = T_a + G_poa × (1 + η_ref,stc) / (u0 + u1 × ws_module)       (approximation)
ΔT ≈ η × G_poa / (u0 + u1 × ws) ≈ 0.11 × 1000 / (25 + 6.84 × 1) ≈ 3.5 °C at 1000 W/m² and 1 m/s
```

Faiman's u-values were fitted on modules under load, so the main panel uses the plain equation. 3.5 °C changes
Isc_ref by only 3.5 × 0.05 % ≈ 0.2 %, but it changes Voc by ≈ 1 %, which matters if P2.5 checks voltages.

### 5.3 Twin: Ross model with NOCT

`pvlib.temperature.ross(poa_global, temp_air, noct=45)`:

```
T_c = T_a + (NOCT − 20) / 800 × G_poa = T_a + 0.03125 × G_poa
```

It ignores wind, which is the deliberate simplification. Expected twin–simulator temperature differences: a few °C,
larger on windy days; this shows up in the clean-day twin error that experiment E-25 reports.

### 5.4 Why the twin does not use the measured panel temperature

Each node carries a DS18B20 on the back of its panel (`plan.md` §6), so the twin *could* take T_m from the reading.
This spec says it **does not**: the twin's temperature comes from weather only.

- A reading can be forged. If the twin used the reading's temperature, an attacker could move the twin's
  prediction by forging one field; with a weather-only twin, the forged reading has to fight an independent estimate.
- The measured T_m is still used, by P2.5's consistency checks: the panel voltage must be consistent with T_m
  (Voc and Vmp fall by β per °C), and T_m must be close to the twin's T_c minus the back-of-module gap.

Back-of-module to cell gap, for the simulator's DS18B20 model and P2.5's check (SAPM, open rack):
`T_c = T_m + (G_poa / 1000) × ΔT_cond`, with ΔT_cond = 3 °C.

## 6. Simulator panel model (detailed)

The simulator computes, for each panel at each step, the current and voltage a real panel would deliver under the
weather, its faults and its electrical load. Steps 6.1–6.5 run in this order.

### 6.1 Single-diode parameters from the datasheet

The single-diode (five-parameter) model describes a whole I–V curve:

```
I = I_L − I_0 × [exp((V + I·R_s) / (n·N_s·V_th)) − 1] − (V + I·R_s) / R_sh
```

Its reference parameters come from the §4 datasheet values with
`pvlib.ivtools.sdm.fit_desoto_batzelis(v_mp, i_mp, v_oc, i_sc, alpha_sc, beta_voc)` (coefficients in A/°C and V/°C:
α_Isc × Isc_stc and β_Voc × Voc_stc). We use Batzelis's analytical method rather than `fit_desoto`, because
`fit_desoto`'s iterative solver did not converge on the 100 W placeholder; an analytical fit always returns.
Computed once per panel at start-up, never per step.

Result for the placeholders (pvlib 0.16.1, rounded):

| Parameter | 100 W main | 10 W reference | Unit |
|---|---|---|---|
| I_L_ref (photocurrent) | 5.907 | 0.6220 | A |
| I_o_ref (saturation current) | 2.09 × 10⁻¹¹ | 2.20 × 10⁻¹² | A |
| R_s (series resistance) | 0.241 | 1.77 | Ω |
| R_sh_ref (shunt resistance) | 201 | 553 | Ω |
| a_ref (n·N_s·V_th) | 0.834 | 0.819 | V |
| alpha_sc | 0.00295 | 0.00031 | A/°C |

Check: these parameters give Pmp = 100.2 W and 10.1 W at STC, matching the nameplates.

### 6.2 Effective irradiance

```
G_eff = [ G_beam,poa × IAM_beam(aoi) + G_sky,poa × IAM_sky + G_ground,poa × IAM_ground ] × S × (1 − L_shade)
```

- G_beam,poa, G_sky,poa, G_ground,poa: the Perez transposition of §3.3, with `return_components`.
- IAM_beam: `pvlib.iam.physical(aoi)` (glass reflection; defaults n = 1.526, K = 4 m⁻¹, L = 2 mm).
- IAM_sky, IAM_ground: `pvlib.iam.marion_diffuse("physical", surface_tilt)`, constant per site (it also returns a
  `horizon` factor; apply it to Perez's horizon-brightening component if P1.3 keeps that component separate). At
  30° tilt: sky 0.958, horizon 0.868, ground 0.760.
- S: soiling transmission, 1 when clean (§9 dust fault).
- L_shade: shading loss fraction, 0 when unshaded (§9 shading fault).
- Spectral effects are ignored in both models (AM1.5 assumed); this is a stated limit, not a difference.

### 6.3 Parameters at operating conditions

`pvlib.pvsystem.calcparams_desoto(G_eff, T_c, alpha_sc, a_ref, I_L_ref, I_o_ref, R_sh_ref, R_s)` returns I_L, I_0,
R_s, R_sh and n·N_s·V_th at that step, with T_c from §5.2. Series-resistance faults add to R_s here (§9).

### 6.4 Operating point of the main panel

The charge controller decides where on the I–V curve the panel sits:

| Controller | Panel voltage V_pv | Panel current |
|---|---|---|
| **PWM (default, D2)**, switch closed | V_batt + I·R_wire + V_ctrl | `pvlib.pvsystem.i_from_v(V_pv, ...)` (solve with the current, 2–3 fixed-point steps) |
| PWM, battery full (absorption or float) | switch pulses with duty d | average I = d × I(V_pv); average V = d·V_pv + (1 − d)·Voc |
| **MPPT** (parameter) | Vmp of the current curve | Imp, from `pvlib.pvsystem.singlediode(...)` |

Parameters: R_wire = 0.05 Ω (panel to controller, both ways), V_ctrl = 0.2 V (controller drop), both `PLACEHOLDER`;
battery voltage and the throttling rule come from §10.

**G1 (from P1.3, accepted): darkness and very weak light.** When the panel's open-circuit voltage is below the
voltage it is connected to, the formula would give a small negative current (and pvlib divides by zero at exactly
0 W/m²). Real charge controllers block reverse current, so I = 0, and the voltage the main node measures is the
panel's own open-circuit voltage (0 V in darkness).

Under PWM the panel runs well below Vmp: at 800 W/m², T_c = 50 °C and V_pv = 13.5 V, the 100 W panel gives
4.72 A × 13.5 V = 63.7 W, while its maximum power at that point would be 73.2 W. That 13 % gap is normal PWM loss,
not a fault, and the twin must predict the same quantity the panel delivers (§7.2).

### 6.5 Operating point of the reference panel

The reference panel is short-circuited through its current shunt (D1), so V_pv,ref = I_ref × R_shunt,ref with
R_shunt,ref = 0.1 Ω (§11). Solve `I_ref = i_from_v(I_ref × R_shunt,ref, ...)` by fixed-point iteration from I = 0;
it converges in a few steps. The shunt voltage (≈ 60 mV) moves the current less than 0.03 % away from the true Isc,
so the reference current **is** Isc for every practical purpose. The reference panel delivers no useful power.

### 6.6 What the simulator outputs per panel per step

True physical values, before any sensor model: I_pv (A), V_pv (V), T_c (°C), T_m (°C), G_eff (W/m²), plus the
controller state. §11 turns them into what the sensors report; faults (§9) act on the physics or on the sensors,
and their ground truth goes to the separate labels file only (hard rule 1, FR-SIM-04).

## 7. Twin model (simpler)

The twin runs in the gateway (P1.6). It predicts what the **main** panel should deliver from the weather alone, so
that the residual (measured − predicted) shows faults and forgeries. It uses only the weather, the panel's datasheet
values and the controller mode, never anything from the reading except the voltage used to detect throttling
(§7.3).

### 7.1 Power: PVWatts

```
P_twin = Pmp_stc × (G_poa,iso / 1000) × (1 + γ_Pmp × (T_c,twin − 25))
```

`pvlib.pvsystem.pvwatts_dc(effective_irradiance=G_poa,iso, temp_cell=T_c,twin, pdc0=100, gamma_pdc=-0.0040)`, with
G_poa,iso from the isotropic transposition (§3.3) and T_c,twin from the Ross model (§5.3). This is the maximum power
the panel could give. It is the twin's prediction in MPPT mode and the input to energy forecasts (P4.2).

### 7.2 Current: what the twin compares in PWM mode

Under PWM the panel does not deliver maximum power (§6.4), so comparing measured power with P_twin would show a
13 % "fault" all day. In PWM mode the twin predicts the **current**:

```
I_twin = κ × Isc_stc,main × (G_poa,iso / 1000) × (1 + α_Isc × (T_c,twin − 25)),      κ = 0.985
```

κ is the ratio I(V_batt)/Isc of the panel's own I–V curve. From the §6.1 parameters at V_pv = 13.5 V, κ = 0.989 at
25 °C, 0.987 at 50 °C and 0.980 at 65 °C; at 14.6 V (absorption) it falls to 0.959 at 65 °C. A constant κ = 0.985
therefore puts at most about ±1 % error into the twin at normal charging voltage, up to 3 % on hot days at
absorption voltage. That error is part of the clean-day twin error reported by E-25.

P1.6 owns the residual record (C6) and decides its fields; this spec recommends a residual on current in PWM mode
and on power in MPPT mode, and P_twin,pwm = V_meas × I_twin when a power is needed for display.

### 7.3 When the twin must not be compared

When the battery is nearly full, a PWM controller holds it at the absorption voltage and throttles the panel
(§6.4, §10.3): the measured current drops far below I_twin although nothing is wrong. Comparing then would raise a
false "fault" every sunny afternoon. The main node does not report the controller's state, but the panel voltage
shows it. In bulk the panel sits at about 12.5–13.4 V (§10.2); in absorption and float the battery is held at
V_abs or V_float, so the panel is at least V_abs + V_ctrl, and above that while the switch pulses.

**Rule:** the residual is computed only when

```
V_meas,main < V_abs(T_a) − 0.2 V,      V_abs(T_a) = 14.4 V − 0.024 V/°C × (T_a − 25 °C)
```

with T_a from the weather (not from the reading). At 25 °C the threshold is 14.2 V; at 45 °C it is 13.7 V, still
above the highest bulk voltage. Above the threshold the twin marks the step "controller-limited" and makes no fault
claim; the reference ratio r (§8) is skipped on the same steps, because the main panel's current is limited there
too. Cost: no fault detection on the main panel while the battery is full; §10.4 sizes the load so this happens
mainly on clear summer afternoons, and §13 asks whether to close the gap.

**One-sided check on controller-limited steps (gate P0 review, threat model D-02).** The rule above is decided by a
voltage the main node itself reports, so a forger with the main key could report a battery-full voltage to switch the
checks off. Throttling can only ever *lower* the panel's current, never raise it, so on these steps the reference
still bounds it from above:

```
I_main ≤ I_main,exp × (1 + band)        and        V_meas,main ≤ Voc(T_c,main)
```

with I_main,exp and the band from §8.2. A reading above either bound is flagged as on any other step. Only a forged
*low* current stays unprovable, and such steps count as **not checked**, never as passed (threat model SR-22): they
never raise trust, and a run of them longer than the weather and the battery model explain makes the node suspect. (Open question for P0.3 and P1.6 in §13:
whether the message should carry the controller state instead.)

### 7.4 Twin versus simulator

| Aspect | Simulator (§6) | Twin (§7) |
|---|---|---|
| Panel model | Single-diode (5 parameters, De Soto) | PVWatts (power) and a linear Isc model (current) |
| Transposition | Perez (anisotropic sky) | Isotropic |
| Incidence-angle loss | Physical IAM, beam and diffuse | None |
| Cell temperature | Faiman, wind at module height; +ΔT for the shorted reference | Ross with NOCT, no wind |
| Operating point | Solved on the I–V curve (PWM, MPPT, throttling) | Constant κ (PWM) or Pmp (MPPT) |
| Soiling, shading, R_s faults | Modelled | Not modelled (that is what the residual finds) |
| Sensor noise and quantisation | Modelled (§11) | None |

Expected effect: the twin over-predicts slightly in the early morning and late afternoon (no IAM). Its temperature
assumes a 1 m/s breeze, so it under-predicts on windy days (it thinks the panel is hotter than it is) and
over-predicts on still days. These are the clean-day errors CUSUM (P2.6) must
tolerate; they are why the two models differ on purpose (FR-SIM-05).

## 8. Isc normalisation, worked example and V/I/P check

### 8.1 Why Isc, not power

The two panels see the same sky but are different sizes and run at different operating points: the reference is
short-circuited (≈ 0 V, ≈ 0 W), the main panel is held near the battery voltage. Their powers cannot be compared
(hard rule 8, FR-REF-01): in the worked example below the reference "produces" 0.025 W and the main panel 63.7 W.
Isc, on the other hand, is proportional to the irradiance reaching the cells for any panel, with only a small
temperature correction. Dividing each panel's current by its own rated Isc_stc puts both on one scale: the fraction
of 1000 W/m² the cells receive.

### 8.2 The formulas

Inputs, all from the two nodes' readings: I_ref, T_m,ref (reference node), I_main, T_m,main (main node).

1. Irradiance fraction seen by the reference panel:

   ```
   n = I_ref / ( Isc_stc,ref × (1 + α_Isc × (T_c,ref − 25)) ),      T_c,ref = T_m,ref + ΔT_cond × n
   ```

   (n appears on both sides through the small back-of-module gap; take n₀ = I_ref / Isc_stc,ref first, then
   compute T_c,ref and n once. One step is enough: the correction changes n by < 0.01 %.)

2. Current the main panel should deliver at that irradiance (PWM mode):

   ```
   I_main,exp = κ × Isc_stc,main × n × (1 + α_Isc × (T_c,main − 25)),      T_c,main = T_m,main + ΔT_cond × n
   ```

   In MPPT mode replace κ × Isc by the main panel's Imp at (1000 × n, T_c,main), or compare n with
   I_sc-equivalent quantities P2.5 chooses; the principle is the same.

3. Agreement ratio:

   ```
   r = I_main / I_main,exp
   ```

   r ≈ 1 when both panels see the same sun and the main panel is healthy. A slow fall of r means dust on the main
   panel; a sudden drop means shading of the main panel only; r ≈ 1 while the twin residual is large means both
   panels see less sun than the weather says (clouds, or shading of both). A main reading whose r disagrees with
   the reference while its signature is valid is the forgery case of FR-REF-02.

The temperature terms are deliberately small: α_Isc = 0.05 %/°C, so even a 40 °C error in a temperature reading
(sensor fault or forgery) moves the expectation by only 2 %. Irradiance dominates, which is what makes Isc a good
witness.

**Missing values** (message spec "Missing measurements"). A missing **temperature** moves the result by only
α_Isc per °C, so the twin's weather-based cell temperature (§5.3) stands in for T_c, at a cost of about 1 % at
worst. A missing **current or voltage** on either panel means r cannot be computed: the step is **not checked**
(SR-22), never passed, and never treated as zero.

**Pairing.** r compares one main reading with one reference reading of the same moment. Clouds change the light in
seconds, so the two must be close in time; the pairing window is open (§13 Q13).

Acceptance band (proposal for P2.5): |r − 1| ≤ 0.03 on clean days, from κ's ±1 % (§7.2), the sensors' ±0.5 %
(§11) and the remaining model mismatch. P2.5 sets the final threshold from clean-day runs (E-25).

### 8.3 Worked example (10 W ↔ 100 W)

Conditions: both panels receive G_eff = 800 W/m². The main panel's cells are at 50.0 °C, the shorted reference's at
53.5 °C (it runs 3.5 °C warmer, §5.2). PWM controller, V_pv,main = 13.5 V. The DS18B20s read the back of each panel,
ΔT_cond × 0.8 = 2.4 °C below the cells.

| Step | Quantity | Value |
|---|---|---|
| Readings | T_m,main, T_m,ref | 47.6 °C, 51.1 °C |
| Reading (simulated physics) | I_ref (reference, shorted through 0.1 Ω) | 0.5033 A |
| 1 | n₀ = 0.5033 / 0.62 | 0.8118 |
| 1 | T_c,ref = 51.1 + 3.0 × 0.8118 | 53.54 °C |
| 1 | n = 0.5033 / (0.62 × (1 + 0.0005 × 28.54)) | **0.8003** (≈ 800 W/m²) |
| 2 | T_c,main = 47.6 + 3.0 × 0.8003 | 50.0 °C |
| 2 | I_main,exp = 0.985 × 5.90 × 0.8003 × (1 + 0.0005 × 25.0) | **4.709 A** |
| 3, clean main panel | I_main = 4.716 A → r | **1.001** |
| 3, main panel 5 % soiled | I_main = 4.480 A → r | **0.951** |
| Contrast: raw power | P_ref = I_ref² × 0.1 Ω; P_main = 13.5 V × I_main | 0.025 W vs 63.7 W |

By hand: the reference says "80 % sun"; 80 % of the main panel's rated 5.90 A, times κ and a 1.25 % temperature
gain, is 4.71 A; the main panel gives 4.72 A, so the two agree within 0.1 %. With 5 % dust on the main panel only,
the ratio falls to 0.95, outside the ±0.03 band: a fault on the main panel, which the reference proves is not
missing sunlight.

The snippet below recomputes the table with the simulator's single-diode model. Run it from the repo root with
`uv run python -` and paste the code, or save it under your scratch folder; it needs only pvlib.

```python
"""Worked example of the 10 W <-> 100 W Isc normalisation (docs/design/physics.md section 8.3)."""

from pvlib import pvsystem
from pvlib.ivtools.sdm import fit_desoto_batzelis

ALPHA = 0.0005  # alpha_Isc, 1/degC (both panels)
PANELS = {  # PLACEHOLDER datasheet values, section 4
    "main": dict(v_mp=18.0, i_mp=5.56, v_oc=22.0, i_sc=5.90),
    "ref": dict(v_mp=18.0, i_mp=0.56, v_oc=21.6, i_sc=0.62),
}
R_SHUNT_REF = 0.1  # ohm, reference panel shorted through its shunt (D1)
KAPPA = 0.985  # twin's PWM current factor I(V_batt)/Isc, section 7.2
DT_COND = 3.0  # back-of-module to cell gap at 1000 W/m2, degC


def iv(panel: str, g_eff: float, t_cell: float):
    """Single-diode parameters of one panel at (G_eff, T_c): the simulator's model (section 6)."""
    d = PANELS[panel]
    p = fit_desoto_batzelis(alpha_sc=ALPHA * d["i_sc"], beta_voc=-0.0030 * d["v_oc"], **d)
    return pvsystem.calcparams_desoto(
        g_eff,
        t_cell,
        p["alpha_sc"],
        p["a_ref"],
        p["I_L_ref"],
        p["I_o_ref"],
        p["R_sh_ref"],
        p["R_s"],
    )


def reference_current(g_eff: float, t_cell: float) -> float:
    """Shorted reference panel: solve I = f(V) with V = I * R_shunt (fixed-point, converges fast)."""
    params = iv("ref", g_eff, t_cell)
    i = 0.0
    for _ in range(20):
        i = float(pvsystem.i_from_v(i * R_SHUNT_REF, *params))
    return i


def main_current(g_eff: float, t_cell: float, v_pv: float) -> float:
    """Main panel held at v_pv by the PWM controller."""
    return float(pvsystem.i_from_v(v_pv, *iv("main", g_eff, t_cell)))


def normalise(i_ref: float, t_m_ref: float) -> tuple[float, float]:
    """Irradiance fraction n = G_eff / 1000 seen by the reference panel, and its cell temperature."""
    n = i_ref / PANELS["ref"]["i_sc"]  # first guess, temperature not yet corrected
    t_c_ref = t_m_ref + DT_COND * n
    n = i_ref / (PANELS["ref"]["i_sc"] * (1 + ALPHA * (t_c_ref - 25)))
    return n, t_c_ref


def expected_main(n: float, t_m_main: float) -> float:
    """Main-panel current expected from the reference's irradiance fraction (PWM mode)."""
    t_c_main = t_m_main + DT_COND * n
    return KAPPA * PANELS["main"]["i_sc"] * n * (1 + ALPHA * (t_c_main - 25))


if __name__ == "__main__":
    # Same sky for both panels: G_eff = 800 W/m2. Shorted reference runs 3.5 degC warmer (section 5.2).
    G, T_C_MAIN, T_C_REF, V_PV = 800.0, 50.0, 53.5, 13.5
    t_m_main = T_C_MAIN - DT_COND * G / 1000  # what the DS18B20s read
    t_m_ref = T_C_REF - DT_COND * G / 1000

    i_ref = reference_current(G, T_C_REF)
    i_main_clean = main_current(G, T_C_MAIN, V_PV)
    i_main_dusty = main_current(G * 0.95, T_C_MAIN, V_PV)  # 5 % soiling on the main panel only

    n, t_c_ref = normalise(i_ref, t_m_ref)
    i_exp = expected_main(n, t_m_main)

    print(f"DS18B20 readings: main {t_m_main:.1f} C, reference {t_m_ref:.1f} C")
    print(f"reference current (shorted)  I_ref       = {i_ref:.4f} A")
    print(f"reference cell temperature   T_c,ref     = {t_c_ref:.2f} C")
    print(f"irradiance fraction          n           = {n:.4f}  -> G_eff ~ {1000 * n:.0f} W/m2")
    print(f"expected main current        I_main,exp  = {i_exp:.4f} A")
    print(f"clean main panel:  I_main = {i_main_clean:.4f} A   r = {i_main_clean / i_exp:.4f}")
    print(f"dusty main panel:  I_main = {i_main_dusty:.4f} A   r = {i_main_dusty / i_exp:.4f}")
    print(f"raw power: reference {i_ref**2 * R_SHUNT_REF:.4f} W, main {V_PV * i_main_clean:.1f} W")
```

Expected output (pvlib 0.16.1):

```
DS18B20 readings: main 47.6 C, reference 51.1 C
reference current (shorted)  I_ref       = 0.5033 A
reference cell temperature   T_c,ref     = 53.54 C
irradiance fraction          n           = 0.8003  -> G_eff ~ 800 W/m2
expected main current        I_main,exp  = 4.7093 A
clean main panel:  I_main = 4.7156 A   r = 1.0013
dusty main panel:  I_main = 4.4802 A   r = 0.9513
raw power: reference 0.0253 W, main 63.7 W
```

If the panels are replaced (P5.8) and the two do not share N_s and cell type, κ and α differ per panel: use each
panel's own α_Isc in steps 1 and 2 and recompute κ from the main panel's curve.

### 8.4 V/I/P consistency check

The Sensor interface (C3, `trusttwin.common.sensing.SensorSample`) and message format v1 (C1) carry `power_w`, the
INA226's own power register, next to `voltage_v`, `current_a` and `temperature_c` (§13 Q12, answered). Two checks
for P2.5:

1. **Arithmetic:** |P − V × I| ≤ tolerance from the sensor resolutions (§11). The INA226 computes P from its own
   V and I, so a mismatch means the payload was built by something other than the sensor (a forgery that changed one
   field) or the firmware is broken. Exception: during PWM throttling the averages of V, I and P are not consistent
   (mean of a product ≠ product of means), so the check is skipped on controller-limited steps (§7.3).
2. **Physical voltage:** in PWM mode the main panel's voltage must sit between V_batt,min (§10) and Voc at T_c,main;
   the reference's voltage must equal I_ref × R_shunt,ref within the shunt tolerance (≈ 0.06 V at full sun). A
   reference reading showing volts across a shorted panel is impossible and is flagged.

## 9. Fault models

Four faults, named as in the experiment config (C14, `experiments/configs/_example.yaml`). Every fault has a `site`,
a `panel` (`main` or `reference`) and a start (`start_day` or `start_s`, run-relative). Three faults change the
**physics** (what the panel really does); the sensor fault changes only **what is reported**. P2.4 implements them;
the parameter names below are C14's where C14 has them, and marked **proposal** where this spec needs one C14 does
not yet have (P2.4 and the C14 owner decide). Ground truth goes to the labels file only (hard rule 1).

Summary of what each fault looks like to the detectors (PWM mode, main panel faulted):

| Fault | Twin residual (current) | Reference ratio r (§8) | Voltage | Signature |
|---|---|---|---|---|
| Dust | slowly more negative, days | slowly below 1 | almost unchanged | slow, monotonic, both checks agree |
| Shading, main only | sudden drop for the duration | sudden drop | almost unchanged | sudden, short, both checks agree |
| Shading, both panels | sudden drop | stays ≈ 1 | almost unchanged | twin sees it, reference does not (FR-REF-04) |
| Series resistance | small, then grows with current | below 1 | panel V fixed by battery | grows with irradiance; at night nothing |
| Sensor stuck | wrong in a pattern: flat line | flat line vs moving reference | flat | zero variance while the sun moves |
| Sensor bias | constant offset from onset | constant offset | depends on channel | step at onset, then constant; V/I/P stays consistent |

### 9.1 Dust (soiling)

C14: `{type: dust, site, panel, start_day, rate_per_day}`, example `rate_per_day: 0.005`.

Dust reduces the light reaching the cells by a transmission factor S applied to all irradiance components (§6.2):

```
S(t) = max(S_min, 1 − rate_per_day × days_since_start)
```

| Parameter | Value / range | Unit | Note |
|---|---|---|---|
| `rate_per_day` | 0.005 (range 0.001–0.010) | 1/day | `PLACEHOLDER` range: soiling losses of roughly 0.1–1 %/day are commonly quoted for arid and desert sites; no source has been checked for our three sites yet (§13). Use the range in experiments, not one value. |
| `S_min` (**proposal**) | 0.50 | — | floor, so a months-long run does not reach zero |
| `reset_on_clean` (**proposal**) | true | — | a cleaning decision (P4.1) or a rain event sets S back to 1 |

Physical effect: Isc and the PWM current fall in proportion to S (a 5 % dust layer → ≈ 5 % less current, §8.3);
Voc falls only logarithmically (< 1 % for 5 % dust). The reference panel is assumed clean by design; a dust fault
configured on `panel: reference` is allowed and models a neglected witness (the reference then under-reports the
sun and every main reading looks too high).

Not modelled: dust storms as a step loss. **Proposal** for P2.4: an optional `storm_loss` (fraction) at
`start_s`, which the Open-Meteo dust-storm forecast (P4.1) can be scored against.

### 9.2 Shading

C14: `{type: shading, site, panel, start_s, duration_s, loss, reference_also}`, example
`loss: 0.4, duration_s: 1800, reference_also: false`.

Default model (**uniform shading**): for the duration, the shaded panel's effective irradiance is scaled down:

```
G_eff,shaded = G_eff × (1 − loss × w(t))
```

w(t) is 1 inside the shading window and ramps linearly from 0 to 1 over `ramp_s` (**proposal**, default 60 s) at the
start and back at the end, so a shadow edge moving over the panel is not a step. With `reference_also: true` the
same `loss` and w(t) apply to the reference panel (one shading event, both panels: FR-REF-04's case).

| Parameter | Value / range | Unit |
|---|---|---|
| `loss` | 0.4 (range 0.1–0.9) | — (fraction of G_eff removed) |
| `duration_s` | 1800 (range 300–14 400) | s |
| `ramp_s` (**proposal**) | 60 | s |
| `reference_also` | false | — |

Detail not in the default model, for P2.4 to decide: real partial shading darkens a few cells, not the whole panel.
A 36-cell panel usually has two bypass diodes (two substrings of 18 cells). When one substring is shaded enough for
its bypass diode to conduct, the panel's voltage drops to about half (≈ 10 V at 50 °C), **below the battery
voltage**, so under PWM the current collapses almost to zero rather than falling by `loss`. P2.4 may add a
`substrings` mode with a per-substring single-diode solve; the uniform model is the minimum.

### 9.3 Series resistance

C14: `{type: series_resistance, site, panel, start_day, added_ohm}`, example `added_ohm: 0.5`.

Models a corroded connector, a loose terminal or a damaged cable: `added_ohm` is added to R_s after
`calcparams_desoto` (§6.3), from the start to the end of the run.

| Parameter | Value / range | Unit |
|---|---|---|
| `added_ohm` | 0.5 (range 0.1–2.0) | Ω |

Effect at 800 W/m², T_c = 50 °C, PWM at 13.5 V (100 W panel, §6.1 parameters):

| `added_ohm` | Current at 13.5 V | vs clean | Pmp (if MPPT) |
|---|---|---|---|
| 0 | 4.716 A | 1.000 | 73.2 W |
| 0.25 | 4.682 A | 0.993 | 68.3 W |
| 0.5 | 4.585 A | 0.972 | 63.4 W |
| 1.0 | 3.980 A | 0.844 | 54.2 W |
| 2.0 | 2.626 A | 0.557 | 38.7 W |

Isc and Voc stay almost unchanged. Note the shape: under PWM the panel works on the flat part of its I–V curve, so
a small added resistance barely shows (0.5 Ω → −2.8 %, within reach of the twin's own error on hot days), and the
loss grows sharply once the extra voltage drop I × added_ohm pushes the operating point past the knee. Under MPPT
the same fault shows directly as lost power. P3.1 should expect series resistance below ≈ 0.5 Ω to be hard to tell
from dust under PWM; its distinguishing feature is that the loss grows with current (midday) and does not grow day
by day.

### 9.4 Sensor faults (stuck, bias, missing)

C14: `{type: sensor, site, panel, start_day, mode}`, `mode` is `stuck`, `bias` or `missing` (`missing` added by the
gate P0 review, 15 Dec 2026). The physics is unchanged; the
fault acts on the sensor model of §11, before the node builds its message.

| Parameter | Value / range | Unit | Note |
|---|---|---|---|
| `mode` | `stuck`, `bias` or `missing` | — | C14 |
| `channel` (**proposal**) | `current` (or `voltage`, `temperature`, `all`) | — | which measured quantity fails; default `current` |
| `offset` (**proposal**, bias) | e.g. +0.2 A, +0.5 V, +5 °C | channel unit | added to the true value |
| `gain` (**proposal**, bias) | e.g. 0.95 | — | multiplies the true value; default 1 |

- **Stuck:** the channel reports the value it had at onset, forever. Physical cause: a frozen ADC, a crashed sensor
  task re-sending its last value.
- **Bias:** reported = gain × true + offset. Physical cause: shunt resistor drift, a bad thermal contact.
- **Missing:** the channel gives no value (NaN in the `SensorSample`, C3), which the node sends as an empty value
  (message spec "Missing measurements"), never as 0 or the last value. With `channel: current` or `voltage` the
  INA226 does not answer, so voltage, current and power are all missing; `temperature` is the DS18B20 alone.
  Physical cause: an unplugged or shorted sensor, a broken I²C or 1-Wire line (SRS use case 1, alternative b).

A bias is applied to the **measured analogue quantity, before the INA226 computes power**, because that is where a
real sensor fault happens. Power then stays consistent with the reported V and I (§8.4 passes). A forgery that edits
one field of the message breaks that consistency: this is one of the features that separates a sensor fault from an
attack, available because the reading carries the INA226's power (§8.4).

A temperature bias moves the Isc normalisation only by α_Isc per °C (0.05 %/°C, §8.2): a +5 °C bias is a 0.25 %
effect, so temperature faults mostly show in the voltage check (§8.4), not in r.

## 10. Battery, charge controller and load

The power side of each site: the main panel charges a battery through the charge controller, and the battery feeds a
small DC load. The reference panel is not connected to it (D1). P4.8 chooses the real parts; until then everything
here is `PLACEHOLDER`, sized so that the battery is mostly charging in winter and fills on clear summer afternoons.

### 10.1 How much energy the main panel gives

Clear-sky estimate for Cairo with the §6 model (Faiman temperature, 2 m/s wind, 30 °C air in June and 18 °C in
December), panel at 30° tilt:

| Day | POA irradiation | Energy under PWM at 13.5 V | Energy at MPP |
|---|---|---|---|
| 21 June | 6.81 kWh/m² | 541 Wh | 626 Wh |
| 21 December | 4.76 kWh/m² | 377 Wh | 463 Wh |

Real days are lower (haze, dust, clouds); P1.3 reports the PVGIS-based numbers. This sets the scale of the battery
and the load.

### 10.2 Battery

12 V lead-acid (AGM), 40 Ah. Lead-acid is the usual partner of a PWM controller.

| Parameter | Value | Unit | Note |
|---|---|---|---|
| Nominal voltage | 12 | V | |
| Capacity C | 40 | Ah | 480 Wh; C14's `energy.battery_wh` must equal this (gate P0 review: the C14 example's 1200 Wh was replaced) |
| Usable state-of-charge window | 0.5–1.0 | — | 50 % depth of discharge, for lead-acid life |
| Open-circuit voltage V_oc(SOC) | 11.8 + 1.0 × SOC | V | linear: 11.8 V empty, 12.8 V full |
| Internal resistance R_int | 0.02 | Ω | |
| Charge efficiency η_c | 0.85 | — | coulombic and voltage losses lumped |
| Discharge efficiency η_d | 1.0 | — | all losses put on the charge side |
| Absorption voltage V_abs | 14.4 | V | at 25 °C |
| Float voltage V_float | 13.6 | V | at 25 °C |
| Temperature compensation | −0.024 | V/°C | on V_abs and V_float (−4 mV/°C/cell × 6 cells); battery at air temperature |
| Initial SOC | 0.7 | — | config value per run |

State of charge, per step of length Δt (h):

```
SOC(t+Δt) = SOC(t) + ( η_c × I_chg − I_dis ) × Δt / C,   clipped to [0, 1]
```

Terminal voltage while charging in bulk: `V_batt = V_oc(SOC) + I_batt × R_int` (I_batt > 0 charging, < 0
discharging). In bulk (SOC 0.5–0.85) that is about 12.3–12.9 V, so the main panel sits at about 12.5–13.4 V once
the wire and controller drops are added (§6.4); the worked examples use 13.5 V as a round upper value.

### 10.3 Charge controller

Three stages, chosen by state of charge (a simplification of real voltage-driven controllers, stated as such):

| Stage | When | Battery voltage | Current accepted |
|---|---|---|---|
| Bulk | SOC < 0.85 | V_oc(SOC) + I·R_int | all the panel gives |
| Absorption | 0.85 ≤ SOC < 1.0 | held at V_abs | tapers linearly from the panel's full current at SOC 0.85 to C/100 = 0.4 A at SOC 1.0 |
| Float | SOC = 1.0 | held at V_float | the load's current only |

**PWM (default).** Switch closed in bulk: V_pv = V_batt + I_pv × R_wire + V_ctrl (§6.4) and all of I_pv flows. In
absorption and float the controller pulses the switch with duty d = min(1, I_accepted / I_pv(V_pv)); the averages
the main node measures are I = d × I_pv and V = d × V_pv + (1 − d) × Voc. Self-consumption of the controller: 10 mA
from the battery (`PLACEHOLDER`).

Three cases the stage table leaves open, filled by P1.3 and accepted by the gate P0 review:

- **G2:** in absorption or float, if the panel cannot supply what the battery would accept plus the load, the battery
  cannot be held at V_abs / V_float. The switch stays closed and the battery sits at its natural voltage,
  V_oc(SOC) + I × R_int, as in bulk.
- **G3:** "current accepted" in absorption is the battery's charging current; the load and the controller's own draw
  are supplied on top of it.
- **G4:** in float, the panel covers the controller's self-consumption as well as the load whenever it can, so the
  10 mA does not pull SOC just below 1.0 every step and make the controller flicker between float and absorption.

**MPPT (parameter).** The panel sits at its MPP; the battery receives P_batt = η_mppt × P_mp with η_mppt = 0.95,
limited by the same stage rules; the panel moves off its MPP (towards Voc) when the battery cannot take all of it.

### 10.4 Load

A DC load fed from the battery, in local time (`Africa/Cairo`, §2). This profile is named `small_home`, the value
of C14's `energy.load_profile`, and is the only one defined. **G7 (from P1.3, accepted):** each part draws constant
power, so its current is P / V_batt.

| Part | Power | Hours (local) | Energy/day |
|---|---|---|---|
| Router / small communications | 8 W | 00:00–24:00 | 192 Wh |
| LED lights | 20 W | 18:00–23:00 | 100 Wh |
| The two nodes (ESP32-S3 + sensors) | 2 × 0.5 W | 00:00–24:00 | 24 Wh |
| **Total** | | | **316 Wh** |

With this load the battery charges on clear winter days only barely (377 Wh in, 316 Wh out before losses) and
fills on clear summer afternoons, so both the bulk and the throttled cases of §7.3 occur in every year of weather.

Protection (low-voltage disconnect): the load is switched off when SOC falls to 0.5 and back on at 0.6. Energy the
load wanted but did not get is counted as **unserved energy** (the metric of FR-ENG-01). The nodes are on the same
battery; whether they are exempt from the disconnect (they must keep reporting) is a P4.8 decision, flagged in §13.

### 10.5 Per-step energy balance

Per step, with all powers averaged over the step:

```
P_pv,delivered  =  P_wire + P_ctrl + P_batt,in + P_load,served + P_ctrl,self
```

- P_pv,delivered = V_pv × I (the averages the node measures, product taken on the true waveform, i.e. d × V_pv,on ×
  I_pv,on under PWM);
- P_wire = I² × R_wire (switch closed), P_ctrl = V_ctrl × I;
- P_batt,in: power into the battery's terminals; the SOC change uses η_c on the charge part;
- energy the panel could have given but the controller refused is **curtailed**, reported separately, and is not a
  loss inside the balance.

The simulator checks that this balance closes to within 10⁻⁹ relative at every step (FR-SIM-02's test), and logs
SOC, stage, d, curtailed and unserved energy per step.

Two readings of "averaged over the step", from P1.3 and accepted by the gate P0 review:

- **G8:** curtailed power is (1 − d) × V_on × I_on, what the panel would have given at the switch-on point during the
  off part of the PWM cycle; reported only, outside the balance.
- **G9:** every step is solved once, at the step's weather and the SOC it starts with, and those values are held for
  the whole step.

## 11. Sensors

How the simulator turns true values (§6.6) into what each node reports. P0.8 picks the real parts and settings;
these are the placeholders and the model P1.3 and P1.8 must implement.

### 11.1 INA226 current and voltage sensor (one per node)

The INA226 measures the voltage across a shunt resistor (current) and the bus voltage, and computes power from the
two internally.

| Parameter | Main node | Reference node | Unit | Note |
|---|---|---|---|---|
| Shunt R_shunt | 0.01 | 0.1 | Ω | `PLACEHOLDER`; reference value fixed by D1's short circuit |
| Shunt voltage full scale | ±81.92 | ±81.92 | mV | INA226 datasheet |
| Current full scale = 81.92 mV / R_shunt | 8.19 | 0.819 | A | |
| 1.25 × Isc_stc (sizing rule §4) | 7.38 | 0.78 | A | fits |
| Isc at 1400 W/m², 65 °C (edge-of-cloud) | ≈ 8.4 | ≈ 0.89 | A | **saturates both**, briefly; see note |
| Shunt-voltage LSB | 2.5 | 2.5 | µV | datasheet |
| Current resolution (2.5 µV / R_shunt) | 0.25 | 0.025 | mA | |
| Bus voltage range, LSB | 0–36, 1.25 | 0–36, 1.25 | V, mV | |
| Shunt power at Isc_stc | 0.35 | 0.04 | W | choose a shunt rated ≥ 1 W |
| Averaging | 16 samples | 16 samples | — | `PLACEHOLDER` |

Note on saturation: edge-of-cloud enhancement can push irradiance above 1300 W/m² for seconds to minutes. With these
shunts both channels clip briefly. The simulator models the clip (reported current = full scale), so P2.5 sees it;
P0.8 may choose a smaller shunt (for example 0.08 Ω on the reference, full scale 1.02 A) and must then update
§6.5 and the worked example's R_SHUNT_REF (the result changes by < 0.01 %).

Simulator model per reading (all random draws from the run's seeded generator):

1. Per device, drawn **once per run**: gain error ε_g ~ Normal(0, 0.5 %) (shunt tolerance after calibration and the
   INA226's own ±0.1 %), offset ε_o ~ Normal(0, 2.5 µV) on the shunt voltage.
2. Per reading: shunt voltage = I × R_shunt × (1 + ε_g) + ε_o + noise, noise ~ Normal(0, 2.5 µV / √16).
3. Quantise to the LSB, clip to full scale; current = shunt voltage / R_shunt (the calibration assumes the nominal
   R_shunt, so ε_g survives as a gain error, which is realistic).
4. Bus voltage: V × (1 + Normal(0, 0.1 %) once per run), quantised to 1.25 mV.
5. Power = reported current × reported bus voltage (as the INA226 does), quantised to its power LSB (25 × current
   LSB). It is the sample's and the message's `power_w` (§8.4).

### 11.2 DS18B20 temperature sensor (one per node, on the panel back)

| Parameter | Value | Unit | Note |
|---|---|---|---|
| Accuracy | ±0.5 | °C | datasheet, −10 to +85 °C |
| Resolution | 0.0625 | °C | 12-bit |
| Conversion time | 750 | ms | 12-bit |
| Module thermal time constant τ | 420 | s | `PLACEHOLDER`, a few minutes for a framed glass panel |

Simulator model: the back-of-panel temperature follows the steady-state T_m (§5.2, §5.4) through a first-order lag
with time constant τ (this is one more detail the twin does not have); per device a fixed offset drawn once per run
from Uniform(−0.5, +0.5) °C; quantised to 0.0625 °C. **G5 (from P1.3, accepted):** the lag starts at the
steady-state value of the first step, as if the panel had been in those conditions for a while.

### 11.3 Missing values

What a node sends when a sensor does not answer is defined by the message spec (P0.3, C1): an empty value, signed.
The simulator produces it with the sensor fault's `missing` mode (§9.4), the sensor-unplugged scenario (SRS use
case 1, alternative b).

## 12. Parameter summary

Every number a later task needs, in one place. "P" = `PLACEHOLDER` (replace when the part is chosen); "M" = model
constant (change only with a reason in the PR); "C" = per-experiment config value (C14). Config key names are P1.3's
to choose; the values and units are fixed here.

| Group | Parameter | Main | Reference | Unit | Kind | § |
|---|---|---|---|---|---|---|
| Site | tilt β (cairo / aswan / alexandria) | 30 / 24 / 31 | same | ° | M | 3.1 |
| Site | surface azimuth | 180 | 180 | ° | M | 3.1 |
| Site | albedo ρ | 0.25 | 0.25 | — | P | 3.1 |
| Weather | module height, wind exponent | 1.5, 1/7 | same | m, — | M | 5.1 |
| Panel | Pmp_stc | 100 | 10 | W | P | 4 |
| Panel | Vmp_stc / Imp_stc | 18.0 / 5.56 | 18.0 / 0.56 | V / A | P | 4 |
| Panel | Voc_stc / Isc_stc | 22.0 / 5.90 | 21.6 / 0.62 | V / A | P | 4 |
| Panel | N_s | 36 | 36 | — | P | 4 |
| Panel | α_Isc / β_Voc / γ_Pmp | +0.05 / −0.30 / −0.40 | same | %/°C | P | 4 |
| Panel | NOCT | 45 | 45 | °C | P | 4, 5.3 |
| Panel | area | 0.67 | 0.09 | m² | P | 4 |
| Temperature | Faiman u0 / u1 | 25.0 / 6.84 | same | W/(m²K) / W·s/(m³K) | M | 5.2 |
| Temperature | back-of-module gap ΔT_cond | 3 | 3 | °C at 1000 W/m² | M | 5.4 |
| Temperature | DS18B20 lag τ | 420 | 420 | s | P | 11.2 |
| Optics | IAM physical n / K / L | 1.526 / 4 / 0.002 | same | — / m⁻¹ / m | M | 6.2 |
| Wiring | R_wire / V_ctrl | 0.05 / 0.2 | — | Ω / V | P | 6.4 |
| Twin | κ (PWM current factor) | 0.985 | — | — | M | 7.2 |
| Twin | controller-limited threshold | V_abs(T_a) − 0.2 | — | V | M | 7.3 |
| Reference check | agreement band \|r − 1\| | ≤ 0.03 (proposal) | — | — | M | 8.2 |
| Fault | dust `rate_per_day` | 0.001–0.010 (0.005) | — | 1/day | C | 9.1 |
| Fault | dust `S_min` | 0.50 | — | — | M | 9.1 |
| Fault | shading `loss` / `duration_s` / `ramp_s` | 0.1–0.9 / 300–14 400 / 60 | same | — / s / s | C | 9.2 |
| Fault | series resistance `added_ohm` | 0.1–2.0 (0.5) | — | Ω | C | 9.3 |
| Fault | sensor `mode` / `channel` / `offset` / `gain` | stuck, bias, missing / current / — / 1 | same | — | C | 9.4 |
| Battery | type, C | AGM lead-acid, 40 | — | Ah | P | 10.2 |
| Battery | V_oc(SOC) | 11.8 + 1.0 × SOC | — | V | P | 10.2 |
| Battery | R_int / η_c / η_d | 0.02 / 0.85 / 1.0 | — | Ω / — / — | P | 10.2 |
| Battery | V_abs / V_float / compensation | 14.4 / 13.6 / −0.024 | — | V / V / V/°C | P | 10.2 |
| Battery | SOC window / initial SOC | 0.5–1.0 / 0.7 | — | — | P / C | 10.2 |
| Controller | type | PWM (MPPT option, η 0.95) | — | — | C | 10.3 |
| Controller | stage thresholds (SOC) | bulk < 0.85, float at 1.0 | — | — | M | 10.3 |
| Controller | self-consumption | 10 | — | mA | P | 10.3 |
| Load | router / lights / nodes | 8 W 24 h / 20 W 18–23 h / 1 W 24 h | — | — | P | 10.4 |
| Load | disconnect / reconnect SOC | 0.5 / 0.6 | — | — | P | 10.4 |
| Sensor | R_shunt | 0.01 | 0.1 | Ω | P | 11.1 |
| Sensor | INA226 averaging | 16 | 16 | samples | P | 11.1 |
| Sensor | current gain error σ (per run) | 0.5 | 0.5 | % | M | 11.1 |
| Sensor | bus voltage gain error σ (per run) | 0.1 | 0.1 | % | M | 11.1 |
| Sensor | DS18B20 offset (per run) | Uniform ±0.5 | same | °C | M | 11.2 |

Single-diode reference parameters (§6.1) are not listed: they are derived from the panel rows at start-up and must
not be stored as separate config.

## 13. Open questions for downstream tasks

Items this spec could not settle, each with the task that should. None blocks P1.3 or P1.6 from starting. The
gate P0 review (15 Dec 2026) marked the ones answered since; they stay listed for the record.

| # | Question | Who | Why it matters |
|---|---|---|---|
| Q1 | Should the main node's message carry the charge-controller state (bulk / absorption / float, or duty d)? Today the twin infers it from the panel voltage (§7.3). **Answered (P0.3):** not in v1; the message spec lists it as an additive field for later (P1.6, P4.2), and §7.3's one-sided check covers the forgery case. | P0.3 (C1), P1.6 | A field would make the controller-limited rule exact, but it is device-reported and therefore forgeable. |
| Q2 | Close the detection gap while the battery is full: accept it, size a larger load, or add a dump load so the panel stays in bulk? | P4.8, P4.2 | No fault or forgery detection on the main panel on controller-limited steps (§7.3). |
| Q3 | Shunt values: keep 0.01 Ω / 0.1 Ω (brief clipping above ≈ 1300 W/m²) or take smaller ones? **Answered (P0.8):** keep 0.01 Ω / 0.1 Ω; revisit with the real parts in P5.8. | P0.8 | Clipping hides edge-of-cloud peaks; a change updates §6.5, §8.3's snippet and §11.1. |
| Q4 | Are the nodes exempt from the load disconnect (they must keep reporting)? Do they run from the site battery at all? | P4.8 | Changes the load and what happens to telemetry on a flat battery. |
| Q5 | Substring (bypass-diode) shading model, in addition to uniform shading? | P2.4 | Under PWM, one bypassed substring drops the panel below battery voltage and the current collapses (§9.2): a strong, realistic signature. |
| Q6 | The **proposal** parameters (`S_min`, `reset_on_clean`, `storm_loss`, `ramp_s`, `channel`, `offset`, `gain`): accept into C14? | P2.4, C14 owner (P0.1 → P4.7) | The experiment config needs names for them before P2.4's tests. |
| Q7 | Soiling-rate range for Cairo, Aswan and Alexandria: find a published source and narrow 0.1–1 %/day. | P2.4 (or P3.7) | Drives the dust experiments and the soiling forecast (E-24). |
| Q8 | Final agreement band for r and its dependence on irradiance (low sun, high angle of incidence). | P2.5 | §8.2's ±0.03 is a proposal from the noise budget. |
| Q9 | Check pvlib's sun position against PVGIS `H_sun` (within 1° above 5° elevation) and the column names on the real files. **Answered (P1.3):** at most 0.44° at all three sites, tested on the real files in CI. | P1.3 | The weather files were not downloaded while this spec was written; §3.2 follows `data/README.md`. |
| Q10 | Hourly → `timestep_s`: clear-sky-index interpolation as §3.4 recommends, and whether to add seeded sub-hourly cloud noise. **Answered (P1.3):** clear-sky-index interpolation (with G6); no sub-hourly cloud noise yet. | P1.3 | Sets how realistic the fast dynamics are for CUSUM and the reference check. |
| Q11 | Replace every `PLACEHOLDER` with the chosen parts' datasheets and rerun §8.3's snippet. | P5.8 (panels, sensors), P4.8 (power side) | Hard rule 8 and NFR-SAF-02 depend on real ratings. |
| Q12 | Add the INA226's power register to the sensor sample and the message (`power_w`)? C3 (P0.7) has only V, I and temperature. **Answered (P0.3, P1.2):** `power_w` is in C1 and C3. | P0.3 (C1), C3 owner (P0.7) | Without it the V/I/P arithmetic check (§8.4) and the sensor-fault vs forgery feature (§9.4) are lost. |
| Q13 | Pairing window for r: how close in time a main and a reference reading must be to be compared, and what happens to a reading with no partner. | P2.5 | Clouds change the light in seconds; an unpaired or badly paired reading is not checked (§8.2), never passed. |
