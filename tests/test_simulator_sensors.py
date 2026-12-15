"""Sensor models (physics §11): what the nodes report, from the true values."""

from __future__ import annotations

import numpy as np
import pytest

from trusttwin.simulator.params import load_plant
from trusttwin.simulator.sensors import device_rng, first_order_lag, read_sensors

PLANT = load_plant()
INA, DS = PLANT.sensors.ina226, PLANT.sensors.ds18b20


def _read(device: str, current, voltage, temp, seed: int = 1, site: str = "cairo"):
    n = len(current)
    return read_sensors(
        device_rng(seed, site, device),
        PLANT.shunt_ohm(device),
        INA,
        DS,
        current_a=np.asarray(current, dtype=float),
        voltage_v=np.asarray(voltage, dtype=float),
        back_temp_c=np.full(n, temp) if np.isscalar(temp) else np.asarray(temp, dtype=float),
        timestep_s=60.0,
    )


@pytest.mark.parametrize(("device", "lsb_a"), [("main", 0.00025), ("reference", 0.000025)])
def test_readings_are_on_the_sensor_resolution(device: str, lsb_a: float) -> None:
    r = _read(device, np.linspace(0.0, 0.5, 50), np.linspace(0.0, 14.0, 50), 35.0)
    assert np.allclose(r.current_a / lsb_a, np.round(r.current_a / lsb_a), atol=1e-6)
    assert np.allclose(r.voltage_v / 0.00125, np.round(r.voltage_v / 0.00125), atol=1e-6)
    assert np.allclose(r.temperature_c / 0.0625, np.round(r.temperature_c / 0.0625), atol=1e-9)
    power_lsb = 25 * lsb_a
    assert np.allclose(r.power_w / power_lsb, np.round(r.power_w / power_lsb), atol=1e-6)


@pytest.mark.parametrize("device", ["main", "reference"])
def test_zero_current_can_read_slightly_negative(device: str) -> None:
    """With no current, the INA226 reads its offset plus noise, so small negative currents are real
    readings (§11.1), not a bug. They stay within a few offset sigmas; encoders must handle them."""
    shunt = PLANT.shunt_ohm(device)
    bound = 5 * INA.offset_sigma_v / shunt + 4 * INA.shunt_lsb_v / shunt
    seen_negative = False
    for seed in range(40):
        r = _read(device, np.zeros(200), np.full(200, 13.0), 25.0, seed=seed)
        assert np.all(np.abs(r.current_a) <= bound)
        seen_negative |= bool(np.any(r.current_a < 0))
    assert seen_negative


def test_power_is_the_sensors_own_v_times_i_not_the_true_power() -> None:
    """§11.1 step 5 and P0.7: P = reported I x reported V, quantised to the power LSB."""
    r = _read("main", [4.7156] * 20, [13.5] * 20, 40.0)
    lsb = 25 * 0.00025
    assert np.allclose(r.power_w, np.round(r.current_a * r.voltage_v / lsb) * lsb)


def test_current_is_close_to_true_with_the_per_run_gain_error() -> None:
    r = _read("main", [4.0] * 200, [13.0] * 200, 40.0)
    assert np.mean(r.current_a) == pytest.approx(4.0, rel=0.03)  # gain sigma 0.5 %
    assert np.std(r.current_a) < 0.001


@pytest.mark.parametrize(("device", "full_scale"), [("main", 8.192), ("reference", 0.8192)])
def test_current_clips_at_full_scale(device: str, full_scale: float) -> None:
    r = _read(device, [full_scale * 1.2], [13.0], 40.0)
    assert r.current_a[0] == pytest.approx(full_scale)


def test_same_seed_same_readings_and_other_seed_different() -> None:
    a = _read("main", np.linspace(0, 5, 30), np.full(30, 13.0), 40.0, seed=3)
    b = _read("main", np.linspace(0, 5, 30), np.full(30, 13.0), 40.0, seed=3)
    c = _read("main", np.linspace(0, 5, 30), np.full(30, 13.0), 40.0, seed=4)
    assert np.array_equal(a.current_a, b.current_a) and np.array_equal(
        a.temperature_c, b.temperature_c
    )
    assert not np.array_equal(a.current_a, c.current_a)


def test_each_device_has_its_own_stream() -> None:
    """Main and reference never share draws, and a device's stream depends only on its own place."""
    first = device_rng(5, "aswan", "main").normal(size=4)
    assert np.array_equal(first, device_rng(5, "aswan", "main").normal(size=4))
    assert not np.array_equal(first, device_rng(5, "aswan", "reference").normal(size=4))
    assert not np.array_equal(first, device_rng(5, "cairo", "main").normal(size=4))


def test_temperature_lag_starts_at_steady_state_and_follows_a_step_g5() -> None:
    values = np.array([20.0] * 5 + [40.0] * 100)
    lagged = first_order_lag(values, 420.0, 60.0)
    assert lagged[0] == 20.0 and lagged[4] == 20.0
    after_tau = lagged[5 + 7 - 1]  # 7 steps of 60 s = one time constant after the step
    assert after_tau == pytest.approx(20.0 + 20.0 * (1 - np.exp(-1)), abs=1e-9)
    assert lagged[-1] == pytest.approx(40.0, abs=1e-3)
