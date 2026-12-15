"""Battery, PWM charge controller and load of one site, one step at a time (physics §6.4, §10).

The main panel charges a 12 V battery through a PWM controller; the battery feeds a small DC load.
The controller decides where on the panel's I-V curve the panel sits, so this is where the main
panel's current and voltage are finally fixed. The state that carries from step to step is the
battery's state of charge (SOC) and whether the load is connected.

Stages by SOC (§10.3): bulk below 0.85 (switch closed, the battery takes everything), absorption
from 0.85 (battery held at V_abs, accepted current tapers to C/100), float at 1.0 (held at V_float).

Three cases §10.3 left undefined, filled by P1.3 and accepted into the spec by the gate P0 review:

- **G2:** in absorption or float, if the panel cannot supply what the battery would accept plus the
  load, the battery cannot be held at V_abs / V_float. The switch stays closed and the battery sits
  at its natural voltage, V_oc(SOC) + I x R_int, as in bulk.
- **G3:** "current accepted" in absorption is the battery's charging current. The load and the
  controller's own draw are supplied on top of it.
- **G4:** in float, the panel covers the controller's self-consumption as well as the load whenever
  it can. Otherwise that 10 mA would pull SOC just below 1.0 every step and the controller would
  flicker between float and absorption.

Three more readings of §10.4 / §10.5, likewise accepted into the spec by the gate P0 review:

- **G7** (§10.4): the load draws constant power, so its current is P / V_batt. The spec gives the
  load only as powers.
- **G8** (§10.5): curtailed power is (1 - d) x V_on x I_on, what the panel would have given at the
  switch-on point during the off part of the PWM cycle. It is reported only, outside the balance.
- **G9** (§10.5 says "averaged over the step"): every step is solved once, at the step's weather
  and the SOC it starts with, and those values are held for the whole step.

Every step checks the per-step energy balance of §10.5 (FR-SIM-02):
P_pv = P_wire + P_ctrl + P_batt,in + P_load,served + P_ctrl,self.
"""

from __future__ import annotations

from dataclasses import dataclass

from trusttwin.simulator.panel import MAX_ITERATIONS, TOLERANCE_A, DiodeParams
from trusttwin.simulator.params import Plant

BULK, ABSORPTION, FLOAT = "bulk", "absorption", "float"


@dataclass(frozen=True, slots=True)
class PowerStep:
    """What happened on the power side during one step (powers in W, currents in A, volts in V)."""

    stage: str
    duty: float  # PWM duty d, 1 when the switch stays closed
    v_main: float  # main panel voltage the node measures (average over the step)
    i_main: float  # main panel current the node measures (average over the step)
    v_batt: float
    i_batt: float  # positive when charging
    i_load: float
    load_connected: bool
    load_demand_w: float
    pv_w: float  # power the panel delivered
    wire_w: float
    ctrl_w: float
    batt_in_w: float
    load_served_w: float
    self_w: float
    unserved_w: float
    curtailed_w: float  # power the panel could have given at the switch-on point but was refused
    soc_after: float
    balance_residual: float  # relative error of the §10.5 balance
    on_curve_error_a: float  # |I - I(V)| of the switch-on operating point


@dataclass(frozen=True, slots=True)
class _Closed:
    i: float
    v_pv: float
    v_batt: float
    i_load: float


