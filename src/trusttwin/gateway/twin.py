"""The digital twin (P1.6): one residual record (contract C6) per accepted main-panel reading.

For each reading the twin predicts, from the weather alone, what the 100 W main panel should
deliver (`twin_weather`, `twin_model`; physics spec §7) and records measured minus predicted. In
PWM mode (the default) it compares **current**; in MPPT mode, **power** (§7.1, §7.2).

A step is compared only when the comparison means something. Otherwise it is `not_checked` with
one reason, the first that applies in this order:

1. `no_weather`: no PVGIS weather for the reading's date (hardware runs, real boards).
2. `weather_gap`: the weather comes partly from a PVGIS data-gap hour.
3. `low_sun`: sun below `min_sun_elevation_deg` or panel irradiance below `min_poa_w_m2`.
4. `missing_value`: a value the comparison needs was sent empty (C1 missing value, NaN in C3).
5. `controller_limited` (PWM only): the battery is full and the controller throttles the panel,
   seen as `V_meas >= V_abs(T_a) - 0.2 V` (§7.3).

The order puts reasons outside the node's control first, so a skip is put down to the node (whose
own voltage decides `controller_limited`, which a forger with the main key can fake: threat model
D-02) only when nothing external explains it. A `not_checked` step never counts as passed (SR-22).

Predicted values and the residual are filled in wherever they can be computed, also on
not-checked steps: P2.5's one-sided bound on controller-limited steps (§7.3) needs them. Consumers
must therefore filter on `status`, never on whether `residual` is set.

The twin reads only the reading's values and the weather. It never takes the DS18B20 temperature
(§5.4), never sees labels or the simulator's truth (hard rule 1), and does not decide whether a
residual is a fault: that is CUSUM's (P2.6) and the reference check's (P2.5). Late readings
(resent after a link loss) are evaluated like any other and keep `late = true`; trust and decisions
must drop them.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import pandas as pd

from trusttwin.gateway.twin_model import predict
from trusttwin.gateway.twin_params import TwinParams
from trusttwin.gateway.twin_weather import weather_at
from trusttwin.store.records import StoredReading

MAIN = "main"
# Readings carry 3 decimals (C1) but the threshold is a float, so a reading equal to it can land
# 1e-15 V below it. Within this tolerance it counts as at the threshold: limited, not compared.
VOLTAGE_EPS_V = 1e-9


class Status(StrEnum):
    CHECKED = "checked"
    NOT_CHECKED = "not_checked"


class Reason(StrEnum):
    """Why a step was not compared, in priority order (the first that applies is recorded)."""

    NO_WEATHER = "no_weather"
    WEATHER_GAP = "weather_gap"
    LOW_SUN = "low_sun"
    MISSING_VALUE = "missing_value"
    CONTROLLER_LIMITED = "controller_limited"


@dataclass(frozen=True, slots=True)
class ResidualRecord:
    """Contract C6 (draft): the twin's verdict-free comparison for one main-panel reading.

    Units are in the names. `None` means "could not be computed" (no weather, or a missing
    measurement), never zero. `residual` is measured minus predicted for the quantity `compared`
    (A for current, W for power); `residual_norm` divides it by the panel's rated Isc (current)
    or Pmp (power), so it reads as a fraction of the panel's rating at any light level.
    """

    site_id: str
    device_id: str
    boot_id: str
    seq: int
    ts_ms: int
    late: bool
    status: Status
    reason: Reason | None
    mode: str  # controller type from twin.yaml: "pwm" or "mppt"
    compared: str  # "current" (pwm) or "power" (mppt)
    poa_w_m2: float | None  # twin's plane-of-array irradiance (isotropic)
    temp_air_c: float | None  # weather air temperature
    temp_cell_twin_c: float | None  # Ross, from the weather (never the reading)
    current_twin_a: float | None
    power_twin_w: float | None
    voltage_meas_v: float | None
    current_meas_a: float | None
    power_meas_w: float | None
    limited_threshold_v: float | None  # V_abs(T_a) - margin; PWM only
    residual: float | None
    residual_norm: float | None


class Twin:
    """The twin for every site it has weather for.

    `weather` maps a site_id to its PVGIS hourly table (`twin_weather.load_hourly`); a site
    without one gets `no_weather` on every step, so a missing file never stops the gateway.
    """

    def __init__(self, params: TwinParams, weather: Mapping[str, pd.DataFrame]) -> None:
        self._params = params
        self._weather = dict(weather)

    @property
    def params(self) -> TwinParams:
        return self._params

    def evaluate(self, readings: Sequence[StoredReading]) -> list[ResidualRecord]:
        """One record per reading, in the order given. Only main-panel readings are accepted."""
        for r in readings:
            if r.identity.device_id != MAIN:
                raise ValueError(
                    f"the twin models the main panel only, got {r.identity.device_id!r} "
                    f"from {r.identity.site_id!r} (the reference panel is P2.5's)"
                )
        records: list[ResidualRecord | None] = [None] * len(readings)
        by_site: dict[str, list[int]] = {}
        for i, r in enumerate(readings):
            by_site.setdefault(r.identity.site_id, []).append(i)
        for site_id, idx in by_site.items():
            site_records = self._evaluate_site(site_id, [readings[i] for i in idx])
            for i, record in zip(idx, site_records, strict=True):
                records[i] = record
        return [r for r in records if r is not None]

    def _evaluate_site(self, site_id: str, readings: list[StoredReading]) -> list[ResidualRecord]:
        p = self._params
        site = p.site(site_id)  # an unknown site is a configuration error, raised here
        times = [r.ts_ms for r in readings]
        hourly = self._weather.get(site_id)
        if hourly is None:
            n = len(readings)
            nan = np.full(n, np.nan)
            poa, temp_air, elevation = nan, nan, nan
            no_weather, gap = np.ones(n, dtype=bool), np.zeros(n, dtype=bool)
        else:
            w = weather_at(hourly, site, p, times)
            poa, temp_air, elevation = w.poa_global, w.temp_air, w.solar_elevation
            no_weather, gap = w.no_weather, w.weather_gap
        pred = predict(poa, temp_air, p.panel, p.controller)
        pwm = p.controller.type == "pwm"

        out = []
        for k, r in enumerate(readings):
            v, i, pw = r.sample.voltage_v, r.sample.current_a, r.sample.power_w
            threshold = (
                p.controller.limited_threshold_v(float(temp_air[k]))
                if pwm and not no_weather[k]
                else None
            )
            if no_weather[k]:
                reason: Reason | None = Reason.NO_WEATHER
            elif gap[k]:
                reason = Reason.WEATHER_GAP
            elif elevation[k] < p.compare.min_sun_elevation_deg or poa[k] < p.compare.min_poa_w_m2:
                reason = Reason.LOW_SUN
            elif (math.isnan(i) or math.isnan(v)) if pwm else math.isnan(pw):
                reason = Reason.MISSING_VALUE
            elif pwm and threshold is not None and v >= threshold - VOLTAGE_EPS_V:
                reason = Reason.CONTROLLER_LIMITED
            else:
                reason = None

            predicted = float(pred.current_a[k] if pwm else pred.power_w[k])
            measured = i if pwm else pw
            rating = p.panel.isc_stc_a if pwm else p.panel.pmp_stc_w
            residual = _value(measured - predicted)
            out.append(
                ResidualRecord(
                    site_id=site_id,
                    device_id=MAIN,
                    boot_id=r.boot_id,
                    seq=r.seq,
                    ts_ms=r.ts_ms,
                    late=r.late,
                    status=Status.CHECKED if reason is None else Status.NOT_CHECKED,
                    reason=reason,
                    mode=p.controller.type,
                    compared="current" if pwm else "power",
                    poa_w_m2=_value(poa[k]),
                    temp_air_c=_value(temp_air[k]),
                    temp_cell_twin_c=_value(pred.temp_cell_c[k]),
                    current_twin_a=_value(pred.current_a[k]),
                    power_twin_w=_value(pred.power_w[k]),
                    voltage_meas_v=_value(v),
                    current_meas_a=_value(i),
                    power_meas_w=_value(pw),
                    limited_threshold_v=threshold,
                    residual=residual,
                    residual_norm=None if residual is None else residual / rating,
                )
            )
        return out


def _value(x: float) -> float | None:
    """A finite float, or None for NaN (missing measurement or no weather)."""
    x = float(x)
    return None if math.isnan(x) else x
