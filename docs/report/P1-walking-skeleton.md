# Chapter: Walking skeleton (P1)

Implementation of the skeleton and the simulated hardware. Each P1 task adds its section; the P1 gate checks that
the chapter is complete ([README](README.md)).

## Plant simulator, clean day (P1.3)

**What was built.** A plant simulator (`src/trusttwin/simulator/`) that produces one simulated day at Cairo, Aswan
and Alexandria from real PVGIS weather: what the 100 W main panel and the 10 W reference panel actually do, what
the battery, charge controller and load do with that energy, and what each node's sensors report about it. One
command runs it from a seeded experiment config and writes four files: the readings the devices will sign and
publish, the true physical state of the plant, a run record, and a separate labels file for the ground truth.

**Why.** Until real panels exist (P6), the simulator stands in for the physical site, so everything downstream
(signing, verification, the twin, diagnosis) needs readings that behave like real ones. It follows the physics spec
(P0.6) step by step:
- Hourly weather on a horizontal plane is turned into light on a tilted panel every minute, by interpolating the
  clear-sky index so sunrise and sunset follow the sun.
- Glass reflection and wind cooling are applied.
- Each panel's current–voltage curve is solved where the PWM controller holds it.
- Each sensor's calibration error, noise and resolution are added.

This is deliberately more detailed than the twin's model (P1.6), so the twin is never checked against itself.

Two choices matter for later results:
- **Gaps are refused, not filled.** The weather files contain about 45 hours per site that read zero while the sun
  is high. They are data gaps, not weather, so a day containing one is refused rather than silently repaired.
- **Ground truth stays separate.** It is never mixed into the readings, as hard rule 1 requires.

Ten cases the physics spec leaves open, such as what a panel reports in the dark, are filled by named assumptions
(G1–G10) awaiting review by the physics owner, and in one case by the energy-management task.

**Evidence.**
- **Same seed, same bytes.** Two runs of the same seed write identical files byte for byte, and a test fails when
  the sensor noise is deliberately left unseeded.
- **Matches the spec's known answers.** The panel model reproduces the physics spec's worked example (0.5033 A
  reference, 4.7156 A main).
- **The real day is physically sensible** (2023-06-20, three sites, 1440 one-minute steps):
  - the per-step energy balance closes to within 4.4 × 10⁻¹⁶ (the target is 10⁻⁹);
  - the 316 Wh daily load is fully served;
  - roughly 540–590 Wh of panel energy is available per site, against the spec's 541 Wh clear-sky estimate for Cairo;
  - no current exceeds the sizing margin, the fuses or the sensors' range.

Details and the open assumptions are in the [handoff](../handoff/P1/P1.3.md). These numbers rest on placeholder
parts; P5 reports the experimental results from `experiments/`.