class PowerSystem:
    """One site's battery, controller and load; call `step` once per simulator step."""

    def __init__(self, plant: Plant) -> None:
        self.battery = plant.battery
        self.controller = plant.controller
        self.wiring = plant.wiring
        self.load = plant.load
        self.soc = plant.battery.initial_soc
        self.load_connected = plant.battery.initial_soc > plant.load.disconnect_soc

    def ocv(self, soc: float) -> float:
        return self.battery.ocv_empty_v + self.battery.ocv_slope_v * soc

    def held_voltage(self, base_25c: float, temp_air: float) -> float:
        """V_abs or V_float, temperature-compensated with the battery at air temperature (§10.2)."""
        return base_25c + self.battery.temp_comp_v_per_c * (temp_air - 25.0)

    def step(
        self, main: DiodeParams, temp_air: float, load_demand_w: float, dt_s: float
    ) -> PowerStep:
        self._update_load_switch()
        demand = load_demand_w
        p_load = demand if self.load_connected else 0.0
        i_self = self.controller.self_consumption_a
        voc = main.open_circuit_voltage()

        if self.soc < self.controller.absorption_soc:
            result = self._closed_step(main, BULK, p_load, i_self, voc)
        else:
            if self.soc < self.controller.float_soc:
                stage = ABSORPTION
                v_held = self.held_voltage(self.battery.v_abs_25c_v, temp_air)
                full = self._solve_closed(main, p_load, i_self).i
                span = self.controller.float_soc - self.controller.absorption_soc
                frac = (self.soc - self.controller.absorption_soc) / span
                accepted = full + (self.controller.taper_end_a - full) * frac  # G3: battery only
            else:
                stage = FLOAT
                v_held = self.held_voltage(self.battery.v_float_25c_v, temp_air)
                accepted = 0.0  # §10.3: the load's current only (G4: and the controller's)
            result = self._held_step(main, stage, v_held, accepted, p_load, i_self, voc)

        stage, duty, v_on, i_on, v_meas, i_meas, v_batt, i_batt, i_load = result
        pv_w = duty * v_on * i_on
        wire_w = duty * i_on * i_on * self.wiring.r_wire_ohm
        ctrl_w = duty * self.wiring.v_ctrl_v * i_on
        batt_in_w = v_batt * i_batt
        load_served_w = v_batt * i_load
        self_w = v_batt * i_self
        terms = (pv_w, wire_w, ctrl_w, batt_in_w, load_served_w, self_w)
        scale = max(abs(t) for t in terms)
        residual = pv_w - (wire_w + ctrl_w + batt_in_w + load_served_w + self_w)
        on_curve = abs(i_on - main.current(v_on)) if i_on > 0 else 0.0

        self._update_soc(i_batt, dt_s)
        return PowerStep(
            stage=stage,
            duty=duty,
            v_main=v_meas,
            i_main=i_meas,
            v_batt=v_batt,
            i_batt=i_batt,
            i_load=i_load,
            load_connected=self.load_connected,
            load_demand_w=demand,
            pv_w=pv_w,
            wire_w=wire_w,
            ctrl_w=ctrl_w,
            batt_in_w=batt_in_w,
            load_served_w=load_served_w,
            self_w=self_w,
            unserved_w=demand - load_served_w if not self.load_connected else 0.0,
            curtailed_w=(1.0 - duty) * v_on * i_on,  # G8
            soc_after=self.soc,
            balance_residual=abs(residual) / scale if scale > 0 else 0.0,
            on_curve_error_a=on_curve,
        )

    # -- the two ways the controller can run ------------------------------------------------------

    def _closed_step(self, main: DiodeParams, stage: str, p_load: float, i_self: float, voc: float):
        c = self._solve_closed(main, p_load, i_self)
        i_batt = c.i - c.i_load - i_self
        # G1: with no current the panel is cut off; its terminals show the open-circuit voltage.
        v_meas = c.v_pv if c.i > 0 else voc
        return stage, 1.0, c.v_pv, c.i, v_meas, c.i, c.v_batt, i_batt, c.i_load

    def _held_step(
        self,
        main: DiodeParams,
        stage: str,
        v_held: float,
        accepted: float,
        p_load: float,
        i_self: float,
        voc: float,
    ):
        i_load = p_load / v_held  # G7: constant-power load
        needed = accepted + i_load + i_self
        i_on, v_on = self._solve_at_battery_voltage(main, v_held)
        if i_on <= needed:  # G2: the panel cannot hold the battery at the set voltage
            return self._closed_step(main, stage, p_load, i_self, voc)
        duty = needed / i_on
        v_meas = duty * v_on + (1.0 - duty) * voc  # §6.4: average over the pulses
        i_batt = duty * i_on - i_load - i_self
        return stage, duty, v_on, i_on, v_meas, duty * i_on, v_held, i_batt, i_load

    def _solve_closed(self, main: DiodeParams, p_load: float, i_self: float) -> _Closed:
        """Switch closed, §6.4: V_pv = V_batt + I R_wire + V_ctrl, V_batt = V_oc + I_batt R_int.

        Solved by fixed-point iteration, since the battery voltage and the current depend on each
        other through the wiring and the battery's internal resistance.
        """
        ocv = self.ocv(self.soc)
        i, v_batt = 0.0, ocv
        for _ in range(MAX_ITERATIONS):
            i_load = p_load / v_batt
            v_batt_next = ocv + (i - i_load - i_self) * self.battery.r_int_ohm
            v_pv = v_batt_next + i * self.wiring.r_wire_ohm + self.wiring.v_ctrl_v
            i_next = main.current(v_pv)
            done = abs(i_next - i) < TOLERANCE_A and abs(v_batt_next - v_batt) < 1e-12
            i, v_batt = i_next, v_batt_next
            if done:
                i_load = p_load / v_batt
                v_batt = ocv + (i - i_load - i_self) * self.battery.r_int_ohm
                v_pv = v_batt + i * self.wiring.r_wire_ohm + self.wiring.v_ctrl_v
                return _Closed(i=i, v_pv=v_pv, v_batt=v_batt, i_load=i_load)
        raise ArithmeticError("closed-switch operating point did not converge")

    def _solve_at_battery_voltage(self, main: DiodeParams, v_batt: float) -> tuple[float, float]:
        """Switch-on point with the battery held at `v_batt`: I = I(v_batt + I R_wire + V_ctrl)."""
        i = 0.0
        for _ in range(MAX_ITERATIONS):
            v_on = v_batt + i * self.wiring.r_wire_ohm + self.wiring.v_ctrl_v
            i_next = main.current(v_on)
            if abs(i_next - i) < TOLERANCE_A:
                return i_next, v_batt + i_next * self.wiring.r_wire_ohm + self.wiring.v_ctrl_v
            i = i_next
        raise ArithmeticError("held-voltage operating point did not converge")

    # -- state ------------------------------------------------------------------------------------

    def _update_load_switch(self) -> None:
        """Low-voltage disconnect with hysteresis (§10.4): off at SOC 0.5, back on at 0.6."""
        if self.load_connected and self.soc <= self.load.disconnect_soc:
            self.load_connected = False
        elif not self.load_connected and self.soc >= self.load.reconnect_soc:
            self.load_connected = True

    def _update_soc(self, i_batt: float, dt_s: float) -> None:
        """SOC += (eta_c I_chg - I_dis / eta_d) dt / C, clipped to [0, 1] (§10.2).

        The step's current is held for all of dt (G9).
        """
        b = self.battery
        charge = i_batt * b.charge_efficiency if i_batt > 0 else i_batt / b.discharge_efficiency
        self.soc = min(1.0, max(0.0, self.soc + charge * dt_s / 3600.0 / b.capacity_ah))
