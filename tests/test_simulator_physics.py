"""Panel, battery, controller and load (physics §5, §6, §10).

Known answers come from the spec itself: the fitted single-diode parameters of §6.1 and the worked
example of §8.3. Assumptions G1-G4 and G7 (pending P0.6 review) are pinned here, so a change to
any of them is a visible test change, not a silent one.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pvlib
import pytest

from trusttwin.simulator.panel import (
    PanelModel,
    back_temperature,
    cell_temperature,
    module_wind,
    shorted_current,
)
from trusttwin.simulator.params import load_plant
from trusttwin.simulator.power import ABSORPTION, BULK, FLOAT, PowerSystem

PLANT = load_plant()
MAIN = PanelModel(PLANT.panels.main)
REF = PanelModel(PLANT.panels.reference)


def test_single_diode_fit_matches_spec_section_6_1() -> None:
    assert MAIN.reference["I_L_ref"] == pytest.approx(5.907, abs=5e-4)
    assert MAIN.reference["R_s"] == pytest.approx(0.241, abs=5e-4)
    assert MAIN.reference["R_sh_ref"] == pytest.approx(201, abs=0.5)
    assert REF.reference["R_s"] == pytest.approx(1.77, abs=5e-3)
    for model, pmp in ((MAIN, 100.2), (REF, 10.1)):
        p = model.at(1000.0, 25.0)
        assert pvlib.pvsystem.singlediode(*p._args())["p_mp"] == pytest.approx(pmp, abs=0.05)


def test_worked_example_section_8_3() -> None:
    """800 W/m2: shorted reference at 53.5 C gives 0.5033 A; main at 50 C, 13.5 V gives 4.7156 A."""
    assert shorted_current(REF.at(800.0, 53.5), 0.1) == pytest.approx(0.5033, abs=5e-5)
    assert MAIN.at(800.0, 50.0).current(13.5) == pytest.approx(4.7156, abs=5e-5)
    assert MAIN.at(760.0, 50.0).current(13.5) == pytest.approx(4.4802, abs=5e-5)  # 5 % dust


def test_darkness_gives_no_current_and_no_crash_g1() -> None:
    dark = MAIN.at(0.0, 20.0)
    assert dark.current(12.8) == 0.0 and dark.open_circuit_voltage() == 0.0
    assert shorted_current(REF.at(0.0, 20.0), 0.1) == 0.0
    dim = MAIN.at(0.5, 20.0)  # open-circuit voltage below the battery: reverse current blocked
    assert dim.current(20.0) == 0.0


def test_a_panel_giving_no_current_reads_its_open_circuit_voltage_g1() -> None:
    """G1: when the panel's open-circuit voltage is below the battery, no current flows and the
    node measures the panel's own open-circuit voltage; in full darkness that is 0 V."""
    dim = MAIN.at(0.001, 20.0)  # open-circuit voltage about 11 V, below the 12.5 V battery
    step = _system(0.7).step(dim, temp_air=20.0, load_demand_w=9.0, dt_s=60.0)
    assert step.i_main == 0.0 and step.pv_w == 0.0
    assert step.v_main == pytest.approx(dim.open_circuit_voltage()) and step.v_main > 0.0
    dark = _system(0.7).step(MAIN.at(0.0, 20.0), temp_air=20.0, load_demand_w=9.0, dt_s=60.0)
    assert (dark.i_main, dark.v_main) == (0.0, 0.0)


def test_the_load_draws_constant_power_g7() -> None:
    """G7: the load's current is its power over the battery voltage, at any SOC."""
    for soc in (0.6, 0.8):
        step = _system(soc).step(MAIN.at(0.0, 20.0), temp_air=20.0, load_demand_w=28.0, dt_s=60.0)
        assert step.i_load * step.v_batt == pytest.approx(28.0)
        assert step.load_served_w == pytest.approx(28.0)


def test_cell_temperature_section_5() -> None:
    thermal = PLANT.thermal
    wind = module_wind(np.array([1.0 / 0.763]), thermal)
    assert wind[0] == pytest.approx(1.0, abs=2e-3)  # 0.763 x ws_10m (§5.1)
    g, ta, ws = np.array([1000.0]), np.array([25.0]), np.array([1.0])
    plain = cell_temperature(g, ta, ws, thermal)
    shorted = cell_temperature(g, ta, ws, thermal, shorted_efficiency=0.11)
    assert plain[0] == pytest.approx(25.0 + 1000.0 / 31.84)
    assert shorted[0] - plain[0] == pytest.approx(3.45, abs=0.01)  # §5.2's dT for the reference
    assert back_temperature(plain, g, thermal)[0] == pytest.approx(plain[0] - 3.0)


