"""Weather for the twin: PVGIS hourly data -> irradiance on the panel plane at each reading's time.

The twin (P1.6) predicts the main panel from the weather alone (physics spec §7). Readings arrive
every few seconds, PVGIS gives one value per hour on a *horizontal* plane (§3.2). For each reading
time this module:

1. Finds the two PVGIS hours around it. If the file has none (a date outside 2019-2023, as in the
   hardware smoke runs or on real boards), the step is marked `no_weather`: the twin then makes no
   claim about it, it never guesses another year's weather.
2. Marks the step `weather_gap` when either of those hours is a PVGIS data gap (zero irradiance with
   the sun above `gap_min_elevation_deg`; P1.3 handoff, Known limits). The simulator refuses such a
   day; the gateway must keep running, so it skips only the steps whose weather uses a bad hour.
3. Interpolates the clear-sky index k = GHI / GHI_clear and the diffuse share DHI / GHI (§3.4),
   taking both only from hours with the sun above `index_min_elevation_deg` (rule G6) and holding
   the nearest valid hour's value elsewhere. Air temperature is interpolated linearly.
4. Recomputes the sun position at the step, DNI with `dni_clear` (§3.3), and transposes to the
   panel plane with the **isotropic** model: simpler than the simulator's Perez on purpose (D3).

The gateway does not import the simulator, so the file reading and resampling are written again
here; the twin differs from the simulator in transposition, temperature and panel model, not in
how it reads the same weather.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
from numpy.typing import NDArray

from trusttwin.gateway.twin_params import Site, TwinParams

DEFAULT_WEATHER_DIR = Path("data/pvgis")
HOUR_S = 3600.0
_EPOCH = pd.Timestamp("1970-01-01", tz="UTC")


@dataclass(frozen=True, slots=True)
class StepWeather:
    """Weather at each requested time, in the order the times were given.

    Values on a `no_weather` step are NaN; on a `weather_gap` step they are computed but must not
    be compared, because they come partly from a bad hour.
    """

    ghi: NDArray[np.float64]  # W/m2 horizontal, resampled (kept for checks and display)
    poa_global: NDArray[np.float64]  # W/m2 on the panel plane, isotropic, no incidence loss
    temp_air: NDArray[np.float64]  # degC, 2 m
    solar_elevation: NDArray[np.float64]  # degrees, apparent
    no_weather: NDArray[np.bool_]
    weather_gap: NDArray[np.bool_]


def pvgis_file(weather_dir: Path, site_id: str, params: TwinParams) -> Path:
    """The P0.5 file for a site, named as `scripts/download_data.py` writes it."""
    first, last = params.weather.weather_years
    return Path(weather_dir) / f"{site_id}_{first}-{last}.json"


def load_hourly(path: Path) -> pd.DataFrame:
    """Read a P0.5 PVGIS file: horizontal GHI and DHI and air temperature, UTC index."""
    if not Path(path).exists():
        raise FileNotFoundError(
            f"{path} not found; download it with `uv run python scripts/download_data.py pvgis`"
        )
    data, *_ = pvlib.iotools.read_pvgis_hourly(str(path))
    # angle=0 in the request: the "poa_*" columns are on the horizontal (physics §3.2).
    return pd.DataFrame(
        {
            "ghi": data["poa_direct"] + data["poa_sky_diffuse"],
            "dhi": data["poa_sky_diffuse"],
            "temp_air": data["temp_air"],
        },
        index=data.index,
    ).astype("float64")


def weather_at(
    hourly: pd.DataFrame, site: Site, params: TwinParams, times_ms: Sequence[int]
) -> StepWeather:
    """Panel-plane weather for one site at the given times (int ms UTC, any order)."""
    times = pd.to_datetime(np.asarray(times_ms, dtype=np.int64), unit="ms", utc=True)
    n = len(times)
    nan = np.full(n, np.nan)
    if n == 0:
        empty = np.zeros(0, dtype=bool)
        return StepWeather(nan, nan, nan, nan, empty, empty)

    hourly = hourly.sort_index()
    x_h = _seconds(hourly.index)
    x = _seconds(times)
    after = np.searchsorted(x_h, x, side="left")  # first hour at or after the step
    before = np.where(
        (after < len(x_h)) & (x_h[np.minimum(after, len(x_h) - 1)] == x), after, after - 1
    )
    inside = (before >= 0) & (after < len(x_h))
    b, a = np.clip(before, 0, len(x_h) - 1), np.clip(after, 0, len(x_h) - 1)
    no_weather = ~inside | (x_h[a] - x_h[b] > HOUR_S)

    location = pvlib.location.Location(site.latitude, site.longitude, altitude=site.altitude_m)
    if no_weather.all():
        sun = location.get_solarposition(times)
        none = np.zeros(n, dtype=bool)
        return StepWeather(nan, nan, nan, sun["apparent_elevation"].to_numpy(), no_weather, none)

    # Only the hours around the steps, plus a margin for holding k near the horizon (G6).
    offset = max(int(b[~no_weather].min()) - 3, 0)
    rows = hourly.iloc[offset : int(a[~no_weather].max()) + 4]
    sun_h = location.get_solarposition(rows.index)
    elev_h = sun_h["apparent_elevation"].to_numpy()
    ghi_h, dhi_h = rows["ghi"].to_numpy(), rows["dhi"].to_numpy()
    w = params.weather
    gap_h = (ghi_h <= 0) & (elev_h > w.gap_min_elevation_deg)

    rb, ra = np.clip(b - offset, 0, len(rows) - 1), np.clip(a - offset, 0, len(rows) - 1)
    weather_gap = ~no_weather & (gap_h[rb] | gap_h[ra])

    clear_h = location.get_clearsky(rows.index, solar_position=sun_h)["ghi"].to_numpy()
    usable = (elev_h > w.index_min_elevation_deg) & (clear_h > 0) & (ghi_h > 0) & ~gap_h
    xr = _seconds(rows.index)
    if usable.any():
        k_h = _hold_nearest(xr, usable, ghi_h / np.where(usable, clear_h, 1.0))
        kd_h = _hold_nearest(xr, usable, dhi_h / np.where(usable, ghi_h, 1.0))
    else:  # a polar-night stretch or all gaps: no index to interpolate, nothing to compare
        k_h = kd_h = np.zeros(len(rows))

    sun = location.get_solarposition(times)
    clear = location.get_clearsky(times, solar_position=sun)
    ghi = np.clip(np.interp(x, xr, k_h) * clear["ghi"].to_numpy(), 0.0, None)
    dhi = np.clip(np.interp(x, xr, kd_h), 0.0, 1.0) * ghi
    temp_air = np.interp(x, xr, rows["temp_air"].to_numpy())

    zenith = sun["apparent_zenith"]
    dni = pvlib.irradiance.dni(
        pd.Series(ghi, times), pd.Series(dhi, times), zenith, dni_clear=clear["dni"]
    )
    dni = np.clip(np.nan_to_num(np.asarray(dni, dtype=np.float64)), 0.0, None)
    poa = pvlib.irradiance.get_total_irradiance(
        site.tilt_deg,
        site.azimuth_deg,
        zenith,
        sun["azimuth"],
        dni,
        ghi,
        dhi,
        albedo=site.albedo,
        model="isotropic",
    )
    poa_global = np.clip(np.nan_to_num(np.asarray(poa["poa_global"], dtype=np.float64)), 0.0, None)

    return StepWeather(
        ghi=np.where(no_weather, np.nan, ghi),
        poa_global=np.where(no_weather, np.nan, poa_global),
        temp_air=np.where(no_weather, np.nan, temp_air),
        solar_elevation=sun["apparent_elevation"].to_numpy(),
        no_weather=no_weather,
        weather_gap=weather_gap,
    )


def _hold_nearest(
    x: NDArray[np.float64], usable: NDArray[np.bool_], values: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Keep `values` where usable; elsewhere take the nearest usable hour's value (rule G6).

    Nearest in time, earlier on a tie, so the result does not depend on how much of the file
    around the steps was read.
    """
    xu, vu = x[usable], values[usable]
    if len(xu) == 1:
        return np.where(usable, values, vu[0])
    i = np.clip(np.searchsorted(xu, x), 1, len(xu) - 1)  # xu[i - 1] <= x <= xu[i] where possible
    earlier = np.abs(x - xu[i - 1]) <= np.abs(xu[i] - x)
    nearest = np.where(earlier, vu[i - 1], vu[i])
    return np.where(usable, values, nearest)


def _seconds(index: pd.DatetimeIndex) -> NDArray[np.float64]:
    return np.asarray((index - _EPOCH).total_seconds(), dtype=np.float64)
