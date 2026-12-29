"""Tests for the twin's panel model (P1.6 step 3) and the first half of P1.6's "done when":

"For a fixed hour, the twin matches a hand-computed pvlib value (test)."

The expected numbers are worked out with plain arithmetic from the physics spec in
`twin_fixtures.py`, not with the twin's code.

Worked example (also in docs/design/residual.md), G = 900 W/m2 on the panel, T_a = 30 degC:

    T_c    = 30 + 25 / 800 x 900                              = 58.125 degC
    I_twin = 0.985 x 5.90 x 0.9 x (1 + 0.0005 x 33.125)       = 5.3170 A
    P_twin = 100 x 0.9 x (1 - 0.0040 x 33.125)                = 78.075 W
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from twin_fixtures import (
    CAIRO,
    DAY,
    PARAMS,
    hand_cell_temp,
    hand_current,
    hand_poa,
    hand_power,
    hourly,
    ms,
)

from trusttwin.gateway.twin_model import cell_temperature, predict
from trusttwin.gateway.twin_weather import weather_at

PANEL, CONTROLLER = PARAMS.panel, PARAMS.controller


def test_the_worked_example_by_hand() -> None:
    p = predict([900.0], [30.0], PANEL, CONTROLLER)
    assert p.temp_cell_c[0] == pytest.approx(58.125, abs=1e-12)
    assert p.current_a[0] == pytest.approx(5.3170, abs=5e-5)
    assert p.power_w[0] == pytest.approx(78.075, abs=1e-9)
    # The same values from the hand formulas the other tests use.
    assert p.current_a[0] == pytest.approx(hand_current(900.0, 30.0), rel=1e-12)
    assert p.power_w[0] == pytest.approx(hand_power(900.0, 30.0), rel=1e-12)


@pytest.mark.parametrize(
    ("g", "t_air"), [(1000.0, 25.0), (800.0, 41.5), (250.0, 12.0), (50.0, 5.0)]
)
def test_model_matches_the_hand_formulas(g: float, t_air: float) -> None:
    p = predict([g], [t_air], PANEL, CONTROLLER)
    assert p.temp_cell_c[0] == pytest.approx(hand_cell_temp(g, t_air), rel=1e-12)
    assert p.current_a[0] == pytest.approx(hand_current(g, t_air), rel=1e-12)
    assert p.power_w[0] == pytest.approx(hand_power(g, t_air), rel=1e-12)


def test_at_stc_cell_temperature_current_is_kappa_times_isc() -> None:
    # If the cells were at 25 degC in 1000 W/m2, I_twin = kappa x Isc and P_twin = Pmp exactly.
    t_air = 25.0 - 25.0 / 800.0 * 1000.0
    p = predict([1000.0], [t_air], PANEL, CONTROLLER)
    assert p.temp_cell_c[0] == pytest.approx(25.0)
    assert p.current_a[0] == pytest.approx(0.985 * 5.90)
    assert p.power_w[0] == pytest.approx(100.0)


def test_a_fixed_hour_from_weather_to_prediction_by_hand() -> None:
    # Cairo, 2023-06-20 10:00 UTC, made-up weather: k = 0.8, diffuse share 0.25, T_a = 30 degC.
    t = f"{DAY} 10:00"
    w = weather_at(hourly(), CAIRO, PARAMS, [ms(t)])
    p = predict(w.poa_global, w.temp_air, PANEL, CONTROLLER)
    g = hand_poa(t)
    assert p.temp_cell_c[0] == pytest.approx(hand_cell_temp(g, 30.0), rel=1e-6)
    assert p.current_a[0] == pytest.approx(hand_current(g, 30.0), rel=1e-6)
    assert p.power_w[0] == pytest.approx(hand_power(g, 30.0), rel=1e-6)
    assert 4.0 < p.current_a[0] < 5.8  # a June morning: most of the panel's 5.9 A


def test_no_light_predicts_nothing() -> None:
    p = predict([0.0, -3.0], [20.0, 20.0], PANEL, CONTROLLER)
    assert list(p.current_a) == [0.0, 0.0]
    assert list(p.power_w) == [0.0, 0.0]
    assert list(p.temp_cell_c) == [20.0, 20.0]  # negative irradiance is clipped before Ross


def test_no_weather_predicts_nan_not_a_number() -> None:
    p = predict([np.nan, 900.0], [np.nan, 30.0], PANEL, CONTROLLER)
    assert np.isnan(p.current_a[0]) and np.isnan(p.power_w[0]) and np.isnan(p.temp_cell_c[0])
    assert not np.isnan(p.current_a[1])


def test_hotter_cells_lower_power_and_raise_current_slightly() -> None:
    p = predict([900.0, 900.0], [10.0, 40.0], PANEL, CONTROLLER)
    assert p.power_w[1] < p.power_w[0]  # gamma_Pmp < 0
    assert p.current_a[1] > p.current_a[0]  # alpha_Isc > 0


def test_prediction_uses_the_parameters_not_constants() -> None:
    bigger = dataclasses.replace(PANEL, isc_stc_a=2 * PANEL.isc_stc_a, pmp_stc_w=200.0)
    a = predict([700.0], [30.0], PANEL, CONTROLLER)
    b = predict([700.0], [30.0], bigger, CONTROLLER)
    assert b.current_a[0] == pytest.approx(2 * a.current_a[0])
    assert b.power_w[0] == pytest.approx(2 * a.power_w[0])
    half_kappa = dataclasses.replace(CONTROLLER, kappa=CONTROLLER.kappa / 2)
    assert predict([700.0], [30.0], PANEL, half_kappa).current_a[0] == pytest.approx(
        a.current_a[0] / 2
    )


def test_cell_temperature_is_ross_with_the_panels_noct() -> None:
    assert cell_temperature([800.0], [20.0], PANEL)[0] == pytest.approx(20.0 + 25.0)
    warmer = dataclasses.replace(PANEL, noct_c=50.0)
    assert cell_temperature([800.0], [20.0], warmer)[0] == pytest.approx(20.0 + 30.0)


def test_predictions_do_not_depend_on_the_controller_mode() -> None:
    # The mode decides which prediction the residual compares (step 4), not the predictions.
    mppt = dataclasses.replace(CONTROLLER, type="mppt")
    a = predict([650.0], [33.0], PANEL, CONTROLLER)
    b = predict([650.0], [33.0], PANEL, mppt)
    assert np.array_equal(a.current_a, b.current_a)
    assert np.array_equal(a.power_w, b.power_w)
    assert np.array_equal(a.temp_cell_c, b.temp_cell_c)
