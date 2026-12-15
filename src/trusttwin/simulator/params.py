"""Plant parameters: read `plant.yaml` into frozen dataclasses, refusing unknown or missing keys.

The physics spec (docs/design/physics.md) says every PLACEHOLDER value is read from configuration
and never hard-coded, so replacing a part in P4.8 / P5.8 is a file edit. Strict loading matters
because a misspelt key would otherwise silently keep a default and change every result unnoticed.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import types
import typing
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

DEFAULT_PLANT_FILE = Path(__file__).with_name("plant.yaml")


class ParameterError(ValueError):
    """The plant file or an experiment config cannot be used as written."""


@dataclasses.dataclass(frozen=True, slots=True)
class Simulation:
    start_date: dt.date
    weather_years: tuple[int, int]
    gap_min_elevation_deg: float
    index_min_elevation_deg: float


@dataclasses.dataclass(frozen=True, slots=True)
class Site:
    latitude: float
    longitude: float
    altitude_m: float
    tilt_deg: float
    azimuth_deg: float
    albedo: float


@dataclasses.dataclass(frozen=True, slots=True)
class Panel:
    pmp_stc_w: float
    vmp_stc_v: float
    imp_stc_a: float
    voc_stc_v: float
    isc_stc_a: float
    cells_in_series: int
    alpha_isc_per_c: float
    beta_voc_per_c: float
    gamma_pmp_per_c: float
    noct_c: float
    area_m2: float
    fuse_a: float

    @property
    def efficiency_stc(self) -> float:
        """STC efficiency Pmp / (1000 W/m2 x area): also heat on a shorted panel."""
        return self.pmp_stc_w / (1000.0 * self.area_m2)


@dataclasses.dataclass(frozen=True, slots=True)
class Panels:
    main: Panel
    reference: Panel


@dataclasses.dataclass(frozen=True, slots=True)
class Thermal:
    faiman_u0: float
    faiman_u1: float
    module_height_m: float
    wind_reference_height_m: float
    wind_exponent: float
    back_gap_c_at_1000: float


@dataclasses.dataclass(frozen=True, slots=True)
class Optics:
    iam_n: float
    iam_k_per_m: float
    iam_l_m: float


@dataclasses.dataclass(frozen=True, slots=True)
class Wiring:
    r_wire_ohm: float
    v_ctrl_v: float


@dataclasses.dataclass(frozen=True, slots=True)
class Battery:
    nominal_v: float
    capacity_ah: float
    ocv_empty_v: float
    ocv_slope_v: float
    r_int_ohm: float
    charge_efficiency: float
    discharge_efficiency: float
    v_abs_25c_v: float
    v_float_25c_v: float
    temp_comp_v_per_c: float
    initial_soc: float


@dataclasses.dataclass(frozen=True, slots=True)
class Controller:
    type: str
    absorption_soc: float
    float_soc: float
    taper_end_a: float
    self_consumption_a: float


@dataclasses.dataclass(frozen=True, slots=True)
class LoadPart:
    name: str
    power_w: float
    start_hour: float
    end_hour: float


@dataclasses.dataclass(frozen=True, slots=True)
class Load:
    timezone: str
    parts: tuple[LoadPart, ...]
    disconnect_soc: float
    reconnect_soc: float


@dataclasses.dataclass(frozen=True, slots=True)
class ShuntPair:
    main: float
    reference: float


@dataclasses.dataclass(frozen=True, slots=True)
class Ina226:
    shunt_ohm: ShuntPair
    shunt_full_scale_v: float
    shunt_lsb_v: float
    bus_lsb_v: float
    bus_full_scale_v: float
    averaging: int
    power_lsb_per_current_lsb: int
    gain_sigma: float
    offset_sigma_v: float
    bus_gain_sigma: float


@dataclasses.dataclass(frozen=True, slots=True)
class Ds18b20:
    offset_max_c: float
    resolution_c: float
    time_constant_s: float


@dataclasses.dataclass(frozen=True, slots=True)
class Sensors:
    ina226: Ina226
    ds18b20: Ds18b20


@dataclasses.dataclass(frozen=True, slots=True)
class Plant:
    """Everything the simulator needs besides the experiment config and the weather files."""

    simulation: Simulation
    sites: Mapping[str, Site]
    panels: Panels
    thermal: Thermal
    optics: Optics
    wiring: Wiring
    battery: Battery
    controller: Controller
    load: Load
    sensors: Sensors

    def panel(self, device_id: str) -> Panel:
        return getattr(self.panels, device_id)

    def shunt_ohm(self, device_id: str) -> float:
        return getattr(self.sensors.ina226.shunt_ohm, device_id)


def load_plant(path: Path = DEFAULT_PLANT_FILE) -> Plant:
    """Read and check a plant file; raise ParameterError naming the first problem."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    plant = _build(Plant, data, "plant")
    _check(plant)
    return plant


