"""The twin's panel model: what the 100 W main panel should deliver in this weather (physics §7).

Deliberately simpler than the simulator's single-diode model (§7.4), so the residual shows faults
and forgeries instead of two copies of the same model agreeing:

- Cell temperature: Ross with NOCT (§5.3), from the plane-of-array irradiance and the *weather's*
  air temperature, never the reading's DS18B20 value (§5.4: a forged field must not move the twin).
- Current (§7.2): `I_twin = kappa x Isc_stc x G / 1000 x (1 + alpha_Isc x (T_c - 25))`, what a PWM
  controller lets through at battery voltage. pvlib has no function for this line.
- Power (§7.1): PVWatts, the maximum power the panel could give: what an MPPT controller takes and
  what energy forecasts (P4.2) need.

Both predictions are made on every step; the controller mode only decides which one the residual
compares. NaN weather (a `no_weather` step) gives NaN predictions, never a number.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pvlib
from numpy.typing import ArrayLike, NDArray

from trusttwin.gateway.twin_params import Controller, Panel

T_REF_C = 25.0
G_STC_W_M2 = 1000.0


@dataclass(frozen=True, slots=True)
class Prediction:
    """The twin's prediction at each step, in the order of the weather it was given."""

    temp_cell_c: NDArray[np.float64]
    current_a: NDArray[np.float64]  # I_twin, PWM operating point (§7.2)
    power_w: NDArray[np.float64]  # P_twin, maximum power (§7.1)


def cell_temperature(
    poa_global: ArrayLike, temp_air: ArrayLike, panel: Panel
) -> NDArray[np.float64]:
    """Ross model with NOCT (§5.3): T_c = T_a + (NOCT - 20) / 800 x G."""
    return np.asarray(
        pvlib.temperature.ross(
            np.asarray(poa_global, dtype=np.float64),
            np.asarray(temp_air, dtype=np.float64),
            noct=panel.noct_c,
        ),
        dtype=np.float64,
    )


def predict(
    poa_global: ArrayLike, temp_air: ArrayLike, panel: Panel, controller: Controller
) -> Prediction:
    """Cell temperature, I_twin and P_twin from each step's panel irradiance and air temperature."""
    g = np.clip(np.asarray(poa_global, dtype=np.float64), 0.0, None)  # NaN stays NaN
    t_cell = cell_temperature(g, temp_air, panel)
    current = (
        controller.kappa
        * panel.isc_stc_a
        * (g / G_STC_W_M2)
        * (1.0 + panel.alpha_isc_per_c * (t_cell - T_REF_C))
    )
    power = np.asarray(
        pvlib.pvsystem.pvwatts_dc(
            g, t_cell, pdc0=panel.pmp_stc_w, gamma_pdc=panel.gamma_pmp_per_c, temp_ref=T_REF_C
        ),
        dtype=np.float64,
    )
    return Prediction(temp_cell_c=t_cell, current_a=current, power_w=power)
