"""What each node's sensors report, from the true values (physics §11).

Detectors must see realistic readings, not the simulator's exact physics; otherwise every check
looks better than it would on real hardware. Each device gets errors drawn once per run (a
calibration that is slightly off) and noise per reading, then the values are quantised and clipped
like the real chips do.

Randomness: one `numpy.random.Generator` per device, seeded from the run seed and the device's
fixed position (site index in SITE_ORDER, device index in DEVICE_IDS). Adding or removing a site
therefore never changes another device's noise, and the same seed always gives the same readings
(hard rule 5).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from trusttwin.common import DEVICE_IDS
from trusttwin.simulator.config import SITE_ORDER
from trusttwin.simulator.params import Ds18b20, Ina226


def device_rng(seed: int, site: str, device_id: str) -> np.random.Generator:
    """The device's own random stream (independent of which other sites the run includes)."""
    key = (SITE_ORDER.index(site), DEVICE_IDS.index(device_id))
    return np.random.default_rng(np.random.SeedSequence(seed, spawn_key=key))


@dataclass(frozen=True, slots=True)
class Readings:
    voltage_v: NDArray[np.float64]
    current_a: NDArray[np.float64]
    power_w: NDArray[np.float64]
    temperature_c: NDArray[np.float64]


def read_sensors(
    rng: np.random.Generator,
    shunt_ohm: float,
    ina: Ina226,
    ds: Ds18b20,
    *,
    current_a: NDArray[np.float64],
    voltage_v: NDArray[np.float64],
    back_temp_c: NDArray[np.float64],
    timestep_s: float,
) -> Readings:
    """Readings for one device over the whole run. The draw order below is fixed: changing it
    changes every reading for a given seed."""
    n = len(current_a)
    # Once per run (§11.1 step 1, step 4; §11.2).
    gain = rng.normal(0.0, ina.gain_sigma)
    offset_v = rng.normal(0.0, ina.offset_sigma_v)
    bus_gain = rng.normal(0.0, ina.bus_gain_sigma)
    temp_offset = rng.uniform(-ds.offset_max_c, ds.offset_max_c)
    # Per reading (§11.1 step 2): averaging 16 samples divides the noise by 4.
    noise_v = rng.normal(0.0, ina.shunt_lsb_v / np.sqrt(ina.averaging), size=n)

    current_lsb = ina.shunt_lsb_v / shunt_ohm
    shunt_v = current_a * shunt_ohm * (1.0 + gain) + offset_v + noise_v
    shunt_v = np.clip(
        _quantise(shunt_v, ina.shunt_lsb_v), -ina.shunt_full_scale_v, ina.shunt_full_scale_v
    )
    current = shunt_v / shunt_ohm  # calibration assumes the nominal shunt, so the gain error stays
    bus = np.clip(_quantise(voltage_v * (1.0 + bus_gain), ina.bus_lsb_v), 0.0, ina.bus_full_scale_v)
    # §11.1 step 5: the INA226 multiplies its own reported current and bus voltage.
    power = _quantise(np.abs(current * bus), current_lsb * ina.power_lsb_per_current_lsb)

    lagged = first_order_lag(back_temp_c, ds.time_constant_s, timestep_s)
    temperature = _quantise(lagged + temp_offset, ds.resolution_c)
    return Readings(voltage_v=bus, current_a=current, power_w=power, temperature_c=temperature)


def first_order_lag(
    values: NDArray[np.float64], time_constant_s: float, timestep_s: float
) -> NDArray[np.float64]:
    """Panel back temperature seen through the module's thermal lag (§11.2), exact discretisation.

    **Rule G5 (accepted into physics §11.2 by the gate P0 review):** the lag starts at the
    steady-state value of the first step, as if the panel had been in those conditions for a while.
    """
    out = np.empty_like(values)
    if len(values) == 0:
        return out
    alpha = 1.0 - np.exp(-timestep_s / time_constant_s)
    out[0] = values[0]
    for k in range(1, len(values)):
        out[k] = out[k - 1] + alpha * (values[k] - out[k - 1])
    return out


def _quantise(values: NDArray[np.float64], lsb: float) -> NDArray[np.float64]:
    return np.round(values / lsb) * lsb
