"""Weather: PVGIS hourly data -> irradiance on the tilted panel at every step (physics §3, §6.2).

PVGIS gives one instantaneous value per hour on a *horizontal* plane (P0.5, `data/README.md`). The
simulator needs the light reaching the cells of a tilted panel every `timestep_s`. Steps, in order:

1. Refuse hours that are data gaps, not weather: zero irradiance while the sun is clearly up. The
   P0.5 files hold about 45 such hours per site, mostly at the same hours at all three sites
   (satellite outages, `Int` = 0). Real overcast never reads exactly zero there, so treating them as
   weather would invent a blackout. They are refused, never repaired silently.
2. Resample by interpolating the clear-sky index k = GHI / GHI_clear (§3.4), so sunrise and sunset
   follow the sun instead of a straight line between hourly points. The diffuse share DHI / GHI is
   carried the same way, because the beam/diffuse split is needed for the transposition.
   **Rule G6 (accepted into physics §3.4 by the gate P0 review):** k and the diffuse share are
   taken only from hours with the sun above `index_min_elevation_deg`; nearer the horizon the
   clear-sky model is tiny and k can reach 15, so the nearest valid value is held there instead.
3. Transpose to the panel with Perez (§3.3, simulator side; the twin uses isotropic on purpose).
4. Apply incidence-angle losses (§6.2): physical IAM on the beam, Marion's integrals on the diffuse.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
from numpy.typing import NDArray

from trusttwin.simulator.params import ParameterError, Plant, Site

# Hourly rows kept on each side of the run, enough to interpolate its first and last steps.
PAD = pd.Timedelta(hours=3)


class WeatherGapError(ValueError):
    """The weather for the requested run contains hours that are data gaps."""

    def __init__(self, site: str, hours: list[pd.Timestamp]) -> None:
        self.site = site
        self.hours = hours
        listed = ", ".join(h.strftime("%Y-%m-%d %H:%M UTC") for h in hours)
        super().__init__(
            f"{site}: zero irradiance with the sun up at {listed}. These are PVGIS data gaps, "
            "not weather; choose another start_date (gaps are refused, never repaired silently)."
        )


@dataclass(frozen=True, slots=True)
class SiteWeather:
    """Per-step weather for one site, in the order of the run's step times."""

    ghi: NDArray[np.float64]
    dhi: NDArray[np.float64]
    dni: NDArray[np.float64]
    poa_global: NDArray[np.float64]  # W/m2 on the panel plane, before incidence losses (§5 input)
    g_eff: NDArray[np.float64]  # W/m2 reaching the cells after incidence losses (§6.2), clean panel
    temp_air: NDArray[np.float64]  # degC, 2 m
    wind_10m: NDArray[np.float64]  # m/s, 10 m
    solar_elevation: NDArray[np.float64]  # degrees, apparent


def pvgis_file(weather_dir: Path, site: str, plant: Plant) -> Path:
    first, last = plant.simulation.weather_years
    return Path(weather_dir) / f"{site}_{first}-{last}.json"


def step_times(start: dt.date, steps: int, timestep_ms: int) -> pd.DatetimeIndex:
    """Step start times, UTC, beginning at 00:00 UTC on `start` (physics §2: UTC everywhere)."""
    t0 = pd.Timestamp(start.isoformat(), tz="UTC")
    return pd.DatetimeIndex([t0 + pd.Timedelta(milliseconds=k * timestep_ms) for k in range(steps)])


def load_hourly(path: Path) -> pd.DataFrame:
    """Read a P0.5 PVGIS file: horizontal GHI and DHI, air temperature and wind, UTC index."""
    if not Path(path).exists():
        raise FileNotFoundError(
            f"{path} not found; download it with `uv run python scripts/download_data.py pvgis`"
        )
    data, *_ = pvlib.iotools.read_pvgis_hourly(str(path))
    # angle=0 in the request: "poa_*" columns are on the horizontal (physics §3.2).
    return pd.DataFrame(
        {
            "ghi": data["poa_direct"] + data["poa_sky_diffuse"],
            "dhi": data["poa_sky_diffuse"],
            "temp_air": data["temp_air"],
            "wind_speed": data["wind_speed"],
        },
        index=data.index,
    ).astype("float64")


