"""The twin's clean-day check (second half of P1.6's "done when"): residual inside the noise band?

    uv run python experiments/twin_clean_day.py \
        --config experiments/configs/p1.6-twin-clean-day.yaml

Runs the whole P1 chain in one process, the way P4.7's runner will later:

    simulator (P1.3) -> Python devices, signed C1 messages (P1.4) -> Verifier (P1.5) -> a new store
    -> twin (P1.6) -> residuals.csv -> results table

The devices hand each payload straight to `Verifier.handle` instead of a broker: this check is
about the physics, and the broker path is tested by P1.4. Devices and Verifier share one stepped
Clock, so every reading is fresh. Keys come from the six `TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>`
variables (SIM-ONLY placeholders, P1.2), one per device; a missing one stops the run before it
starts.

**Pass** when, at every site, at least 95 % of the checked steps have |residual_norm| <= the
config's `twin.noise_band_isc` (default 0.05), at least one step was checked, and the Verifier
accepted every message (a clean day has no reason to reject one).

Outputs, all from this script (hard rule 5):
- `experiments/runs/<experiment>/store.sqlite` and `residuals.csv` (not committed). Every run makes
  a new store (experiments/README.md); an existing one is replaced only with `--force`.
- `experiments/results/<experiment>.md`, committed: deterministic (no clock time, no boot_id), so
  the same config and weather give the same table.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from trusttwin.common import (
    DEVICE_IDS,
    DeviceIdentity,
    KeyLoadError,
    SimulatedSensor,
    SteppedClock,
    load_key_providers,
)
from trusttwin.devices import build_devices, reading_topic
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.twin import ResidualRecord, Status, Twin
from trusttwin.gateway.twin_params import load_twin_params
from trusttwin.gateway.twin_weather import DEFAULT_WEATHER_DIR
from trusttwin.gateway.verifier import Accepted, Verifier
from trusttwin.simulator.config import experiment_from_mapping
from trusttwin.simulator.params import ParameterError, load_plant
from trusttwin.simulator.plant import simulate
from trusttwin.store import connect, create_schema

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUNS = ROOT / "experiments" / "runs"
DEFAULT_RESULTS = ROOT / "experiments" / "results"
STORE_FILE = "store.sqlite"
DEFAULT_BAND = 0.05
REQUIRED_SHARE = 0.95


def _sibling(name: str) -> Any:
    """Load another script of this folder by its path (experiments/ is not a package)."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up while it runs
    spec.loader.exec_module(module)
    return module


twin_residuals = _sibling("twin_residuals")


class RunError(Exception):
    """The run cannot start as asked; the message says why."""


@dataclass(frozen=True, slots=True)
class SiteResult:
    site: str
    readings: int
    checked: int
    inside: int
    rms_norm: float | None
    max_abs_norm: float | None
    reasons: Mapping[str, int]

    @property
    def share(self) -> float | None:
        return self.inside / self.checked if self.checked else None

    @property
    def passed(self) -> bool:
        return self.share is not None and self.share >= REQUIRED_SHARE


def noise_band(config: Mapping[str, Any]) -> float:
    band = (config.get("twin") or {}).get("noise_band_isc", DEFAULT_BAND)
    if isinstance(band, bool) or not isinstance(band, int | float) or not 0 < band <= 1:
        raise RunError("twin.noise_band_isc must be a number in (0, 1]")
    return float(band)


class _ToVerifier:
    """A device's publisher that hands each payload to the Verifier, as the broker would."""

    def __init__(self, identity: DeviceIdentity, verifier: Verifier, counts: Counter) -> None:
        self._identity = identity
        self._topic = reading_topic(identity)
        self._verifier = verifier
        self._counts = counts

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def publish(self, payload: bytes) -> bool:
        result = self._verifier.handle(self._topic, payload)
        self._counts["accepted" if isinstance(result, Accepted) else result.reason] += 1
        return True


def run_chain(
    config: Mapping[str, Any],
    store: Path,
    weather_dir: Path,
    environ: Mapping[str, str],
) -> tuple[list[ResidualRecord], Counter, int]:
    """Simulate, sign, verify and store the day, then run the twin. Returns records, verifier
    outcome counts and how many messages were expected."""
    try:
        experiment = experiment_from_mapping(dict(config))
        day = simulate(experiment, load_plant(), weather_dir)
    except ParameterError as err:
        raise RunError(f"simulator: {err}") from err
    sites = twin_residuals.config_sites(config)
    identities = [DeviceIdentity(s, d) for s in sites for d in DEVICE_IDS]
    try:
        keys = load_key_providers(identities, environ)
    except KeyLoadError as err:
        raise RunError(f"device keys: {err}") from err

    clock = SteppedClock(day.times_ms)
    conn = connect(store)
    try:
        create_schema(conn)
        verifier = Verifier(conn, VerifierConfig.from_experiment(config), keys.values(), clock)
        counts: Counter = Counter()
        devices = build_devices(
            sites,
            clock,
            provider_for=keys.__getitem__,
            sensor_for=lambda i: SimulatedSensor(day.sample, i, clock, day.times_ms),
            publisher_for=lambda i: _ToVerifier(i, verifier, counts),
        )
        while True:
            for device in devices.values():
                device.step()
            if clock.finished:
                break
            clock.advance()
        params = load_twin_params()
        weather = twin_residuals.load_weather(weather_dir, sites, params, _stderr)
        records = twin_residuals.residuals(conn, sites, Twin(params, weather))
    finally:
        conn.close()
    return records, counts, len(day.times_ms) * len(identities)


