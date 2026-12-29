"""Run the digital twin over one run's reading store and write `residuals.csv` (P1.6, contract C6).

    uv run python experiments/twin_residuals.py --config experiments/configs/<run>.yaml \
        --store experiments/runs/<run>/store.sqlite [--weather-dir DIR] [--out PATH] [--force]

This is the runner side of the twin: it opens the files (the store, the PVGIS weather, the CSV) and
calls the gateway's `Twin` library, which itself opens nothing but its own parameter file. That
keeps file access out of the gateway, as its folder rules ask.

- **Sites** come from the experiment config's `sites` (C14), checked as the Verifier checks them.
  A site with main-panel readings in the store but not in the config is left out, with a note.
- **The store is only read.** A missing file is refused (opening it would create an empty store),
  and so is a store from another schema version; nothing is created or migrated.
- **A site without its weather file** is evaluated anyway, every step `no_weather`, with a warning:
  the twin never stops for missing weather, but a run that expected weather should say so loudly.
- **The output** is `residuals.csv` next to the store unless `--out` says otherwise, in the format
  of `docs/design/residual.md`. An existing file is never replaced without `--force`; the output is
  deterministic, so `--force` on the same store rewrites the same bytes.
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import enum
import io
import sqlite3
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from trusttwin.common import DeviceIdentity
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.twin import MAIN, ResidualRecord, Status, Twin
from trusttwin.gateway.twin_params import TwinParams, load_twin_params
from trusttwin.gateway.twin_weather import DEFAULT_WEATHER_DIR, load_hourly, pvgis_file
from trusttwin.store import SCHEMA_VERSION, connect
from trusttwin.store.records import read_readings

RESIDUALS_FILE = "residuals.csv"
COLUMNS = tuple(f.name for f in dataclasses.fields(ResidualRecord))


class RunError(Exception):
    """The command cannot run as asked; the message says why."""


def config_sites(config: Mapping[str, Any]) -> tuple[str, ...]:
    """The experiment's sites, in the config's order, validated as the Verifier validates them."""
    try:
        VerifierConfig.from_experiment(config)
    except ValueError as err:
        raise RunError(f"experiment config: {err}") from err
    return tuple(config["sites"])


def open_store(path: Path) -> sqlite3.Connection:
    """Open an existing store of this code's schema version, for reading."""
    if not path.is_file():
        raise RunError(f"{path}: no such store (a run's script creates it in its run folder)")
    conn = connect(path)
    found = conn.execute("PRAGMA user_version").fetchone()[0]
    if found != SCHEMA_VERSION:
        conn.close()
        raise RunError(f"{path}: store schema version {found}, this code reads {SCHEMA_VERSION}")
    return conn


def stored_main_sites(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT DISTINCT site_id FROM readings WHERE device_id = ?", (MAIN,))
    return {site for (site,) in rows}


def load_weather(
    weather_dir: Path, sites: Sequence[str], params: TwinParams, warn: Any
) -> dict[str, pd.DataFrame]:
    weather = {}
    for site in sites:
        path = pvgis_file(weather_dir, site, params)
        if path.is_file():
            weather[site] = load_hourly(path)
        else:
            warn(f"warning: {path} not found; every {site} step will be no_weather")
    return weather


def residuals(conn: sqlite3.Connection, sites: Sequence[str], twin: Twin) -> list[ResidualRecord]:
    """Every main-panel record, site by site in `sites` order, each in the store's order."""
    readings = [r for site in sites for r in read_readings(conn, DeviceIdentity(site, MAIN))]
    return twin.evaluate(readings)


def cell(value: object) -> str:
    """One CSV cell as docs/design/residual.md defines it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, enum.Enum):
        return str(value.value)
    if isinstance(value, float):
        return repr(value)
    return str(value)


def csv_text(records: Sequence[ResidualRecord]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COLUMNS)
    for r in records:
        writer.writerow(cell(getattr(r, name)) for name in COLUMNS)
    return buffer.getvalue()


def summary(records: Sequence[ResidualRecord]) -> str:
    counts = Counter(
        (r.site_id, r.status.value if r.reason is None else r.reason.value) for r in records
    )
    lines = []
    for site in dict.fromkeys(r.site_id for r in records):
        parts = [f"{what} {n}" for (s, what), n in sorted(counts.items()) if s == site]
        checked = sum(1 for r in records if r.site_id == site and r.status is Status.CHECKED)
        total = sum(1 for r in records if r.site_id == site)
        lines.append(f"{site}: {total} readings, {checked} checked ({', '.join(parts)})")
    return "\n".join(lines) or "no main-panel readings for the config's sites"


def run(argv: Sequence[str] | None = None, *, out=sys.stdout, err=sys.stderr) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True, help="experiment config (C14)")
    parser.add_argument("--store", type=Path, required=True, help="the run's reading store")
    parser.add_argument("--weather-dir", type=Path, default=DEFAULT_WEATHER_DIR)
    parser.add_argument("--out", type=Path, help=f"default: {RESIDUALS_FILE} next to the store")
    parser.add_argument("--force", action="store_true", help="replace an existing output file")
    args = parser.parse_args(argv)

    def warn(text: str) -> None:
        print(text, file=err)

    try:
        target = args.out or args.store.with_name(RESIDUALS_FILE)
        if target.exists() and not args.force:
            raise RunError(f"{target} exists; pass --force to replace it")
        config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise RunError(f"{args.config}: not a mapping")
        sites = config_sites(config)
        params = load_twin_params()
        conn = open_store(args.store)
        try:
            for extra in sorted(stored_main_sites(conn) - set(sites)):
                warn(f"note: the store has {extra} readings, not in the config's sites; left out")
            weather = load_weather(args.weather_dir, sites, params, warn)
            records = residuals(conn, sites, Twin(params, weather))
        finally:
            conn.close()
    except (RunError, FileNotFoundError) as error:
        warn(f"error: {error}")
        return 2

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(csv_text(records), encoding="utf-8", newline="")
    print(summary(records), file=out)
    print(f"wrote {len(records)} records to {target}", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(run())
