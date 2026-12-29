"""Shared test helpers for the digital twin (P1.6): made-up hourly weather and hand-worked formulas.

Every expected number in the twin tests is computed here with plain arithmetic from the physics spec
(§3.3, §5.3, §7.1, §7.2), not with the twin's own code, so a wrong argument or a pvlib change shows.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib

from trusttwin.gateway.twin_params import Site, load_twin_params

PARAMS = load_twin_params()
CAIRO = PARAMS.site("cairo")
DAY = "2023-06-20"


def ms(text: str) -> int:
    """Int ms UTC for a 'YYYY-MM-DD HH:MM' text."""
    return int(pd.Timestamp(text, tz="UTC").value // 1_000_000)


def location(site: Site = CAIRO) -> pvlib.location.Location:
    return pvlib.location.Location(site.latitude, site.longitude, altitude=site.altitude_m)


def hourly(k: dict[int, float] | float = 0.8, diffuse_share: float = 0.25) -> pd.DataFrame:
    """Hourly Cairo weather on DAY +- 1 day at hh:00: GHI = k x clear-sky GHI, T_a = 20 + hour."""
    times = pd.date_range(f"{DAY} 00:00", periods=72, freq="h", tz="UTC") - pd.Timedelta(days=1)
    clear = location().get_clearsky(times)["ghi"].to_numpy()
    kk = np.array([k.get(t.hour, 0.8) if isinstance(k, dict) else k for t in times])
    ghi = kk * clear
    return pd.DataFrame(
        {"ghi": ghi, "dhi": diffuse_share * ghi, "temp_air": 20.0 + times.hour.to_numpy() * 1.0},
        index=times,
    )


def hand_poa(text: str, k: float = 0.8, diffuse_share: float = 0.25, site: Site = CAIRO) -> float:
    """Isotropic plane-of-array irradiance at an exact hour of `hourly()`, written out (§3.3)."""
    times = pd.DatetimeIndex([pd.Timestamp(text, tz="UTC")])
    sun = location(site).get_solarposition(times)
    zen = np.radians(sun["apparent_zenith"].iloc[0])
    az = np.radians(sun["azimuth"].iloc[0])
    ghi = k * location(site).get_clearsky(times, solar_position=sun)["ghi"].iloc[0]
    dhi = diffuse_share * ghi
    dni = (ghi - dhi) / np.cos(zen)
    beta, surf = np.radians(site.tilt_deg), np.radians(site.azimuth_deg)
    cos_aoi = np.cos(zen) * np.cos(beta) + np.sin(zen) * np.sin(beta) * np.cos(az - surf)
    return float(
        dni * cos_aoi + dhi * (1 + np.cos(beta)) / 2 + ghi * site.albedo * (1 - np.cos(beta)) / 2
    )


def hand_cell_temp(g: float, t_air: float) -> float:
    """Ross with NOCT 45 degC (§5.3): T_c = T_a + (45 - 20) / 800 x G."""
    return t_air + (45.0 - 20.0) / 800.0 * g


def hand_current(g: float, t_air: float) -> float:
    """I_twin (§7.2), placeholder main panel: 0.985 x 5.90 x G/1000 x (1 + 0.0005 (T_c - 25))."""
    return 0.985 * 5.90 * g / 1000.0 * (1 + 0.0005 * (hand_cell_temp(g, t_air) - 25.0))


def hand_power(g: float, t_air: float) -> float:
    """P_twin, PVWatts (§7.1): 100 x G/1000 x (1 - 0.0040 (T_c - 25))."""
    return 100.0 * g / 1000.0 * (1 - 0.0040 * (hand_cell_temp(g, t_air) - 25.0))
