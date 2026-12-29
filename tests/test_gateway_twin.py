"""Tests for the residual record (C6) and `Twin.evaluate` (P1.6 step 4).

Made-up Cairo weather (`twin_fixtures.hourly`): k = 0.8, T_a = 20 + hour, so at 10:00 UTC the air
is 30 degC and the controller-limited threshold is 14.4 - 0.024 x 5 - 0.2 = 14.08 V.
"""

from __future__ import annotations

import dataclasses
import math

import pytest
from twin_fixtures import DAY, PARAMS, hand_current, hand_poa, hand_power, hourly, ms

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.gateway.twin import Reason, ResidualRecord, Status, Twin
from trusttwin.gateway.twin_params import TwinParameterError
from trusttwin.store.records import StoredReading

NAN = math.nan
TEN = f"{DAY} 10:00"


def reading(
    when: str = TEN,
    *,
    v: float = 13.0,
    i: float = 5.0,
    p: float | None = None,
    t: float = 45.0,
    site: str = "cairo",
    device: str = "main",
    seq: int = 1,
    late: bool = False,
) -> StoredReading:
    ts = ms(when)
    return StoredReading(
        identity=DeviceIdentity(site, device),
        boot_id="0123456789abcdef",
        seq=seq,
        ts_ms=ts,
        received_ms=ts + 40,
        sample=SensorSample(v, i, v * i if p is None else p, t),
        late=late,
    )


def twin(params=PARAMS, **weather) -> Twin:
    return Twin(params, weather or {"cairo": hourly()})


def one(r: StoredReading, t: Twin | None = None) -> ResidualRecord:
    (record,) = (t or twin()).evaluate([r])
    return record


def test_a_normal_step_is_checked_with_the_residual_in_amps_and_isc() -> None:
    g = hand_poa(TEN)
    expected = hand_current(g, 30.0)
    rec = one(reading(i=expected + 0.10))
    assert rec.status is Status.CHECKED and rec.reason is None
    assert rec.compared == "current" and rec.mode == "pwm"
    assert rec.current_twin_a == pytest.approx(expected, rel=1e-6)
    assert rec.power_twin_w == pytest.approx(hand_power(g, 30.0), rel=1e-6)
    assert rec.residual == pytest.approx(0.10, abs=1e-6)
    assert rec.residual_norm == pytest.approx(0.10 / 5.90, abs=1e-6)
    assert rec.limited_threshold_v == pytest.approx(14.08)
    assert (rec.site_id, rec.device_id, rec.seq, rec.ts_ms) == ("cairo", "main", 1, ms(TEN))


def test_a_battery_full_voltage_is_controller_limited_but_keeps_its_numbers() -> None:
    rec = one(reading(v=14.08, i=1.2))  # at the threshold counts as limited (spec: V < threshold)
    assert rec.status is Status.NOT_CHECKED and rec.reason is Reason.CONTROLLER_LIMITED
    assert rec.residual is not None and rec.residual < -3  # throttled far below I_twin
    assert rec.current_twin_a is not None  # P2.5's one-sided bound (D-02) needs it


def test_just_below_the_threshold_is_checked() -> None:
    assert one(reading(v=14.07)).status is Status.CHECKED


def test_low_sun_and_night_are_not_checked() -> None:
    dawn = one(reading(f"{DAY} 03:00", i=0.05))
    night = one(reading(f"{DAY} 22:00", v=12.6, i=0.0))
    assert dawn.reason is Reason.LOW_SUN and night.reason is Reason.LOW_SUN
    assert night.current_twin_a == 0.0 and night.residual == 0.0


def test_dim_light_below_the_irradiance_limit_is_low_sun() -> None:
    dim = twin(cairo=hourly(k=0.03))  # sun high, but under 50 W/m2 on the panel
    rec = one(reading(i=0.1), dim)
    assert rec.poa_w_m2 is not None and rec.poa_w_m2 < PARAMS.compare.min_poa_w_m2
    assert rec.reason is Reason.LOW_SUN


@pytest.mark.parametrize("field", ["current", "voltage"])
def test_a_missing_value_is_not_checked_and_has_no_residual(field: str) -> None:
    r = reading(i=NAN) if field == "current" else reading(v=NAN)
    rec = one(r)
    assert rec.status is Status.NOT_CHECKED and rec.reason is Reason.MISSING_VALUE
    if field == "current":
        assert rec.current_meas_a is None and rec.residual is None and rec.residual_norm is None
    else:
        assert rec.voltage_meas_v is None and rec.residual is not None


