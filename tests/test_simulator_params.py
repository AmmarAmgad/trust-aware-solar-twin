"""Plant file and experiment config for the simulator (P1.3).

The plant file holds the physics spec's placeholders (docs/design/physics.md §4, §10, §11); these
tests pin a few of them to the spec so a silent edit shows up, and check that a typo or a config the
simulator cannot honour is refused instead of falling back to a default.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest
import yaml
from simulator_fixtures import config

from trusttwin.simulator.config import SITE_ORDER, experiment_from_mapping, load_experiment
from trusttwin.simulator.params import DEFAULT_PLANT_FILE, ParameterError, load_plant

ROOT = Path(__file__).resolve().parents[1]


def test_plant_file_matches_the_physics_spec() -> None:
    plant = load_plant()
    assert plant.simulation.start_date == dt.date(2023, 6, 20)
    assert (plant.panels.main.isc_stc_a, plant.panels.reference.isc_stc_a) == (5.90, 0.62)
    assert (plant.panels.main.pmp_stc_w, plant.panels.reference.pmp_stc_w) == (100.0, 10.0)
    assert plant.panels.main.alpha_isc_per_c == 0.0005  # +0.05 %/degC stored as a fraction
    assert plant.battery.capacity_ah == 40.0  # §10.2, chosen over the C14 example's 1200 Wh
    assert (plant.shunt_ohm("main"), plant.shunt_ohm("reference")) == (0.01, 0.1)
    assert plant.controller.type == "pwm"
    assert sorted(plant.sites) == sorted(SITE_ORDER)
    assert {s.tilt_deg for s in plant.sites.values()} == {30.0, 24.0, 31.0}
    assert sum(p.power_w * (p.end_hour - p.start_hour) for p in plant.load.parts) == 316.0  # §10.4


def _write(tmp_path: Path, change) -> Path:
    data = yaml.safe_load(DEFAULT_PLANT_FILE.read_text(encoding="utf-8"))
    change(data)
    path = tmp_path / "plant.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["battery"].update(capcity_ah=40), "unknown keys"),
        (lambda d: d["battery"].pop("r_int_ohm"), "missing keys"),
        (lambda d: d["panels"]["main"].update(isc_stc_a="5.9"), "must be a number"),
        (lambda d: d["panels"]["main"].update(cells_in_series=True), "must be an integer"),
        (lambda d: d["controller"].update(type="mppt"), "only 'pwm'"),
        (lambda d: d["simulation"].update(start_date="20 June"), "must be a date"),
        (lambda d: d["panels"]["main"].update(imp_stc_a=6.0), "Imp < Isc"),
        (lambda d: d["load"].update(disconnect_soc=0.7), "disconnect_soc < reconnect_soc"),
        (lambda d: d["battery"].update(initial_soc=1.5), "initial_soc"),
    ],
)
def test_bad_plant_file_is_refused(tmp_path: Path, change, message: str) -> None:
    with pytest.raises(ParameterError, match=message):
        load_plant(_write(tmp_path, change))


def test_committed_clean_day_config_is_accepted() -> None:
    exp = load_experiment(ROOT / "experiments" / "configs" / "p1.3-clean-day.yaml")
    assert exp.sites == SITE_ORDER
    assert (exp.steps, exp.timestep_ms) == (1440, 60_000)


def test_sites_come_out_in_the_fixed_order() -> None:
    exp = experiment_from_mapping(config(sites=["alexandria", "cairo"]))
    assert exp.sites == ("cairo", "alexandria")


def test_the_c14_example_is_refused_because_it_lists_faults() -> None:
    with pytest.raises(ParameterError, match="faults"):
        load_experiment(ROOT / "experiments" / "configs" / "_example.yaml")


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"faults": [{"type": "dust"}]}, "P2.4"),
        ({"energy": {"load_profile": "office"}}, "load_profile"),
        ({"energy": {"battery_wh": 0}}, "battery_wh"),
        ({"energy": {"battery_wh": True}}, "battery_wh"),
        ({"energy": ["battery_wh"]}, "mapping"),
        ({"sites": ["paris"]}, "unknown sites"),
        ({"sites": ["cairo", "cairo"]}, "without repeats"),
        ({"timestep_s": 0}, "positive"),
        ({"timestep_s": 0.0005}, "milliseconds"),
        ({"timestep_s": 7}, "whole number of timesteps"),
        ({"seed": True}, "seed"),
        ({"experiment": "../escape"}, "plain name"),
    ],
)
def test_config_the_simulator_cannot_honour_is_refused(override: dict, message: str) -> None:
    with pytest.raises(ParameterError, match=message):
        experiment_from_mapping(config(**override))


def test_the_c14_energy_section_is_read() -> None:
    exp = experiment_from_mapping(config(energy={"battery_wh": 480, "load_profile": "small_home"}))
    assert exp.battery_wh == 480.0
    assert experiment_from_mapping(config()).battery_wh is None
    example = yaml.safe_load((ROOT / "experiments/configs/_example.yaml").read_text("utf-8"))
    assert example["energy"]["battery_wh"] == 480  # the settled value (physics §10.2)


def test_missing_required_field_is_refused() -> None:
    cfg = config()
    del cfg["seed"]
    with pytest.raises(ParameterError, match="missing seed"):
        experiment_from_mapping(cfg)