def site_weather(
    hourly: pd.DataFrame, name: str, plant: Plant, times: pd.DatetimeIndex
) -> SiteWeather:
    """Resample, transpose and apply incidence losses for one site at the given step times."""
    site = plant.sites[name]
    sim = plant.simulation
    location = pvlib.location.Location(site.latitude, site.longitude, altitude=site.altitude_m)

    rows = hourly.loc[times[0] - PAD : times[-1] + PAD]
    if rows.empty or rows.index[0] > times[0] or rows.index[-1] < times[-1]:
        raise ParameterError(
            f"{name}: the weather file does not cover {times[0]} .. {times[-1]} with margin; "
            f"start_date must leave a day inside {sim.weather_years}"
        )
    sun_h = location.get_solarposition(rows.index)
    elev_h = sun_h["apparent_elevation"].to_numpy()
    ghi_h, dhi_h = rows["ghi"].to_numpy(), rows["dhi"].to_numpy()

    gaps = rows.index[(ghi_h <= 0) & (elev_h > sim.gap_min_elevation_deg)]
    if len(gaps):
        raise WeatherGapError(name, list(gaps))

    clear_h = location.get_clearsky(rows.index, solar_position=sun_h)["ghi"].to_numpy()
    usable = (elev_h > sim.index_min_elevation_deg) & (clear_h > 0) & (ghi_h > 0)
    if not usable.any():
        raise ParameterError(f"{name}: no hour with the sun above the index threshold in the run")
    k_h = _hold_nearest(np.where(usable, ghi_h / np.where(usable, clear_h, 1.0), np.nan))
    kd_h = _hold_nearest(np.where(usable, dhi_h / np.where(usable, ghi_h, 1.0), np.nan))

    x_h = _seconds(rows.index)
    x = _seconds(times)
    sun = location.get_solarposition(times)
    clear = location.get_clearsky(times, solar_position=sun)
    ghi = np.clip(np.interp(x, x_h, k_h) * clear["ghi"].to_numpy(), 0.0, None)
    dhi = np.clip(np.interp(x, x_h, kd_h), 0.0, 1.0) * ghi
    temp_air = np.interp(x, x_h, rows["temp_air"].to_numpy())
    wind_10m = np.interp(x, x_h, rows["wind_speed"].to_numpy())

    zenith = sun["apparent_zenith"]
    dni = pvlib.irradiance.dni(
        pd.Series(ghi, times), pd.Series(dhi, times), zenith, dni_clear=clear["dni"]
    )
    dni = np.clip(np.nan_to_num(dni.to_numpy()), 0.0, None)
    poa = pvlib.irradiance.get_total_irradiance(
        site.tilt_deg,
        site.azimuth_deg,
        zenith,
        sun["azimuth"],
        dni,
        ghi,
        dhi,
        dni_extra=pvlib.irradiance.get_extra_radiation(times),
        airmass=location.get_airmass(times, solar_position=sun)["airmass_relative"],
        albedo=site.albedo,
        model="perez",
    )
    beam = _clean(poa["poa_direct"])
    sky = _clean(poa["poa_sky_diffuse"])
    ground = _clean(poa["poa_ground_diffuse"])
    g_eff = _effective_irradiance(site, plant, zenith, sun["azimuth"], beam, sky, ground)
    return SiteWeather(
        ghi=ghi,
        dhi=dhi,
        dni=dni,
        poa_global=beam + sky + ground,
        g_eff=g_eff,
        temp_air=temp_air,
        wind_10m=wind_10m,
        solar_elevation=sun["apparent_elevation"].to_numpy(),
    )


def _effective_irradiance(
    site: Site,
    plant: Plant,
    zenith: pd.Series,
    azimuth: pd.Series,
    beam: NDArray[np.float64],
    sky: NDArray[np.float64],
    ground: NDArray[np.float64],
) -> NDArray[np.float64]:
    """§6.2 with S = 1 and no shading (clean day): IAM on each component."""
    o = plant.optics
    aoi = pvlib.irradiance.aoi(site.tilt_deg, site.azimuth_deg, zenith, azimuth)
    iam_beam = _clean(pvlib.iam.physical(aoi, n=o.iam_n, K=o.iam_k_per_m, L=o.iam_l_m))
    diffuse = pvlib.iam.marion_diffuse(
        "physical", site.tilt_deg, n=o.iam_n, K=o.iam_k_per_m, L=o.iam_l_m
    )
    # Perez's horizon band is not kept separate here, so the sky factor covers it (§6.2).
    return beam * iam_beam + sky * float(diffuse["sky"]) + ground * float(diffuse["ground"])


def _hold_nearest(values: NDArray[np.float64]) -> NDArray[np.float64]:
    """Fill NaN with the nearest earlier value, then the nearest later one (assumption G6)."""
    return pd.Series(values).ffill().bfill().to_numpy()


def _seconds(index: pd.DatetimeIndex) -> NDArray[np.float64]:
    return (index - pd.Timestamp("1970-01-01", tz="UTC")).total_seconds().to_numpy()


def _clean(values: object) -> NDArray[np.float64]:
    return np.clip(np.nan_to_num(np.asarray(values, dtype=np.float64)), 0.0, None)
