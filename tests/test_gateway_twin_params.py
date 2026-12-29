"""Tests for the twin's parameter file (P1.6).

The twin keeps its own copy of the panel and site values because the gateway may not import the
simulator. The match test is what keeps that copy honest: if a placeholder is replaced in
`plant.yaml` (P4.8 / P5.8) and not here, the twin would quietly model a different panel.
"""

import copy
from pathlib import Path

import pytest
import yaml

from trusttwin.gateway.twin_params import (
    DEFAULT_TWIN_FILE,
    TwinParameterError,
    TwinParams,
    load_twin_params,
)
from trusttwin.simulator.params import load_plant


def _raw() -> dict:
    return yaml.safe_load(DEFAULT_TWIN_FILE.read_text(encoding="utf-8"))


def test_default_file_loads() -> None:
    params = load_twin_params()
    assert set(params.sites) == {"cairo", "aswan", "alexandria"}
    assert params.panel.isc_stc_a == 5.90
    assert params.controller.type == "pwm"
    assert params.controller.kappa == 0.985


def test_values_match_the_simulator_plant_file() -> None:
    twin = load_twin_params()
    plant = load_plant()
    assert set(twin.sites) == set(plant.sites)
    for name, site in twin.sites.items():
        sim = plant.sites[name]
        for field in ("latitude", "longitude", "altitude_m", "tilt_deg", "azimuth_deg", "albedo"):
            assert getattr(site, field) == getattr(sim, field), f"sites.{name}.{field}"
    for field in (
        "pmp_stc_w",
        "voc_stc_v",
        "isc_stc_a",
        "alpha_isc_per_c",
        "gamma_pmp_per_c",
        "noct_c",
    ):
        assert getattr(twin.panel, field) == getattr(plant.panels.main, field), f"panel.{field}"
    assert twin.controller.type == plant.controller.type
    assert twin.controller.v_abs_25c_v == plant.battery.v_abs_25c_v
    assert twin.controller.temp_comp_v_per_c == plant.battery.temp_comp_v_per_c
    assert twin.weather.weather_years == plant.simulation.weather_years
    assert twin.weather.gap_min_elevation_deg == plant.simulation.gap_min_elevation_deg
    assert twin.weather.index_min_elevation_deg == plant.simulation.index_min_elevation_deg


def test_limited_threshold_follows_the_spec() -> None:
    # Physics §7.3: 14.2 V at 25 degC, 13.72 V at 45 degC (V_abs falls 0.024 V per degC).
    c = load_twin_params().controller
    assert c.limited_threshold_v(25.0) == pytest.approx(14.2)
    assert c.limited_threshold_v(45.0) == pytest.approx(13.72)


def test_unknown_key_is_refused() -> None:
    data = _raw()
    data["panel"]["isc_stc"] = 5.9
    with pytest.raises(TwinParameterError, match=r"panel: unknown keys \['isc_stc'\]"):
        TwinParams.from_mapping(data)


def test_missing_key_is_refused() -> None:
    data = _raw()
    del data["controller"]["kappa"]
    with pytest.raises(TwinParameterError, match=r"controller: missing keys \['kappa'\]"):
        TwinParams.from_mapping(data)


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("controller", "type"), "mppt-ish", "controller.type"),
        (("controller", "kappa"), 1.2, "kappa"),
        (("controller", "limited_margin_v"), -0.1, "limited_margin_v"),
        (("panel", "isc_stc_a"), 0.0, "panel"),
        (("panel", "noct_c"), 20.0, "panel"),
        (("panel", "isc_stc_a"), "5.9", "must be a finite number"),
        (("panel", "isc_stc_a"), True, "must be a finite number"),
        (("panel", "isc_stc_a"), float("nan"), "must be a finite number"),
        (("sites", "cairo", "latitude"), 95.0, "sites.cairo"),
        (("sites", "cairo", "albedo"), 1.5, "sites.cairo"),
        (("weather", "weather_years"), [2023, 2019], "weather_years"),
        (("weather", "weather_years"), [2019], "list of 2"),
        (("compare", "min_poa_w_m2"), -1.0, "min_poa_w_m2"),
    ],
)
def test_bad_values_are_refused(path: tuple[str, ...], value: object, message: str) -> None:
    data = copy.deepcopy(_raw())
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(TwinParameterError, match=message):
        TwinParams.from_mapping(data)


def test_mppt_is_accepted() -> None:
    data = _raw()
    data["controller"]["type"] = "mppt"
    assert TwinParams.from_mapping(data).controller.type == "mppt"


def test_unknown_site_is_named() -> None:
    with pytest.raises(TwinParameterError, match="'luxor'"):
        load_twin_params().site("luxor")


def test_parameters_are_frozen(tmp_path: Path) -> None:
    path = tmp_path / "twin.yaml"
    path.write_text(DEFAULT_TWIN_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    params = load_twin_params(path)
    with pytest.raises(AttributeError):
        params.panel.isc_stc_a = 6.0  # type: ignore[misc]
    with pytest.raises(TypeError):
        params.sites["luxor"] = params.sites["cairo"]  # type: ignore[index]