def site_results(
    records: Sequence[ResidualRecord], sites: Sequence[str], band: float
) -> list[SiteResult]:
    out = []
    for site in sites:
        mine = [r for r in records if r.site_id == site]
        norms = [
            r.residual_norm
            for r in mine
            if r.status is Status.CHECKED and r.residual_norm is not None
        ]
        reasons = Counter(r.reason.value for r in mine if r.reason is not None)
        out.append(
            SiteResult(
                site=site,
                readings=len(mine),
                checked=len(norms),
                inside=sum(1 for n in norms if abs(n) <= band),
                rms_norm=math.sqrt(sum(n * n for n in norms) / len(norms)) if norms else None,
                max_abs_norm=max(abs(n) for n in norms) if norms else None,
                reasons=dict(sorted(reasons.items())),
            )
        )
    return out


def results_table(
    config_path: str,
    config: Mapping[str, Any],
    band: float,
    results: Sequence[SiteResult],
    counts: Counter,
    expected: int,
) -> str:
    def pct(x: float | None) -> str:
        return "—" if x is None else f"{100 * x:.1f} %"

    def num(x: float | None) -> str:
        return "—" if x is None else f"{x:.4f}"

    accepted = counts.get("accepted", 0)
    rejected = {k: v for k, v in sorted(counts.items()) if k != "accepted"}
    passed = all(r.passed for r in results) and accepted == expected and not rejected
    lines = [
        f"# {config['experiment']}: digital twin on a clean day",
        "",
        f"Produced by `experiments/twin_clean_day.py --config {config_path}` (P1.6).",
        "Do not edit by hand.",
        "",
        f"- Seed {config['seed']}, sites {', '.join(r.site for r in results)}, "
        f"{config['duration_days']} day(s) at {config['timestep_s']} s steps.",
        f"- Noise band: |residual| ≤ {band:g} × Isc on at least {REQUIRED_SHARE:.0%} "
        "of checked steps.",
        f"- Verifier: {accepted} of {expected} messages accepted"
        + (f"; rejected: {rejected}" if rejected else "; none rejected")
        + ".",
        f"- **Result: {'PASS' if passed else 'FAIL'}**",
        "",
        "| Site | Readings | Checked | Inside band | Share | RMS residual / Isc | Max abs / Isc "
        "| Not checked |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        skipped = ", ".join(f"{k} {v}" for k, v in r.reasons.items()) or "none"
        lines.append(
            f"| {r.site} | {r.readings} | {r.checked} | {r.inside} | {pct(r.share)} | "
            f"{num(r.rms_norm)} | {num(r.max_abs_norm)} | {skipped} |"
        )
    return "\n".join(lines) + "\n"


def _stderr(text: str) -> None:
    print(text, file=sys.stderr)


def run(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    out=sys.stdout,
    err=sys.stderr,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--weather-dir", type=Path, default=DEFAULT_WEATHER_DIR)
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--force", action="store_true", help="replace this experiment's old run")
    args = parser.parse_args(argv)
    try:
        config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise RunError(f"{args.config}: not a mapping")
        band = noise_band(config)
        folder = args.runs_dir / str(config.get("experiment"))
        store = folder / STORE_FILE
        residuals_csv = folder / twin_residuals.RESIDUALS_FILE
        if store.exists() or residuals_csv.exists():
            if not args.force:
                raise RunError(f"{folder} holds an earlier run; pass --force to replace it")
            for old in (store, residuals_csv, store.with_name(STORE_FILE + "-journal")):
                old.unlink(missing_ok=True)
        folder.mkdir(parents=True, exist_ok=True)
        records, counts, expected = run_chain(
            config, store, args.weather_dir, os.environ if environ is None else environ
        )
    except (RunError, FileNotFoundError) as error:
        print(f"error: {error}", file=err)
        return 2

    residuals_csv.write_text(twin_residuals.csv_text(records), encoding="utf-8", newline="")
    sites = twin_residuals.config_sites(config)
    results = site_results(records, sites, band)
    config_path = args.config.as_posix()
    if args.config.is_absolute() and args.config.is_relative_to(ROOT):
        config_path = args.config.relative_to(ROOT).as_posix()
    table = results_table(config_path, config, band, results, counts, expected)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    target = args.results_dir / f"{config['experiment']}.md"
    target.write_text(table, encoding="utf-8", newline="\n")
    # The table keeps its symbols; the console gets ASCII, since a Windows console may be cp1252.
    print(table.replace("≤", "<=").replace("×", "x").replace("—", "-"), file=out)
    print(f"wrote {residuals_csv} and {target}", file=out)
    return 0 if "**Result: PASS**" in table else 1


if __name__ == "__main__":
    sys.exit(run())