def _check(plant: Plant) -> None:
    """Relations between values that the types alone cannot express."""
    if plant.controller.type != "pwm":
        # The spec lists MPPT as an option (§6.4, §10.3); P1.3 builds the PWM default only.
        raise ParameterError(f"controller.type {plant.controller.type!r}: only 'pwm' is built")
    for name, panel in (("main", plant.panels.main), ("reference", plant.panels.reference)):
        if not 0 < panel.imp_stc_a < panel.isc_stc_a or not 0 < panel.vmp_stc_v < panel.voc_stc_v:
            raise ParameterError(f"panels.{name}: need 0 < Imp < Isc and 0 < Vmp < Voc")
    b = plant.battery
    if not 0 <= b.initial_soc <= 1:
        raise ParameterError("battery.initial_soc must be in [0, 1]")
    if not 0 < plant.load.disconnect_soc < plant.load.reconnect_soc <= 1:
        raise ParameterError("load: need 0 < disconnect_soc < reconnect_soc <= 1")
    if not 0 < plant.controller.absorption_soc < plant.controller.float_soc <= 1:
        raise ParameterError("controller: need 0 < absorption_soc < float_soc <= 1")
    first, last = plant.simulation.weather_years
    if first > last:
        raise ParameterError("simulation.weather_years must be [first, last]")


def _build(cls: Any, value: Any, where: str) -> Any:
    """Turn parsed YAML into `cls`, checking keys and types on the way."""
    origin = typing.get_origin(cls)
    if dataclasses.is_dataclass(cls):
        if not isinstance(value, dict):
            raise ParameterError(f"{where} must be a mapping")
        hints = typing.get_type_hints(cls)
        names = [f.name for f in dataclasses.fields(cls)]
        unknown = sorted(set(value) - set(names))
        missing = [n for n in names if n not in value]
        if unknown:
            raise ParameterError(f"{where}: unknown keys {unknown}")
        if missing:
            raise ParameterError(f"{where}: missing keys {missing}")
        return cls(**{n: _build(hints[n], value[n], f"{where}.{n}") for n in names})
    if origin is Mapping:
        _, item = typing.get_args(cls)
        if not isinstance(value, dict) or not value:
            raise ParameterError(f"{where} must be a non-empty mapping")
        return types.MappingProxyType(
            {k: _build(item, v, f"{where}.{k}") for k, v in value.items()}
        )
    if origin is tuple:
        args = typing.get_args(cls)
        if not isinstance(value, list):
            raise ParameterError(f"{where} must be a list")
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_build(args[0], v, f"{where}[{i}]") for i, v in enumerate(value))
        if len(value) != len(args):
            raise ParameterError(f"{where} must have {len(args)} items")
        return tuple(
            _build(a, v, f"{where}[{i}]") for i, (a, v) in enumerate(zip(args, value, strict=True))
        )
    if cls is float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ParameterError(f"{where} must be a number")
        return float(value)
    if cls is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ParameterError(f"{where} must be an integer")
        return value
    if cls is str:
        if not isinstance(value, str):
            raise ParameterError(f"{where} must be text")
        return value
    if cls is dt.date:
        if isinstance(value, dt.datetime) or not isinstance(value, dt.date):
            raise ParameterError(f"{where} must be a date like 2023-06-20")
        return value
    raise TypeError(f"no loader for {cls!r} at {where}")  # a programming error, not a config error
