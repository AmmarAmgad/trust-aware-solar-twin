"""Synthetic PVGIS files for the simulator tests (a helper module: its name has no test_ prefix).

The real PVGIS files are downloaded data (`data/`, gitignored, NFR-DAT-03), so CI has none. These
helpers write small files in the same JSON shape P0.5 downloads: hourly rows at minute :09,
horizontal beam and diffuse from pvlib's clear sky scaled by a fixed factor, a smooth daily
temperature cycle and a constant wind. Everything is computed, nothing random, so the fixture is
deterministic.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib

from trusttwin.simulator.params import Plant

FIRST, LAST = "2023-06-17", "2023-06-23"  # covers the plant file's start date with days to spare


def write_pvgis(
    weather_dir: Path,
    plant: Plant,
    *,
    sites: tuple[str, ...] = ("cairo", "aswan", "alexandria"),
    clearness: float = 0.9,
    zero_hours: tuple[str, ...] = (),
) -> Path:
    """Write `<site>_<first>-<last>.json` for each site; `zero_hours` (UTC, "YYYY-MM-DD HH:09")
    are written as zero irradiance, like the data gaps in the real files."""
    weather_dir.mkdir(parents=True, exist_ok=True)
    first, last = plant.simulation.weather_years
    times = pd.date_range(f"{FIRST} 00:09", f"{LAST} 23:09", freq="h", tz="UTC")
    zeros = {pd.Timestamp(h, tz="UTC") for h in zero_hours}
    for name in sites:
        s = plant.sites[name]
        loc = pvlib.location.Location(s.latitude, s.longitude, altitude=s.altitude_m)
        sun = loc.get_solarposition(times)
        clear = loc.get_clearsky(times, solar_position=sun)
        ghi = clearness * clear["ghi"].to_numpy()
        dhi = np.minimum(ghi, 0.2 * ghi + 20.0 * (ghi > 0))
        hours = (times.hour + times.minute / 60).to_numpy()
        temp = 28.0 + 6.0 * np.sin((hours - 7.0) / 24.0 * 2 * np.pi)
        rows = []
        for k, t in enumerate(times):
            gap = t in zeros
            rows.append(
                {
                    "time": t.strftime("%Y%m%d:%H%M"),
                    "Gb(i)": 0.0 if gap else round(float(ghi[k] - dhi[k]), 2),
                    "Gd(i)": 0.0 if gap else round(float(dhi[k]), 2),
                    "Gr(i)": 0.0,
                    "H_sun": round(max(float(sun["apparent_elevation"].iloc[k]), 0.0), 2),
                    "T2m": round(float(temp[k]), 2),
                    "WS10m": 2.5,
                    "Int": 0.0,
                }
            )
        doc = {
            "inputs": {
                "location": {
                    "latitude": s.latitude,
                    "longitude": s.longitude,
                    "elevation": s.altitude_m,
                },
                "meteo_data": {"year_min": first, "year_max": last},
                "mounting_system": {"fixed": {"slope": {"value": 0}, "azimuth": {"value": 0}}},
            },
            "outputs": {"hourly": rows},
            "meta": {"inputs": {}, "outputs": {}},
        }
        (weather_dir / f"{name}_{first}-{last}.json").write_text(json.dumps(doc), encoding="utf-8")
    return weather_dir


def config(**overrides: object) -> dict[str, object]:
    """A minimal valid C14 config for the simulator."""
    cfg: dict[str, object] = {
        "experiment": "t-clean",
        "seed": 7,
        "systems": ["E"],
        "sites": ["cairo", "aswan", "alexandria"],
        "duration_days": 1,
        "timestep_s": 600,
        "run_path": "python",
    }
    cfg.update(overrides)
    return cfg
