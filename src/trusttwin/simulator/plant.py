"""Run a clean simulated day and write it out (task P1.3).

`simulate()` computes everything for the run in one pass: weather, panels, the power side and the
sensors, for every configured site. The result answers two questions per device and step time:

- `sample(identity, ts_ms)`: what the node's sensors report, as a `SensorSample` (contract C3). This
  is what P1.2's simulated Sensor wraps and the Python devices (P1.4) publish.
- `truth(identity, ts_ms)`: the true physical values before the sensors. The hardware bridge (P1.8)
  feeds these into the emulated INA226, which adds its own quantisation.

Neither carries any label. Labels go to their own file (`labels.py`), never into readings
(FR-SIM-04, hard rule 1). The simulator never reads the wall clock: step times come from the start
date and the timestep, and time is int milliseconds UTC like the Clock (C3).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pvlib
from numpy.typing import NDArray

from trusttwin.common import DEVICE_IDS, DeviceIdentity, SensorSample
from trusttwin.simulator.config import Experiment
from trusttwin.simulator.labels import labels_path, run_record, write_labels
from trusttwin.simulator.panel import (
    PanelModel,
    back_temperature,
    cell_temperature,
    module_wind,
    shorted_current,
)
from trusttwin.simulator.params import Load, ParameterError, Plant
from trusttwin.simulator.power import PowerStep, PowerSystem
from trusttwin.simulator.sensors import Readings, device_rng, read_sensors
from trusttwin.simulator.weather import (
    SiteWeather,
    load_hourly,
    pvgis_file,
    site_weather,
    step_times,
)

# Spec gaps P1.3 filled with assumptions. G1-G9 were accepted into the physics spec by the gate P0
# review (15 Dec 2026); G10 is physics Q4, still a P4.8 decision.
ASSUMPTIONS = ("G10",)
READINGS_FILE, TRUTH_FILE, RUN_FILE = "readings.csv", "plant-truth.csv", "run.json"


@dataclass(frozen=True, slots=True)
class TrueState:
    """A device's true physical values at one step (before any sensor)."""

    voltage_v: float
    current_a: float
    cell_temp_c: float
    back_temp_c: float


@dataclass(frozen=True, slots=True)
class DeviceTrace:
    voltage_v: NDArray[np.float64]
    current_a: NDArray[np.float64]
    cell_temp_c: NDArray[np.float64]
    back_temp_c: NDArray[np.float64]
    readings: Readings


@dataclass(frozen=True, slots=True)
class SiteTrace:
    weather: SiteWeather
    wind_module: NDArray[np.float64]
    power: tuple[PowerStep, ...]
    devices: dict[str, DeviceTrace]


@dataclass(frozen=True)
class PlantDay:
    experiment: Experiment
    plant: Plant
    times_ms: tuple[int, ...]
    sites: dict[str, SiteTrace]
    weather_sha256: dict[str, str]

    def _index(self, ts_ms: int) -> int:
        """Step times are exact; a time between steps is a caller error (P1.2 sets the policy)."""
        first, step = self.times_ms[0], self.experiment.timestep_ms
        k, rest = divmod(ts_ms - first, step)
        if rest or not 0 <= k < len(self.times_ms):
            raise KeyError(f"{ts_ms} is not a step time of this run")
        return k

    def sample(self, identity: DeviceIdentity, ts_ms: int) -> SensorSample:
        k = self._index(ts_ms)
        r = self.sites[identity.site_id].devices[identity.device_id].readings
        return SensorSample(
            voltage_v=float(r.voltage_v[k]),
            current_a=float(r.current_a[k]),
            power_w=float(r.power_w[k]),
            temperature_c=float(r.temperature_c[k]),
        )

    def truth(self, identity: DeviceIdentity, ts_ms: int) -> TrueState:
        k = self._index(ts_ms)
        d = self.sites[identity.site_id].devices[identity.device_id]
        return TrueState(
            voltage_v=float(d.voltage_v[k]),
            current_a=float(d.current_a[k]),
            cell_temp_c=float(d.cell_temp_c[k]),
            back_temp_c=float(d.back_temp_c[k]),
        )


