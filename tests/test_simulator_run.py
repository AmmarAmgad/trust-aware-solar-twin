"""A whole clean day: the P1.3 "done when" and the outputs other tasks build on.

Done when (docs/plan-tasks.md, P1.3): "The same seed gives the same day byte for byte, and labels
are in a separate file (tests)." The first two tests are that line; the rest cover the outputs.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from simulator_fixtures import config, write_pvgis

import trusttwin.simulator.__main__ as cli
from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.simulator.config import experiment_from_mapping
from trusttwin.simulator.params import ParameterError, load_plant
from trusttwin.simulator.plant import READINGS_FILE, TRUTH_FILE, simulate, write_run

ROOT = Path(__file__).resolve().parents[1]
PLANT = load_plant()
COMMIT = "0123456789abcdef0123456789abcdef01234567"
LABEL_FIELDS = {"record", "c5", "event_id", "kind", "type", "start", "end", "params", "git_commit"}


@pytest.fixture(scope="module")
def weather_dir(tmp_path_factory) -> Path:
    return write_pvgis(tmp_path_factory.mktemp("pvgis"), PLANT)


def _run(weather_dir: Path, out: Path, **overrides) -> dict[str, Path]:
    exp = experiment_from_mapping(config(**overrides))
    day = simulate(exp, PLANT, weather_dir)
    return write_run(
        day,
        out,
        config="experiments/configs/t.yaml",
        git_commit=COMMIT,
        dirty=False,
        plant_sha256="0" * 64,
    )


def test_same_seed_gives_the_same_day_byte_for_byte(weather_dir: Path, tmp_path: Path) -> None:
    """Done when, part 1: two independent runs of the same inputs write identical bytes."""
    a = _run(weather_dir, tmp_path / "a")
    b = _run(weather_dir, tmp_path / "b")
    for kind in ("readings", "truth", "run", "labels"):
        assert a[kind].read_bytes() == b[kind].read_bytes(), kind
    c = _run(weather_dir, tmp_path / "c", seed=8)
    assert a["readings"].read_bytes() != c["readings"].read_bytes()  # the seed drives the sensors
    assert a["truth"].read_bytes() == c["truth"].read_bytes()  # ... and nothing in the physics


def test_labels_are_in_a_separate_file_and_never_in_readings(
    weather_dir: Path, tmp_path: Path
) -> None:
    """Done when, part 2 (FR-SIM-04): a C5 labels file of its own; readings carry no label field."""
    paths = _run(weather_dir, tmp_path)
    assert paths["labels"].name == "t-clean.labels.jsonl"
    assert len({paths[k] for k in ("readings", "truth", "labels")}) == 3
    lines = paths["labels"].read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1  # clean day: run record only, "no label means clean"
    run = json.loads(lines[0])
    assert list(run) == ["record", "c5", "experiment", "config", "seed", "git_commit"]
    assert lines[0] == json.dumps(run, ensure_ascii=False, separators=(",", ":"))
    assert (run["record"], run["experiment"], run["seed"], run["git_commit"]) == (
        "run",
        "t-clean",
        7,
        COMMIT,
    )
    for kind in ("readings", "truth"):
        header = paths[kind].read_text(encoding="utf-8").splitlines()[0].split(",")
        assert not LABEL_FIELDS & set(header), kind


def test_readings_file_has_every_device_at_every_step(weather_dir: Path, tmp_path: Path) -> None:
    rows = _run(weather_dir, tmp_path)["readings"].read_text(encoding="utf-8").splitlines()
    assert rows[0] == "ts_ms,site_id,device_id,voltage_v,current_a,power_w,temperature_c"
    assert len(rows) == 1 + 144 * 3 * 2
    first = rows[1].split(",")
    assert first[:3] == ["1687219200000", "cairo", "main"]  # 2023-06-20 00:00 UTC, int ms


def test_a_config_battery_must_be_the_plant_battery(weather_dir: Path) -> None:
    """Gate P0 review: physics §10.2 wins (40 Ah x 12 V = 480 Wh); two sizes never compete."""
    assert PLANT.battery.capacity_ah * PLANT.battery.nominal_v == 480
    same = experiment_from_mapping(config(sites=["cairo"], energy={"battery_wh": 480}))
    assert simulate(same, PLANT, weather_dir).sites["cairo"] is not None
    other = experiment_from_mapping(config(sites=["cairo"], energy={"battery_wh": 1200}))
    with pytest.raises(ParameterError, match="480 Wh"):
        simulate(other, PLANT, weather_dir)


def test_a_day_at_each_site_stays_physical(weather_dir: Path) -> None:
    """FR-SIM-01 / -02 checks that hold for any reading of "ratings": no light at night, currents
    below the sizing margin and the sensors' full scale, energy balance closed at every step."""
    day = simulate(experiment_from_mapping(config(timestep_s=300)), PLANT, weather_dir)
    assert list(day.sites) == ["cairo", "aswan", "alexandria"]
    for site in day.sites.values():
        assert max(s.balance_residual for s in site.power) < 1e-9
        assert all(0.0 <= s.soc_after <= 1.0 for s in site.power)
        for dev in ("main", "reference"):
            d = site.devices[dev]
            assert d.current_a.max() > 0.5 * PLANT.panel(dev).isc_stc_a  # a real day's output
            assert d.current_a.max() < 1.25 * PLANT.panel(dev).isc_stc_a
            assert np.all(d.current_a[site.weather.g_eff == 0] == 0)
        assert {s.stage for s in site.power} >= {"bulk"}


