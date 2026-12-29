"""Tests for `experiments/twin_clean_day.py` (P1.6 step 7): the whole P1 chain on a clean day.

The made-up-weather tests run one site to stay quick. The last test runs the real clean day on the
P0.5 PVGIS files: it is the second half of P1.6's "done when" and skips when the files are not
downloaded (CI has them). Keys are the public SIM-ONLY placeholders of
`hardware/firmware/node/src/config/sim_keys.h`, passed in as a mapping, never set in the
environment.
"""

from __future__ import annotations

import importlib.util
import io
import sys
from pathlib import Path

import pytest
import yaml
from simulator_fixtures import write_pvgis

from trusttwin.simulator.params import load_plant

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "data" / "pvgis"
CONFIG = ROOT / "experiments" / "configs" / "p1.6-twin-clean-day.yaml"
COMMITTED = ROOT / "experiments" / "results" / "p1.6-twin-clean-day.md"

_spec = importlib.util.spec_from_file_location(
    "twin_clean_day", ROOT / "experiments" / "twin_clean_day.py"
)
assert _spec and _spec.loader
tcd = importlib.util.module_from_spec(_spec)
sys.modules["twin_clean_day"] = tcd
_spec.loader.exec_module(tcd)

_SUFFIX = {
    "cairo": ("3f9c27d1e48b", "a71e05c9b263"),
    "aswan": ("5d82be194f07", "c4096f7a1e38"),
    "alexandria": ("8be2d3507c91", "16f4a9ce28d5"),
}
KEYS = {
    f"TRUSTTWIN_DEV_KEY_{site.upper()}_{device.upper()}": (
        f"SIM-ONLY-NOT-A-REAL-KEY-{site}-{device}-{suffix}"
    )
    for site, pair in _SUFFIX.items()
    for device, suffix in zip(("main", "reference"), pair, strict=True)
}


@pytest.fixture(scope="module")
def weather(tmp_path_factory) -> Path:
    return write_pvgis(tmp_path_factory.mktemp("pvgis"), load_plant(), sites=("cairo",))


def _config(tmp_path: Path, **changes) -> Path:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) | {"sites": ["cairo"]} | changes
    path = tmp_path / "cfg.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return path


def _run(config: Path, tmp_path: Path, weather: Path, *extra: str, keys=KEYS):
    out, err = io.StringIO(), io.StringIO()
    argv = [
        "--config",
        str(config),
        "--weather-dir",
        str(weather),
        "--runs-dir",
        str(tmp_path / "runs"),
        "--results-dir",
        str(tmp_path / "results"),
        *extra,
    ]
    code = tcd.run(argv, environ=keys, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_the_chain_stores_every_message_and_the_twin_passes(tmp_path: Path, weather: Path) -> None:
    code, out, err = _run(_config(tmp_path), tmp_path, weather)
    assert code == 0, err
    table = (tmp_path / "results" / "p1.6-twin-clean-day.md").read_text(encoding="utf-8")
    assert "Verifier: 2880 of 2880 messages accepted; none rejected." in table
    assert "**Result: PASS**" in table
    assert "| cairo | 1440 |" in table
    run = tmp_path / "runs" / "p1.6-twin-clean-day"
    rows = (run / "residuals.csv").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 1 + 1440  # header + one per main-panel minute
    assert (run / "store.sqlite").is_file()
    assert "PASS" in out and "≤" not in out  # the console copy is plain ASCII


def test_a_second_run_needs_force_and_gives_the_same_table(tmp_path: Path, weather: Path) -> None:
    config = _config(tmp_path)
    assert _run(config, tmp_path, weather)[0] == 0
    table = tmp_path / "results" / "p1.6-twin-clean-day.md"
    first = table.read_bytes()
    code, _, err = _run(config, tmp_path, weather)
    assert code == 2 and "--force" in err
    assert _run(config, tmp_path, weather, "--force")[0] == 0
    assert table.read_bytes() == first  # new boot_ids, same table: no clock time, no boot_id


def test_a_missing_key_stops_before_anything_is_stored(tmp_path: Path, weather: Path) -> None:
    keys = {k: v for k, v in KEYS.items() if k != "TRUSTTWIN_DEV_KEY_CAIRO_REFERENCE"}
    code, _, err = _run(_config(tmp_path), tmp_path, weather, keys=keys)
    assert code == 2 and "TRUSTTWIN_DEV_KEY_CAIRO_REFERENCE" in err
    assert "SIM-ONLY" not in err  # never print key material
    assert not (tmp_path / "runs" / "p1.6-twin-clean-day" / "store.sqlite").exists()


def test_a_band_too_tight_fails_the_check(tmp_path: Path, weather: Path) -> None:
    code, out, _ = _run(_config(tmp_path, twin={"noise_band_isc": 0.001}), tmp_path, weather)
    assert code == 1 and "**Result: FAIL**" in out


@pytest.mark.parametrize("band", [0, 2, "0.05", True])
def test_a_bad_band_is_refused(tmp_path: Path, weather: Path, band: object) -> None:
    code, _, err = _run(_config(tmp_path, twin={"noise_band_isc": band}), tmp_path, weather)
    assert code == 2 and "noise_band_isc" in err


def test_site_results_count_only_checked_steps() -> None:
    from trusttwin.gateway.twin import Reason, Status

    def rec(status, reason, norm):
        return type(
            "R", (), {"site_id": "cairo", "status": status, "reason": reason, "residual_norm": norm}
        )

    records = [
        rec(Status.CHECKED, None, 0.01),
        rec(Status.CHECKED, None, -0.06),
        rec(Status.NOT_CHECKED, Reason.CONTROLLER_LIMITED, -0.5),  # never counted
        rec(Status.NOT_CHECKED, Reason.LOW_SUN, 0.0),
    ]
    (r,) = tcd.site_results(records, ["cairo"], 0.05)
    assert (r.readings, r.checked, r.inside) == (4, 2, 1)
    assert r.share == 0.5 and not r.passed
    assert r.reasons == {"controller_limited": 1, "low_sun": 1}


# -- the real clean day (skipped when the PVGIS files are not downloaded) ------------------------

needs_data = pytest.mark.skipif(
    not all((REAL / f"{s}_2019-2023.json").exists() for s in _SUFFIX),
    reason="PVGIS files not downloaded (uv run python scripts/download_data.py pvgis)",
)


@needs_data
def test_the_real_clean_day_is_inside_the_noise_band(tmp_path: Path) -> None:
    """P1.6 "done when": on the clean day the twin's residual is within the noise band."""
    code, out, err = _run(CONFIG, tmp_path, REAL)
    assert code == 0, out + err
    table = (tmp_path / "results" / "p1.6-twin-clean-day.md").read_text(encoding="utf-8")
    assert "**Result: PASS**" in table
    if COMMITTED.exists():  # the committed table must be what the script gives (hard rule 5)
        assert table == COMMITTED.read_text(encoding="utf-8")