def simulate(experiment: Experiment, plant: Plant, weather_dir: Path) -> PlantDay:
    """Simulate every configured site over the run. Deterministic for the same inputs and seed."""
    _check_battery(experiment, plant)
    times = step_times(plant.simulation.start_date, experiment.steps, experiment.timestep_ms)
    demand = load_demand(times, plant.load)
    sites, hashes = {}, {}
    for name in experiment.sites:
        path = pvgis_file(weather_dir, name, plant)
        weather = site_weather(load_hourly(path), name, plant, times)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        sites[name] = _simulate_site(name, weather, demand, plant, experiment)
    times_ms = tuple(int(t.value // 1_000_000) for t in times)
    return PlantDay(experiment, plant, times_ms, sites, hashes)


def _check_battery(experiment: Experiment, plant: Plant) -> None:
    """A config's battery_wh must be the plant's battery: two sizes must never compete (§10.2)."""
    if experiment.battery_wh is None:
        return
    plant_wh = plant.battery.capacity_ah * plant.battery.nominal_v
    if abs(experiment.battery_wh - plant_wh) > 1e-6:
        raise ParameterError(
            f"energy.battery_wh is {experiment.battery_wh:g} Wh but the plant battery is "
            f"{plant_wh:g} Wh (physics.md §10.2); a per-run battery size is P4.2's"
        )


def load_demand(times: pd.DatetimeIndex, load: Load) -> NDArray[np.float64]:
    """Load power wanted at each step, by local wall-clock time (§10.4, Africa/Cairo with DST).

    Every part, the nodes' 1 W included, is one load and goes off together at the low-voltage
    disconnect: assumption G10. Whether the nodes are exempt is physics Q4, open for P4.8.
    """
    local = times.tz_convert(ZoneInfo(load.timezone))
    hour = local.hour + local.minute / 60.0 + local.second / 3600.0
    demand = np.zeros(len(times))
    for part in load.parts:
        demand += np.where((hour >= part.start_hour) & (hour < part.end_hour), part.power_w, 0.0)
    return demand


def _simulate_site(
    name: str, weather: SiteWeather, demand: NDArray[np.float64], plant: Plant, exp: Experiment
) -> SiteTrace:
    thermal = plant.thermal
    wind = module_wind(weather.wind_10m, thermal)
    poa = weather.poa_global
    tc = {
        "main": cell_temperature(poa, weather.temp_air, wind, thermal),
        "reference": cell_temperature(
            poa,
            weather.temp_air,
            wind,
            thermal,
            shorted_efficiency=plant.panels.reference.efficiency_stc,
        ),
    }
    tm = {dev: back_temperature(tc[dev], poa, thermal) for dev in DEVICE_IDS}
    main_model = PanelModel(plant.panels.main)
    ref_model = PanelModel(plant.panels.reference)
    r_ref = plant.shunt_ohm("reference")

    power_system = PowerSystem(plant)
    steps: list[PowerStep] = []
    i_ref = np.zeros(exp.steps)
    for k in range(exp.steps):
        g = float(weather.g_eff[k])
        main = main_model.at(g, float(tc["main"][k]))
        steps.append(
            power_system.step(main, float(weather.temp_air[k]), float(demand[k]), exp.timestep_s)
        )
        i_ref[k] = shorted_current(ref_model.at(g, float(tc["reference"][k])), r_ref)

    true_v = {"main": np.array([s.v_main for s in steps]), "reference": i_ref * r_ref}
    true_i = {"main": np.array([s.i_main for s in steps]), "reference": i_ref}
    devices = {}
    for dev in DEVICE_IDS:
        readings = read_sensors(
            device_rng(exp.seed, name, dev),
            plant.shunt_ohm(dev),
            plant.sensors.ina226,
            plant.sensors.ds18b20,
            current_a=true_i[dev],
            voltage_v=true_v[dev],
            back_temp_c=tm[dev],
            timestep_s=exp.timestep_s,
        )
        devices[dev] = DeviceTrace(true_v[dev], true_i[dev], tc[dev], tm[dev], readings)
    return SiteTrace(weather=weather, wind_module=wind, power=tuple(steps), devices=devices)


# -- files ----------------------------------------------------------------------------------------


def write_run(
    day: PlantDay,
    out_dir: Path,
    *,
    config: str,
    git_commit: str,
    dirty: bool,
    plant_sha256: str,
) -> dict[str, Path]:
    """Write readings, the true plant state, run metadata and the labels file into `out_dir`.

    No wall-clock time, host name or absolute path goes into any file, so the same config, plant
    file, weather files, seed, commit and library versions give the same bytes.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    exp = day.experiment
    paths = {
        "readings": out_dir / READINGS_FILE,
        "truth": out_dir / TRUTH_FILE,
        "run": out_dir / RUN_FILE,
        "labels": labels_path(out_dir, exp.experiment),
    }
    _write_lines(paths["readings"], _reading_rows(day))
    _write_lines(paths["truth"], _truth_rows(day))
    meta = {
        "experiment": exp.experiment,
        "config": config,
        "seed": exp.seed,
        "git_commit": git_commit,
        "dirty_worktree": dirty,
        "start_date": day.plant.simulation.start_date.isoformat(),
        "timestep_s": exp.timestep_s,
        "steps": exp.steps,
        "sites": list(exp.sites),
        "plant_file_sha256": plant_sha256,
        "weather_files_sha256": day.weather_sha256,
        "pending_assumptions": list(ASSUMPTIONS),
        "maxima": ratings_report(day),
        "versions": {"pvlib": pvlib.__version__, "numpy": np.__version__, "pandas": pd.__version__},
    }
    paths["run"].write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
    write_labels(paths["labels"], run_record(exp.experiment, config, exp.seed, git_commit), [])
    return paths


def ratings_report(day: PlantDay) -> dict[str, dict[str, float]]:
    """Largest true values next to the limits in the plant file (FR-SIM-01's "ratings" is not yet
    defined, so this reports them and asserts nothing)."""
    out = {}
    ina = day.plant.sensors.ina226
    for name, site in day.sites.items():
        row: dict[str, float] = {}
        for dev in DEVICE_IDS:
            panel = day.plant.panel(dev)
            d = site.devices[dev]
            row[f"{dev}_current_max_a"] = round(float(d.current_a.max()), 6)
            row[f"{dev}_voltage_max_v"] = round(float(d.voltage_v.max()), 6)
            row[f"{dev}_isc_stc_a"] = panel.isc_stc_a
            row[f"{dev}_isc_x1.25_a"] = round(1.25 * panel.isc_stc_a, 6)
            row[f"{dev}_fuse_a"] = panel.fuse_a
            row[f"{dev}_sensor_full_scale_a"] = round(
                ina.shunt_full_scale_v / day.plant.shunt_ohm(dev), 6
            )
        row["main_power_max_w"] = round(max(s.pv_w for s in site.power), 6)
        out[name] = row
    return out


def _reading_rows(day: PlantDay) -> list[str]:
    rows = ["ts_ms,site_id,device_id,voltage_v,current_a,power_w,temperature_c"]
    for k, ts in enumerate(day.times_ms):
        for name, site in day.sites.items():
            for dev in DEVICE_IDS:
                r = site.devices[dev].readings
                rows.append(
                    f"{ts},{name},{dev},{r.voltage_v[k]:.6f},{r.current_a[k]:.6f},"
                    f"{r.power_w[k]:.6f},{r.temperature_c[k]:.4f}"
                )
    return rows


TRUTH_COLUMNS = (
    "ts_ms,site_id,ghi_w_m2,dhi_w_m2,poa_w_m2,g_eff_w_m2,temp_air_c,wind_module_m_s,"
    "main_v,main_i,main_cell_c,main_back_c,ref_v,ref_i,ref_cell_c,ref_back_c,"
    "stage,duty,v_batt,i_batt,soc,load_connected,load_demand_w,load_served_w,unserved_w,"
    "pv_w,wire_w,ctrl_w,batt_in_w,self_w,curtailed_w,balance_residual"
)


def _truth_rows(day: PlantDay) -> list[str]:
    rows = [TRUTH_COLUMNS]
    for k, ts in enumerate(day.times_ms):
        for name, site in day.sites.items():
            w, p = site.weather, site.power[k]
            m, r = site.devices["main"], site.devices["reference"]
            values = [
                w.ghi[k], w.dhi[k], w.poa_global[k], w.g_eff[k], w.temp_air[k], site.wind_module[k],
                m.voltage_v[k], m.current_a[k], m.cell_temp_c[k], m.back_temp_c[k],
                r.voltage_v[k], r.current_a[k], r.cell_temp_c[k], r.back_temp_c[k],
            ]  # fmt: skip
            power = [
                p.duty, p.v_batt, p.i_batt, p.soc_after, int(p.load_connected), p.load_demand_w,
                p.load_served_w, p.unserved_w, p.pv_w, p.wire_w, p.ctrl_w, p.batt_in_w, p.self_w,
                p.curtailed_w, p.balance_residual,
            ]  # fmt: skip
            head = ",".join(f"{v:.9f}" for v in values)
            tail = ",".join(f"{v:.9g}" if isinstance(v, float) else str(v) for v in power)
            rows.append(f"{ts},{name},{head},{p.stage},{tail}")
    return rows


def _write_lines(path: Path, rows: list[str]) -> None:
    path.write_bytes(("\n".join(rows) + "\n").encode("utf-8"))