def test_a_missing_temperature_does_not_matter() -> None:
    assert one(reading(t=NAN)).status is Status.CHECKED


def test_a_date_without_weather_is_no_weather() -> None:
    rec = one(reading("2026-07-01 10:00"))
    assert rec.reason is Reason.NO_WEATHER
    assert rec.current_twin_a is None and rec.residual is None and rec.limited_threshold_v is None


def test_a_site_without_a_weather_table_is_no_weather() -> None:
    rec = one(reading(site="aswan"))
    assert rec.reason is Reason.NO_WEATHER and rec.site_id == "aswan"


def test_a_step_next_to_a_gap_hour_is_weather_gap() -> None:
    table = hourly()
    table.loc[table.index == f"{DAY} 12:00+00:00", ["ghi", "dhi"]] = 0.0
    rec = one(reading(f"{DAY} 11:30"), twin(cairo=table))
    assert rec.reason is Reason.WEATHER_GAP


@pytest.mark.parametrize(
    ("when", "values", "table_gap", "expected"),
    [
        ("2026-07-01 10:00", {"i": NAN, "v": 14.9}, False, Reason.NO_WEATHER),
        (f"{DAY} 11:30", {"i": NAN, "v": 14.9}, True, Reason.WEATHER_GAP),
        (f"{DAY} 22:00", {"i": NAN, "v": 14.9}, False, Reason.LOW_SUN),
        (TEN, {"i": NAN, "v": 14.9}, False, Reason.MISSING_VALUE),
        (TEN, {"i": 1.0, "v": 14.9}, False, Reason.CONTROLLER_LIMITED),
    ],
)
def test_the_first_reason_in_priority_order_is_recorded(
    when: str, values: dict, table_gap: bool, expected: Reason
) -> None:
    table = hourly()
    if table_gap:
        table.loc[table.index == f"{DAY} 12:00+00:00", ["ghi", "dhi"]] = 0.0
    assert one(reading(when, **values), twin(cairo=table)).reason is expected


def test_a_forged_temperature_does_not_move_the_prediction() -> None:
    honest, forged = twin().evaluate([reading(t=45.0), reading(t=-40.0, seq=2)])
    assert forged.temp_cell_twin_c == honest.temp_cell_twin_c
    assert forged.current_twin_a == honest.current_twin_a
    assert forged.residual == honest.residual


def test_late_readings_are_evaluated_and_keep_the_flag() -> None:
    rec = one(reading(late=True))
    assert rec.late is True and rec.status is Status.CHECKED


def test_mppt_compares_power_and_has_no_voltage_rule() -> None:
    mppt = dataclasses.replace(
        PARAMS, controller=dataclasses.replace(PARAMS.controller, type="mppt")
    )
    t = twin(mppt)
    g = hand_poa(TEN)
    rec = one(reading(v=17.5, i=4.0, p=hand_power(g, 30.0) - 2.0), t)
    assert rec.status is Status.CHECKED and rec.compared == "power" and rec.mode == "mppt"
    assert rec.residual == pytest.approx(-2.0, abs=1e-4)
    assert rec.residual_norm == pytest.approx(-2.0 / 100.0, abs=1e-6)
    assert rec.limited_threshold_v is None
    assert one(reading(v=17.5, i=NAN, p=70.0), t).status is Status.CHECKED
    assert one(reading(v=17.5, i=4.0, p=NAN), t).reason is Reason.MISSING_VALUE


def test_records_follow_the_order_of_the_readings_across_sites() -> None:
    readings = [
        reading(seq=1),
        reading(site="aswan", seq=1),
        reading(f"{DAY} 11:00", seq=2),
        reading(site="alexandria", seq=7),
    ]
    out = twin(cairo=hourly()).evaluate(readings)
    assert [(r.site_id, r.seq) for r in out] == [
        ("cairo", 1),
        ("aswan", 1),
        ("cairo", 2),
        ("alexandria", 7),
    ]


def test_no_readings_gives_no_records() -> None:
    assert twin().evaluate([]) == []


def test_the_reference_panel_is_refused() -> None:
    with pytest.raises(ValueError, match="main panel only"):
        twin().evaluate([reading(device="reference")])


def test_an_unknown_site_is_a_configuration_error() -> None:
    with pytest.raises(TwinParameterError, match="'luxor'"):
        twin().evaluate([reading(site="luxor")])