def _system(soc: float) -> PowerSystem:
    plant = replace(PLANT, battery=replace(PLANT.battery, initial_soc=soc))
    return PowerSystem(plant)


@pytest.mark.parametrize(
    ("soc", "g", "load_w", "stage"),
    [
        (0.7, 800.0, 9.0, BULK),
        (0.7, 0.0, 29.0, BULK),  # night: the battery feeds the load
        (0.9, 900.0, 9.0, ABSORPTION),
        (0.9, 30.0, 9.0, ABSORPTION),  # weak sun in absorption (G2)
        (1.0, 900.0, 9.0, FLOAT),
        (1.0, 0.0, 9.0, FLOAT),
        (0.55, 0.0, 29.0, BULK),
    ],
)
def test_energy_balance_closes_and_the_point_is_on_the_curve(soc, g, load_w, stage) -> None:
    """FR-SIM-02: §10.5's balance within 1e-9 relative, at a point on the panel's own curve."""
    system = _system(soc)
    step = system.step(MAIN.at(g, 45.0), 30.0, load_w, 60.0)
    assert step.stage == stage
    assert step.balance_residual < 1e-9
    assert step.on_curve_error_a < 1e-9
    assert 0.0 <= step.soc_after <= 1.0
    assert step.i_main >= 0.0


def test_bulk_takes_all_the_panel_gives_near_battery_voltage() -> None:
    step = _system(0.7).step(MAIN.at(800.0, 50.0), 30.0, 9.0, 60.0)
    assert step.duty == 1.0 and step.curtailed_w == 0.0
    assert 12.5 < step.v_main < 13.5  # §10.2: panel at about 12.5-13.4 V in bulk
    assert step.i_batt == pytest.approx(step.i_main - step.i_load - 0.01)
    assert step.soc_after > 0.7


def test_absorption_with_strong_sun_holds_v_abs_and_pulses() -> None:
    step = _system(0.95).step(MAIN.at(900.0, 50.0), 25.0, 9.0, 60.0)
    assert step.v_batt == pytest.approx(14.4)
    assert 0.0 < step.duty < 1.0 and step.curtailed_w > 0.0
    assert step.v_main >= 14.2  # §7.3: the twin's controller-limited threshold at 25 C


def test_absorption_with_weak_sun_stays_at_natural_voltage_g2() -> None:
    step = _system(0.9).step(MAIN.at(30.0, 25.0), 25.0, 9.0, 60.0)
    assert step.duty == 1.0 and step.v_batt < 13.5


def test_absorption_accepted_current_tapers_to_c_over_100_g3() -> None:
    """At SOC just below 1.0 the battery takes about 0.4 A; the load is supplied on top."""
    step = _system(0.9999).step(MAIN.at(900.0, 50.0), 25.0, 9.0, 60.0)
    assert step.i_batt == pytest.approx(0.4, abs=0.005)
    assert step.i_main == pytest.approx(step.i_batt + step.i_load + 0.01)


def test_float_stays_full_when_the_sun_covers_load_and_controller_g4() -> None:
    system = _system(1.0)
    for _ in range(10):
        step = system.step(MAIN.at(900.0, 50.0), 25.0, 9.0, 60.0)
        assert step.stage == FLOAT and step.i_batt == pytest.approx(0.0, abs=1e-12)
    assert system.soc == 1.0
    assert step.v_batt == pytest.approx(13.6)


def test_load_disconnects_at_half_and_reconnects_at_sixty_percent() -> None:
    system = _system(0.5)
    step = system.step(MAIN.at(0.0, 20.0), 20.0, 29.0, 60.0)
    assert not step.load_connected and step.unserved_w == 29.0 and step.load_served_w == 0.0
    system.soc = 0.59
    assert not system.step(MAIN.at(0.0, 20.0), 20.0, 29.0, 60.0).load_connected
    system.soc = 0.6
    step = system.step(MAIN.at(0.0, 20.0), 20.0, 29.0, 60.0)
    assert step.load_connected and step.unserved_w == 0.0


def test_temperature_compensation_of_the_held_voltages() -> None:
    system = _system(0.7)
    assert system.held_voltage(14.4, 45.0) == pytest.approx(14.4 - 0.48)
    assert system.ocv(0.0) == 11.8 and system.ocv(1.0) == 12.8
