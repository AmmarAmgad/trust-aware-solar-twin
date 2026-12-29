"""Tests for the twin's weather (P1.6 step 2): PVGIS hourly -> panel plane at each reading's time.

Made-up hourly tables (pvlib's clear-sky GHI times a chosen clear-sky index) make every expected
number computable by hand. The last tests use the real P0.5 files and skip when they are not
downloaded; CI has them.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
import pytest
from simulator_fixtures import write_pvgis
from twin_fixtures import CAIRO, DAY, PARAMS, hand_poa, hourly, location, ms

from trusttwin.gateway.twin_weather import load_hourly, pvgis_file, weather_at
from trusttwin.simulator.params import load_plant
from trusttwin.simulator.weather import load_hourly as sim_load_hourly
from trusttwin.simulator.weather import site_weather

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "pvgis"


def test_an_exact_hour_matches_the_isotropic_formula_by_hand() -> None:
    t = f"{DAY} 10:00"
    w = weather_at(hourly(), CAIRO, PARAMS, [ms(t)])

    times = pd.DatetimeIndex([pd.Timestamp(t, tz="UTC")])
    ghi = 0.8 * location().get_clearsky(times)["ghi"].iloc[0]

    assert w.ghi[0] == pytest.approx(ghi, rel=1e-9)
    assert w.poa_global[0] == pytest.approx(hand_poa(t), rel=1e-6)
    assert w.temp_air[0] == pytest.approx(30.0)
    assert 600 < w.poa_global[0] < 1100  # a June morning in Cairo, as a sanity bound
    assert not w.no_weather[0] and not w.weather_gap[0]


def test_between_hours_interpolates_clear_sky_index_and_temperature() -> None:
    # k is 0.6 at 10:00 and 0.8 at 11:00, so at 10:30 the twin uses k = 0.7 times clear-sky GHI.
    w = weather_at(hourly(k={10: 0.6, 11: 0.8}), CAIRO, PARAMS, [ms(f"{DAY} 10:30")])
    t = pd.DatetimeIndex([pd.Timestamp(f"{DAY} 10:30", tz="UTC")])
    assert w.ghi[0] == pytest.approx(0.7 * location().get_clearsky(t)["ghi"].iloc[0], rel=1e-9)
    assert w.temp_air[0] == pytest.approx(30.5)


def test_clear_sky_index_near_the_horizon_is_held_from_the_nearest_valid_hour() -> None:
    # At 03:00 UTC the sun is below 10 deg in Cairo in June; a wild index there (3.0) is not used.
    elevation = pvlib.solarposition.get_solarposition(
        pd.DatetimeIndex([pd.Timestamp(f"{DAY} 03:00", tz="UTC")]),
        CAIRO.latitude,
        CAIRO.longitude,
    )["apparent_elevation"].iloc[0]
    assert 0 < elevation < PARAMS.weather.index_min_elevation_deg
    w = weather_at(hourly(k={3: 3.0}), CAIRO, PARAMS, [ms(f"{DAY} 03:00")])
    t = pd.DatetimeIndex([pd.Timestamp(f"{DAY} 03:00", tz="UTC")])
    assert w.ghi[0] == pytest.approx(0.8 * location().get_clearsky(t)["ghi"].iloc[0], rel=1e-9)


def test_night_gives_no_irradiance() -> None:
    w = weather_at(hourly(), CAIRO, PARAMS, [ms(f"{DAY} 22:00")])
    assert w.poa_global[0] == 0.0
    assert w.solar_elevation[0] < 0
    assert not w.no_weather[0]


def test_a_date_outside_the_file_is_no_weather_not_a_guess() -> None:
    times = [ms("2026-07-01 10:00"), ms(f"{DAY} 10:00"), ms("2019-01-01 00:00")]
    w = weather_at(hourly(), CAIRO, PARAMS, times)
    assert list(w.no_weather) == [True, False, True]
    assert np.isnan(w.poa_global[0]) and np.isnan(w.temp_air[0])
    assert not np.isnan(w.poa_global[1])
    assert not w.weather_gap.any()


def test_only_out_of_range_times_are_all_no_weather() -> None:
    w = weather_at(hourly(), CAIRO, PARAMS, [ms("2026-07-01 10:00"), ms("2026-07-01 11:00")])
    assert w.no_weather.all() and not w.weather_gap.any()
    assert np.isnan(w.poa_global).all()


def test_a_missing_hour_in_the_file_is_no_weather() -> None:
    table = hourly().drop(pd.Timestamp(f"{DAY} 11:00", tz="UTC"))
    times = [ms(f"{DAY} 10:00"), ms(f"{DAY} 10:30"), ms(f"{DAY} 11:59"), ms(f"{DAY} 12:00")]
    w = weather_at(table, CAIRO, PARAMS, times)
    assert list(w.no_weather) == [False, True, True, False]


def test_steps_next_to_a_gap_hour_are_marked_and_others_are_not() -> None:
    table = hourly()
    table.loc[pd.Timestamp(f"{DAY} 12:00", tz="UTC"), ["ghi", "dhi"]] = 0.0  # sun high: a gap
    times = [
        ms(f"{DAY} 11:00"),  # an exact good hour: its weather does not use 12:00
        ms(f"{DAY} 11:01"),
        ms(f"{DAY} 12:00"),
        ms(f"{DAY} 12:59"),
        ms(f"{DAY} 13:00"),
    ]
    w = weather_at(table, CAIRO, PARAMS, times)
    assert list(w.weather_gap) == [False, True, True, True, False]
    assert not w.no_weather.any()


def test_zero_irradiance_at_night_is_not_a_gap() -> None:
    table = hourly()
    assert table.loc[pd.Timestamp(f"{DAY} 22:00", tz="UTC"), "ghi"] == 0.0
    w = weather_at(table, CAIRO, PARAMS, [ms(f"{DAY} 22:30")])
    assert not w.weather_gap[0]


def test_results_follow_the_order_of_the_times() -> None:
    times = [ms(f"{DAY} {h:02d}:17") for h in (14, 6, 10, 23)]
    forward = weather_at(hourly(), CAIRO, PARAMS, times)
    backward = weather_at(hourly(), CAIRO, PARAMS, times[::-1])
    assert np.allclose(forward.poa_global, backward.poa_global[::-1])
    assert np.allclose(forward.temp_air, backward.temp_air[::-1])


def test_no_times_gives_empty_arrays() -> None:
    w = weather_at(hourly(), CAIRO, PARAMS, [])
    assert len(w.poa_global) == len(w.no_weather) == 0


def test_reads_a_pvgis_format_file_like_the_simulator(tmp_path: Path) -> None:
    plant = load_plant()
    folder = write_pvgis(tmp_path, plant, sites=("cairo",))
    path = pvgis_file(folder, "cairo", PARAMS)
    twin, sim = load_hourly(path), sim_load_hourly(path)
    pd.testing.assert_frame_equal(twin, sim[["ghi", "dhi", "temp_air"]])


def test_missing_file_names_the_download_command(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="download_data.py pvgis"):
        load_hourly(pvgis_file(tmp_path, "cairo", PARAMS))


def test_isotropic_plane_irradiance_is_close_to_the_simulators_perez(tmp_path: Path) -> None:
    # Same weather, different transposition on purpose (physics D3): they differ by a few percent
    # around noon on a clear day, not more.
    plant = load_plant()
    folder = write_pvgis(tmp_path, plant, sites=("cairo",))
    table = load_hourly(pvgis_file(folder, "cairo", PARAMS))
    times = pd.date_range(f"{DAY} 09:00", f"{DAY} 13:00", freq="15min", tz="UTC")
    sim = site_weather(sim_load_hourly(pvgis_file(folder, "cairo", PARAMS)), "cairo", plant, times)
    twin = weather_at(table, CAIRO, PARAMS, [int(t.value // 1_000_000) for t in times])
    assert np.allclose(twin.ghi, sim.ghi, rtol=1e-9)
    ratio = twin.poa_global / sim.poa_global
    assert np.all((ratio > 0.93) & (ratio < 1.03)), ratio


# -- real PVGIS files (skipped when not downloaded) -----------------------------------------------

needs_data = pytest.mark.skipif(
    not all(pvgis_file(REAL, s, PARAMS).exists() for s in PARAMS.sites),
    reason="PVGIS files not downloaded (uv run python scripts/download_data.py pvgis)",
)


@needs_data
@pytest.mark.parametrize("site", ["cairo", "aswan", "alexandria"])
def test_the_clean_day_has_weather_and_no_gaps_at_every_site(site: str) -> None:
    table = load_hourly(pvgis_file(REAL, site, PARAMS))
    times = [ms(f"{DAY} 00:00") + k * 60_000 for k in range(24 * 60)]
    w = weather_at(table, PARAMS.site(site), PARAMS, times)
    assert not w.no_weather.any() and not w.weather_gap.any()
    assert 800 < np.nanmax(w.poa_global) < 1200


@needs_data
def test_a_known_pvgis_gap_is_marked() -> None:
    # P1.3 handoff, Known limits: 2023-03-21 07:09 and 08:09 UTC read zero with the sun up.
    table = load_hourly(pvgis_file(REAL, "cairo", PARAMS))
    w = weather_at(table, CAIRO, PARAMS, [ms("2023-03-21 07:40"), ms("2023-03-21 11:40")])
    assert list(w.weather_gap) == [True, False]
