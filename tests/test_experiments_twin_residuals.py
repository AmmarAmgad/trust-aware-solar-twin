"""Tests for `experiments/twin_residuals.py` (P1.6 step 6): store -> twin -> residuals.csv.

Each test builds a small store in a temporary run folder and made-up PVGIS files
(`simulator_fixtures.write_pvgis`), so nothing depends on the real data or the network.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import math
import sys
from pathlib import Path

import pytest
import yaml
from simulator_fixtures import write_pvgis
from twin_fixtures import DAY, ms

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.gateway.twin import Reason, Status
from trusttwin.simulator.params import load_plant
from trusttwin.store import connect, create_schema
from trusttwin.store.records import StoredReading, register_device, store_reading

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "twin_residuals", ROOT / "experiments" / "twin_residuals.py"
)
assert _spec and _spec.loader
tr = importlib.util.module_from_spec(_spec)
sys.modules["twin_residuals"] = tr
_spec.loader.exec_module(tr)


def _reading(
    site: str, device: str, when: str, seq: int, *, v=13.0, i=4.8, t=45.0
) -> StoredReading:
    ts = ms(when)
    return StoredReading(
        identity=DeviceIdentity(site, device),
        boot_id="0123456789abcdef",
        seq=seq,
        ts_ms=ts,
        received_ms=ts + 50,
        sample=SensorSample(v, i, v * i if not math.isnan(i) else math.nan, t),
    )


@pytest.fixture
def run(tmp_path: Path) -> dict[str, Path]:
    """A run folder with a store, a config for cairo + aswan and made-up weather."""
    folder = tmp_path / "runs" / "t"
    folder.mkdir(parents=True)
    store = folder / "store.sqlite"
    conn = connect(store)
    create_schema(conn)
    for site in ("cairo", "aswan", "alexandria"):
        for device in ("main", "reference"):
            register_device(conn, DeviceIdentity(site, device))
    readings = [
        _reading("cairo", "main", f"{DAY} 10:00", 1),
        _reading("cairo", "reference", f"{DAY} 10:00", 1, v=0.06, i=0.5),
        _reading("cairo", "main", f"{DAY} 10:01", 2, v=14.9, i=1.0),  # battery full
        _reading("cairo", "main", f"{DAY} 10:02", 3, i=math.nan),  # current sent empty
        _reading("cairo", "main", f"{DAY} 22:00", 4, i=0.0),  # night
        _reading("aswan", "main", f"{DAY} 09:00", 1),
        _reading("alexandria", "main", f"{DAY} 09:00", 1),  # not in the config
    ]
    for r in readings:
        store_reading(conn, r)
    conn.close()
    config = tmp_path / "t.yaml"
    config.write_text(yaml.safe_dump({"experiment": "t", "sites": ["cairo", "aswan"]}), "utf-8")
    weather = write_pvgis(tmp_path / "pvgis", load_plant(), sites=("cairo", "aswan"))
    return {"folder": folder, "store": store, "config": config, "weather": weather}


def _args(run: dict[str, Path], *extra: str) -> list[str]:
    return [
        "--config",
        str(run["config"]),
        "--store",
        str(run["store"]),
        "--weather-dir",
        str(run["weather"]),
        *extra,
    ]


def _call(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = tr.run(argv, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_writes_one_row_per_main_reading_next_to_the_store(run: dict[str, Path]) -> None:
    code, out, err = _call(_args(run))
    assert code == 0, err
    rows = _rows(run["folder"] / "residuals.csv")
    assert [(r["site_id"], r["seq"]) for r in rows] == [
        ("cairo", "1"),
        ("cairo", "2"),
        ("cairo", "3"),
        ("cairo", "4"),
        ("aswan", "1"),
    ]
    assert {r["device_id"] for r in rows} == {"main"}
    assert [r["status"] for r in rows] == [
        "checked",
        "not_checked",
        "not_checked",
        "not_checked",
        "checked",
    ]
    assert [r["reason"] for r in rows] == ["", "controller_limited", "missing_value", "low_sun", ""]
    assert "cairo: 4 readings, 1 checked" in out and "wrote 5 records" in out
    assert "alexandria" in err and "left out" in err


def test_the_csv_follows_the_c6_format(run: dict[str, Path]) -> None:
    assert _call(_args(run))[0] == 0
    path = run["folder"] / "residuals.csv"
    raw = path.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    header = raw.decode("utf-8").splitlines()[0].split(",")
    assert tuple(header) == tr.COLUMNS
    first, _, empty_current, *_ = _rows(path)
    assert first["late"] == "false" and first["mode"] == "pwm" and first["compared"] == "current"
    assert float(first["residual"]) == pytest.approx(
        float(first["current_meas_a"]) - float(first["current_twin_a"])
    )
    assert empty_current["current_meas_a"] == "" and empty_current["residual"] == ""


def test_numbers_read_back_exactly(run: dict[str, Path]) -> None:
    assert _call(_args(run))[0] == 0
    conn = connect(run["store"])
    params = tr.load_twin_params()
    weather = tr.load_weather(run["weather"], ("cairo", "aswan"), params, print)
    records = tr.residuals(conn, ("cairo", "aswan"), tr.Twin(params, weather))
    conn.close()
    for record, row in zip(records, _rows(run["folder"] / "residuals.csv"), strict=True):
        for name in ("residual", "current_twin_a", "poa_w_m2"):
            value = getattr(record, name)
            assert (row[name] == "") if value is None else (float(row[name]) == value)


def test_an_existing_file_is_kept_unless_forced(run: dict[str, Path]) -> None:
    assert _call(_args(run))[0] == 0
    path = run["folder"] / "residuals.csv"
    first = path.read_bytes()
    path.write_text("changed", encoding="utf-8")
    code, _, err = _call(_args(run))
    assert code == 2 and "--force" in err
    assert path.read_text(encoding="utf-8") == "changed"
    assert _call(_args(run, "--force"))[0] == 0
    assert path.read_bytes() == first  # deterministic: the same store gives the same bytes


def test_out_writes_where_asked(run: dict[str, Path], tmp_path: Path) -> None:
    target = tmp_path / "elsewhere" / "r.csv"
    assert _call(_args(run, "--out", str(target)))[0] == 0
    assert target.is_file() and not (run["folder"] / "residuals.csv").exists()


def test_a_missing_store_is_refused_and_not_created(run: dict[str, Path]) -> None:
    missing = run["folder"] / "nope.sqlite"
    argv = _args(run)
    argv[argv.index("--store") + 1] = str(missing)
    code, _, err = _call(argv)
    assert code == 2 and "no such store" in err
    assert not missing.exists()


def test_a_store_of_another_schema_version_is_refused(run: dict[str, Path]) -> None:
    conn = connect(run["store"])
    conn.execute("PRAGMA user_version = 3")
    conn.close()
    code, _, err = _call(_args(run))
    assert code == 2 and "schema version 3" in err


def test_bad_config_sites_are_refused(run: dict[str, Path]) -> None:
    run["config"].write_text(yaml.safe_dump({"sites": ["cairo", "cairo"]}), "utf-8")
    code, _, err = _call(_args(run))
    assert code == 2 and "twice" in err


def test_a_missing_weather_file_warns_and_gives_no_weather(run: dict[str, Path]) -> None:
    (run["weather"] / "aswan_2019-2023.json").unlink()
    code, _, err = _call(_args(run))
    assert code == 0
    assert "aswan_2019-2023.json not found" in err
    aswan = [r for r in _rows(run["folder"] / "residuals.csv") if r["site_id"] == "aswan"]
    assert [r["reason"] for r in aswan] == [Reason.NO_WEATHER.value]
    assert aswan[0]["status"] == Status.NOT_CHECKED.value
