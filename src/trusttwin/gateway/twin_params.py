"""Digital-twin parameters: read `twin.yaml` into frozen dataclasses, refusing unknown keys.

The twin (P1.6) needs the main panel's datasheet values, the sites' panel planes and the
controller's absorption-voltage rule (physics spec §3, §4, §7). These live in the simulator's
`plant.yaml`, but the gateway may not import the simulator (hard rule 1: the simulator produces the
ground truth), so the twin keeps its own copy under the same key names and a test checks that the
two files agree.

Strict loading matters for the same reason as in the simulator: a misspelt key would otherwise
silently keep a default and shift every residual unnoticed. `from_mapping` does the checking, so a
test or the experiment runner can hand in a mapping; `load_twin_params` only reads the file that
ships with this package. The experiment config (C14) is not read here.
"""

from __future__ import annotations

import dataclasses
import math
import types
import typing
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

DEFAULT_TWIN_FILE = Path(__file__).with_name("twin.yaml")
CONTROLLER_TYPES = ("pwm", "mppt")


class TwinParameterError(ValueError):
    """The twin's parameters cannot be used as written."""


@dataclasses.dataclass(frozen=True, slots=True)
class Weather:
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
    voc_stc_v: float
    isc_stc_a: float
    alpha_isc_per_c: float
    gamma_pmp_per_c: float
    noct_c: float


@dataclasses.dataclass(frozen=True, slots=True)
class Controller:
    type: str
    kappa: float
    v_abs_25c_v: float
    temp_comp_v_per_c: float
    limited_margin_v: float

    def limited_threshold_v(self, temp_air_c: float) -> float:
        """Panel voltage at or above which the main panel is controller-limited (physics §7.3)."""
        v_abs = self.v_abs_25c_v + self.temp_comp_v_per_c * (temp_air_c - 25.0)
        return v_abs - self.limited_margin_v


@dataclasses.dataclass(frozen=True, slots=True)
class Compare:
    min_sun_elevation_deg: float
    min_poa_w_m2: float


@dataclasses.dataclass(frozen=True, slots=True)
class TwinParams:
    """Everything the twin needs besides the weather files and the readings."""

    weather: Weather
    sites: Mapping[str, Site]
    panel: Panel
    controller: Controller
    compare: Compare

    @classmethod
    def from_mapping(cls, data: object) -> TwinParams:
        """Build and check parameters from parsed YAML; TwinParameterError names the problem."""
        params = _build(cls, data, "twin")
        _check(params)
        return params

    def site(self, site_id: str) -> Site:
        try:
            return self.sites[site_id]
        except KeyError:
            raise TwinParameterError(f"no twin parameters for site {site_id!r}") from None


def load_twin_params(path: Path = DEFAULT_TWIN_FILE) -> TwinParams:
    """Read and check a twin parameter file."""
    return TwinParams.from_mapping(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def _check(params: TwinParams) -> None:
    """Relations between values that the types alone cannot express."""
    c = params.controller
    if c.type not in CONTROLLER_TYPES:
        raise TwinParameterError(f"controller.type {c.type!r}: must be one of {CONTROLLER_TYPES}")
    if not 0 < c.kappa <= 1:
        raise TwinParameterError("controller.kappa must be in (0, 1]")
    if c.limited_margin_v < 0:
        raise TwinParameterError("controller.limited_margin_v must be >= 0")
    p = params.panel
    if p.pmp_stc_w <= 0 or p.isc_stc_a <= 0 or p.voc_stc_v <= 0 or p.noct_c <= 20:
        raise TwinParameterError("panel: need Pmp, Isc, Voc > 0 and NOCT > 20 degC")
    for name, site in params.sites.items():
        if not -90 <= site.latitude <= 90 or not -180 <= site.longitude <= 180:
            raise TwinParameterError(f"sites.{name}: latitude or longitude out of range")
        if not 0 <= site.tilt_deg <= 90 or not 0 <= site.albedo <= 1:
            raise TwinParameterError(f"sites.{name}: need tilt in [0, 90] and albedo in [0, 1]")
    first, last = params.weather.weather_years
    if first > last:
        raise TwinParameterError("weather.weather_years must be [first, last]")
    if params.compare.min_poa_w_m2 < 0:
        raise TwinParameterError("compare.min_poa_w_m2 must be >= 0")


def _build(cls: Any, value: Any, where: str) -> Any:
    """Turn parsed YAML into `cls`, checking keys and types on the way."""
    origin = typing.get_origin(cls)
    if dataclasses.is_dataclass(cls):
        if not isinstance(value, dict):
            raise TwinParameterError(f"{where} must be a mapping")
        hints = typing.get_type_hints(cls)
        names = [f.name for f in dataclasses.fields(cls)]
        unknown = sorted(set(value) - set(names))
        missing = [n for n in names if n not in value]
        if unknown:
            raise TwinParameterError(f"{where}: unknown keys {unknown}")
        if missing:
            raise TwinParameterError(f"{where}: missing keys {missing}")
        return cls(**{n: _build(hints[n], value[n], f"{where}.{n}") for n in names})
    if origin is Mapping:
        _, item = typing.get_args(cls)
        if not isinstance(value, dict) or not value:
            raise TwinParameterError(f"{where} must be a non-empty mapping")
        return types.MappingProxyType(
            {str(k): _build(item, v, f"{where}.{k}") for k, v in value.items()}
        )
    if origin is tuple:
        items = typing.get_args(cls)
        if not isinstance(value, list) or len(value) != len(items):
            raise TwinParameterError(f"{where} must be a list of {len(items)}")
        return tuple(
            _build(t, v, f"{where}[{i}]") for i, (t, v) in enumerate(zip(items, value, strict=True))
        )
    if cls is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TwinParameterError(f"{where} must be an integer")
        return value
    if cls is float:
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
        ):
            raise TwinParameterError(f"{where} must be a finite number")
        return float(value)
    if cls is str:
        if not isinstance(value, str):
            raise TwinParameterError(f"{where} must be text")
        return value
    raise TypeError(f"{where}: unsupported type {cls!r}")  # a bug in this module, not in the file
