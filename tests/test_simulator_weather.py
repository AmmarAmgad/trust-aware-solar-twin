"""Weather: PVGIS hours -> irradiance on the panel at every step (physics §3, §6.2).

Synthetic files stand in for PVGIS in CI. The last tests use the real P0.5 files and are skipped,
visibly, when they have not been downloaded (`uv run python scripts/download_data.py pvgis`).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
import pytest
from simulator_fixtures import write_pvgis

from trusttwin.simulator.params import ParameterError, load_plant
from trusttwin.simulator.weather import (
    WeatherGapError,
    load_hourly,
    pvgis_file,
    site_weather,
    step_times,
)
from trusttwin.simulator.weather import _hold_nearest as hold_nearest

ROOT = Path(__file__).resolve().parents[1]
PLANT = load_plant()
REAL = ROOT / "data" / "pvgis"


def _times(start: dt.date = PLANT.simulation.start_date, timestep_ms: int = 60_000):
    return step_times(start, 86_400_000 // timestep_ms, timestep_ms)


@pytest.fixture(scope="module")
def weather_dir(tmp_path_factory) -> Path:
    return write_pvgis(tmp_path_factory.mktemp("pvgis"), PLANT)


def test_steps_start_at_utc_midnight_and_are_evenly_spaced() -> None:
    times = _times(timestep_ms=600_000)
    assert times[0] == pd.Timestamp("2023-06-20 00:00", tz="UTC")
    assert len(times) == 144
    assert set(times[1:] - times[:-1]) == {pd.Timedelta(minutes=10)}


def test_resampling_reproduces_the_hourly_values_at_their_own_times(weather_dir: Path) -> None:
    """At a PVGIS timestamp the interpolated clear-sky index equals the hour's own (§3.4)."""
    hourly = load_hourly(pvgis_file(weather_dir, "cairo", PLANT))
    times = _times()
    w = site_weather(hourly, "cairo", PLANT, times)
    at = hourly.loc["2023-06-20"].between_time("06:00", "15:00")
    for t, row in at.iterrows():
        k = times.get_loc(t.floor("min"))
        assert w.ghi[k] == pytest.approx(row["ghi"], rel=2e-3)
        assert w.temp_air[k] == pytest.approx(row["temp_air"], abs=1e-6)


def test_low_sun_hours_take_the_nearest_valid_index_g6() -> None:
    """G6: hours with the sun below 10 degrees take the nearest earlier usable value, and those
    before the first usable hour take the first one."""
    values = np.array([np.nan, np.nan, 0.8, np.nan, 0.6, np.nan, np.nan])
    assert hold_nearest(values).tolist() == [0.8, 0.8, 0.8, 0.8, 0.6, 0.6, 0.6]


def test_no_light_at_night_and_a_smooth_sunrise(weather_dir: Path) -> None:
    """No spike near the horizon (assumption G6): GHI rises steadily for the first 90 minutes."""
    w = site_weather(load_hourly(pvgis_file(weather_dir, "aswan", PLANT)), "aswan", PLANT, _times())
    night = w.solar_elevation < -1
    assert night.any() and np.all(w.ghi[night] == 0) and np.all(w.g_eff[night] == 0)
    first = int(np.argmax(w.ghi > 0))
    assert np.all(np.diff(w.ghi[first : first + 90]) >= 0)


def test_light_on_the_panel_peaks_near_solar_noon_and_incidence_losses_apply(weather_dir) -> None:
    times = _times()
    w = site_weather(load_hourly(pvgis_file(weather_dir, "cairo", PLANT)), "cairo", PLANT, times)
    site = PLANT.sites["cairo"]
    noon = pvlib.solarposition.sun_rise_set_transit_spa(times[:1], site.latitude, site.longitude)[
        "transit"
    ].iloc[0]
    assert abs(times[int(np.argmax(w.g_eff))] - noon) < pd.Timedelta(minutes=20)
    day = w.poa_global > 50
    assert np.all(w.g_eff[day] < w.poa_global[day])  # glass reflects some light (§6.2)
    assert np.all(w.dhi <= w.ghi + 1e-9)


def test_a_data_gap_is_refused_with_its_hour(tmp_path: Path) -> None:
    write_pvgis(tmp_path, PLANT, sites=("cairo",), zero_hours=("2023-06-20 08:09",))
    hourly = load_hourly(pvgis_file(tmp_path, "cairo", PLANT))
    with pytest.raises(WeatherGapError, match="2023-06-20 08:09 UTC") as err:
        site_weather(hourly, "cairo", PLANT, _times())
    assert err.value.site == "cairo"


def test_a_zero_hour_with_the_sun_below_the_gap_threshold_is_not_a_gap(tmp_path: Path) -> None:
    """Zeros at sunrise and sunset are real; only zeros with the sun above 5 degrees are gaps."""
    write_pvgis(tmp_path, PLANT, sites=("cairo",), zero_hours=("2023-06-20 02:09",))
    hourly = load_hourly(pvgis_file(tmp_path, "cairo", PLANT))
    site_weather(hourly, "cairo", PLANT, _times())


def test_a_day_outside_the_weather_file_is_refused(weather_dir: Path) -> None:
    hourly = load_hourly(pvgis_file(weather_dir, "cairo", PLANT))
    with pytest.raises(ParameterError, match="does not cover"):
        site_weather(hourly, "cairo", PLANT, _times(dt.date(2023, 7, 10)))


def test_missing_weather_file_says_how_to_download_it(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="download_data.py pvgis"):
        load_hourly(tmp_path / "nowhere.json")


# -- real PVGIS files (skipped when not downloaded) -----------------------------------------------

needs_data = pytest.mark.skipif(
    not all(pvgis_file(REAL, s, PLANT).exists() for s in PLANT.sites),
    reason="PVGIS files not downloaded (uv run python scripts/download_data.py pvgis)",
)


@needs_data
@pytest.mark.parametrize("site", ["cairo", "aswan", "alexandria"])
def test_real_files_sun_position_agrees_with_pvgis(site: str) -> None:
    """Physics §13 Q9: pvlib's sun height within 1 degree of PVGIS H_sun above 5 degrees."""
    data, *_ = pvlib.iotools.read_pvgis_hourly(str(pvgis_file(REAL, site, PLANT)))
    s = PLANT.sites[site]
    elev = pvlib.solarposition.get_solarposition(data.index, s.latitude, s.longitude)
    up = data["solar_elevation"] > 5
    assert np.abs(elev["apparent_elevation"][up] - data["solar_elevation"][up]).max() < 1.0


@needs_data
@pytest.mark.parametrize("site", ["cairo", "aswan", "alexandria"])
def test_real_files_the_chosen_day_has_no_gap(site: str) -> None:
    site_weather(load_hourly(pvgis_file(REAL, site, PLANT)), site, PLANT, _times())


@needs_data
def test_real_files_a_known_gap_day_is_refused() -> None:
    """2023-03-21 07:09 and 08:09 UTC read zero at all three sites with the sun up (a data gap)."""
    plant = replace(PLANT, simulation=replace(PLANT.simulation, start_date=dt.date(2023, 3, 21)))
    hourly = load_hourly(pvgis_file(REAL, "cairo", plant))
    with pytest.raises(WeatherGapError, match="07:09 UTC, 2023-03-21 08:09 UTC"):
        site_weather(hourly, "cairo", plant, _times(dt.date(2023, 3, 21)))