def test_sample_and_truth_give_c3_values_at_step_times_only(weather_dir: Path) -> None:
    day = simulate(experiment_from_mapping(config(sites=["aswan"])), PLANT, weather_dir)
    who = DeviceIdentity("aswan", "reference")
    noon = day.times_ms[60]
    sample = day.sample(who, noon)
    assert isinstance(sample, SensorSample) and sample.current_a > 0.3
    assert day.truth(who, noon).voltage_v == pytest.approx(day.truth(who, noon).current_a * 0.1)
    with pytest.raises(KeyError):
        day.sample(who, noon + 1)
    with pytest.raises(KeyError):
        day.sample(DeviceIdentity("cairo", "main"), noon)  # cairo is not in this run


def test_one_sites_readings_do_not_depend_on_which_other_sites_run(weather_dir: Path) -> None:
    one = simulate(experiment_from_mapping(config(sites=["alexandria"])), PLANT, weather_dir)
    three = simulate(experiment_from_mapping(config()), PLANT, weather_dir)
    for dev in ("main", "reference"):
        a = one.sites["alexandria"].devices[dev].readings
        b = three.sites["alexandria"].devices[dev].readings
        assert np.array_equal(a.current_a, b.current_a) and np.array_equal(a.voltage_v, b.voltage_v)


def test_a_two_day_run_is_continuous_and_carries_the_battery_over(weather_dir: Path) -> None:
    day = simulate(
        experiment_from_mapping(config(sites=["cairo"], duration_days=2)), PLANT, weather_dir
    )
    steps = 2 * 144
    assert len(day.times_ms) == steps
    assert set(np.diff(day.times_ms).tolist()) == {600_000}
    power = day.sites["cairo"].power
    assert len(power) == steps
    assert power[0].soc_after != power[143].soc_after != power[-1].soc_after
    again = simulate(
        experiment_from_mapping(config(sites=["cairo"], duration_days=2)), PLANT, weather_dir
    )
    a, b = day.sites["cairo"].devices["main"], again.sites["cairo"].devices["main"]
    assert np.array_equal(a.readings.current_a, b.readings.current_a)


@pytest.mark.parametrize(
    "typed",
    [
        ROOT / "experiments" / "configs" / "p1.3-clean-day.yaml",
        Path("experiments/configs/p1.3-clean-day.yaml"),
        Path("experiments/configs/../configs/p1.3-clean-day.yaml"),
    ],
)
def test_the_config_is_recorded_relative_to_the_repository(typed: Path, monkeypatch) -> None:
    monkeypatch.chdir(ROOT)
    assert cli.config_label(typed, ROOT) == "experiments/configs/p1.3-clean-day.yaml"


def test_cli_refuses_a_config_outside_the_repository(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "git_state", lambda: (COMMIT, False, ROOT))
    outside = tmp_path / "c.yaml"
    outside.write_text(
        (ROOT / "experiments/configs/p1.3-clean-day.yaml").read_text("utf-8"), "utf-8"
    )
    assert cli.main(["--config", str(outside), "--out", str(tmp_path / "out")]) == 2
    assert "outside the repository" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_cli_writes_the_run_and_records_the_commit(weather_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(cli, "git_state", lambda: (COMMIT, False, ROOT))
    cfg = ROOT / "experiments" / "configs" / "p1.3-clean-day.yaml"
    code = cli.main(
        ["--config", str(cfg), "--weather-dir", str(weather_dir), "--out", str(tmp_path)]
    )
    assert code == 0
    out = tmp_path / "p1.3-clean-day"
    assert (out / READINGS_FILE).exists() and (out / TRUTH_FILE).exists()
    meta = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert (meta["git_commit"], meta["dirty_worktree"], meta["steps"]) == (COMMIT, False, 1440)
    assert meta["config"] == "experiments/configs/p1.3-clean-day.yaml"  # typed as an absolute path
    assert meta["pending_assumptions"] == ["G10"]  # G1-G9 accepted into physics (gate P0)
    labels = json.loads((out / "p1.3-clean-day.labels.jsonl").read_text(encoding="utf-8"))
    assert labels["git_commit"] == COMMIT


def test_cli_refuses_uncommitted_code_unless_allowed(weather_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "git_state", lambda: (COMMIT, True, ROOT))
    cfg = ROOT / "experiments" / "configs" / "p1.3-clean-day.yaml"
    args = ["--config", str(cfg), "--weather-dir", str(weather_dir), "--out", str(tmp_path)]
    assert cli.main(args) == 2
    assert "uncommitted" in capsys.readouterr().err
    assert cli.main([*args, "--allow-dirty"]) == 0
    meta = json.loads((tmp_path / "p1.3-clean-day" / "run.json").read_text(encoding="utf-8"))
    assert meta["dirty_worktree"] is True


def test_cli_refuses_a_config_with_faults(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "git_state", lambda: (COMMIT, False, ROOT))
    cfg = ROOT / "experiments" / "configs" / "_example.yaml"
    assert cli.main(["--config", str(cfg), "--out", str(tmp_path)]) == 2
    assert "P2.4" in capsys.readouterr().err
    assert not any(tmp_path.iterdir())
