"""Plant simulator: 100 W main panel, 10 W reference panel, PVGIS weather, battery and load
(tasks P1.3, P2.4).

Run a clean day with `uv run python -m trusttwin.simulator --config <C14 config>`; see `plant.py`
for `simulate()` and the per-device `sample()` / `truth()` lookups. Plant parameters live in
`plant.yaml` (physics spec placeholders). Ground truth goes to the run's own labels file (C5), never
into readings; detectors never read it. Injected faults (dust, shading, series resistance, sensor
faults) are P2.4.
"""
