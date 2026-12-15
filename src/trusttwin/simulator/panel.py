"""Panel physics: cell temperature (physics §5) and the single-diode panel (§6.1-§6.5).

A panel has no single output: it can sit anywhere on its current-voltage (I-V) curve, and whatever
it is connected to picks the point. The single-diode model describes that whole curve from five
parameters, fitted once from the datasheet values (§6.1) and moved to the actual light and
temperature at every step (§6.3). The twin (P1.6) uses a simpler model on purpose (§7, FR-SIM-05).

**Assumption G1 (pending P0.6 review):** §6.4 does not cover darkness or very weak light, where the
panel's open-circuit voltage is below the voltage it is connected to. The formula would then give a
small negative current, and pvlib divides by zero at exactly 0 W/m2. Real charge controllers block
reverse current, so the current is 0, and the voltage a node measures is the panel's open-circuit
voltage (0 V in darkness).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pvlib
from numpy.typing import NDArray
from pvlib.ivtools.sdm import fit_desoto_batzelis

from trusttwin.simulator.params import Panel, Thermal

MAX_ITERATIONS = 100
TOLERANCE_A = 1e-13


@dataclass(frozen=True, slots=True)
class DiodeParams:
    """Single-diode parameters at one operating condition (the output of calcparams_desoto)."""

    photocurrent: float
    saturation_current: float
    resistance_series: float
    resistance_shunt: float
    n_ns_vth: float

    @property
    def dark(self) -> bool:
        return self.photocurrent <= 0.0

    def current(self, voltage: float) -> float:
        """Current the panel delivers at `voltage`, never negative (G1: reverse current blocked)."""
        if self.dark:
            return 0.0
        i = float(pvlib.pvsystem.i_from_v(voltage, *self._args()))
        return max(i, 0.0)

    def open_circuit_voltage(self) -> float:
        if self.dark:
            return 0.0
        return max(float(pvlib.pvsystem.v_from_i(0.0, *self._args())), 0.0)

    def _args(self) -> tuple[float, float, float, float, float]:
        return (
            self.photocurrent,
            self.saturation_current,
            self.resistance_series,
            self.resistance_shunt,
            self.n_ns_vth,
        )


class PanelModel:
    """One panel's I-V curve: reference parameters fitted from its datasheet once (§6.1)."""

    def __init__(self, panel: Panel) -> None:
        self.panel = panel
        self.alpha_sc_a_per_c = panel.alpha_isc_per_c * panel.isc_stc_a
        fit = fit_desoto_batzelis(
            v_mp=panel.vmp_stc_v,
            i_mp=panel.imp_stc_a,
            v_oc=panel.voc_stc_v,
            i_sc=panel.isc_stc_a,
            alpha_sc=self.alpha_sc_a_per_c,
            beta_voc=panel.beta_voc_per_c * panel.voc_stc_v,
        )
        self.reference = {k: float(v) for k, v in fit.items()}

    def at(self, g_eff: float, t_cell: float) -> DiodeParams:
        """Parameters at effective irradiance `g_eff` (W/m2) and cell temperature `t_cell`, §6.3."""
        if g_eff <= 0.0:
            return DiodeParams(0.0, 0.0, self.reference["R_s"], np.inf, 1.0)
        il, i0, rs, rsh, nnsvth = pvlib.pvsystem.calcparams_desoto(
            np.array([g_eff]),
            np.array([t_cell]),
            alpha_sc=self.reference["alpha_sc"],
            a_ref=self.reference["a_ref"],
            I_L_ref=self.reference["I_L_ref"],
            I_o_ref=self.reference["I_o_ref"],
            R_sh_ref=self.reference["R_sh_ref"],
            R_s=self.reference["R_s"],
        )
        return DiodeParams(
            float(np.asarray(il)[0]),
            float(np.asarray(i0)[0]),
            float(np.asarray(rs).ravel()[0]),
            float(np.asarray(rsh)[0]),
            float(np.asarray(nnsvth)[0]),
        )


def module_wind(wind_10m: NDArray[np.float64], thermal: Thermal) -> NDArray[np.float64]:
    """Wind at module height from the 10 m value, power law (§5.1)."""
    return np.asarray(
        pvlib.atmosphere.windspeed_powerlaw(
            wind_10m,
            height_reference=thermal.wind_reference_height_m,
            height_desired=thermal.module_height_m,
            exponent=thermal.wind_exponent,
        ),
        dtype=np.float64,
    )


def cell_temperature(
    poa_global: NDArray[np.float64],
    temp_air: NDArray[np.float64],
    wind_module: NDArray[np.float64],
    thermal: Thermal,
    *,
    shorted_efficiency: float = 0.0,
) -> NDArray[np.float64]:
    """Faiman cell temperature (§5.2).

    `shorted_efficiency` is the STC efficiency of a panel that delivers no power (the shorted
    reference, D1): the light it would have turned into electricity becomes heat as well, so
    T_c = T_a + G (1 + eta) / (u0 + u1 ws). For a panel under load it is 0, the plain equation.
    """
    u = thermal.faiman_u0 + thermal.faiman_u1 * wind_module
    return temp_air + poa_global * (1.0 + shorted_efficiency) / u


def back_temperature(
    t_cell: NDArray[np.float64], poa_global: NDArray[np.float64], thermal: Thermal
) -> NDArray[np.float64]:
    """Back-of-module temperature a DS18B20 reads: T_m = T_c - (G_poa / 1000) x dT_cond (§5.4)."""
    return t_cell - poa_global / 1000.0 * thermal.back_gap_c_at_1000


def shorted_current(params: DiodeParams, shunt_ohm: float) -> float:
    """Reference panel shorted through its shunt (§6.5): solve I = f(I x R_shunt) from I = 0."""
    if params.dark:
        return 0.0
    i = 0.0
    for _ in range(MAX_ITERATIONS):
        nxt = params.current(i * shunt_ohm)
        if abs(nxt - i) < TOLERANCE_A:
            return nxt
        i = nxt
    raise ArithmeticError("reference current did not converge")
