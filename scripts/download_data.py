"""Download the project's datasets into data/ and check them against pinned SHA-256 checksums.

Task P0.5. Every laptop must end up with exactly the same files, so each request is pinned in
scripts/data_checksums.json (the manifest) and each file is checked against the checksum stored
there before it is kept. A file that does not match is never kept and never overwrites anything:
the run stops and says which file differs, because a silent difference here would make every
later result irreproducible (hard rule 5).

    uv run python scripts/download_data.py pvgis              # PVGIS hourly weather, 3 sites
    uv run python scripts/download_data.py gpvs-faults        # ReadMe.pdf + CSV_Files.zip
    uv run python scripts/download_data.py gpvs-faults --include-mat   # also the 16 .mat files
    uv run python scripts/download_data.py verify             # check what is on disk, no network

Downloaded data is never committed (NFR-DAT-03); data/ is gitignored except its README.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = Path(__file__).resolve().parent / "data_checksums.json"
DATA_DIR = ROOT / "data"

# A generic client name: no personal or project details go to outside services.
USER_AGENT = "dataset-downloader/1.0"
TIMEOUT_S = 300
CHUNK = 1 << 20
# PVGIS answers 429 (rate limit) or 529 (overloaded) and asks the caller to retry after a while.
RETRY_STATUS = {429, 500, 502, 503, 504, 529}
ATTEMPTS = 3
BACKOFF_S = 10.0


class DownloadError(RuntimeError):
    """A download failed or produced a file that does not match its pinned checksum."""


class _Response(Protocol):
    status_code: int

    def iter_content(self, chunk_size: int) -> Iterable[bytes]: ...

    def close(self) -> None: ...


class _Session(Protocol):
    def get(self, url: str, **kwargs: Any) -> _Response: ...


@dataclass(frozen=True)
class Item:
    """One file to fetch: where it comes from, where it goes, and the checksum it must have."""

    url: str
    params: dict[str, Any] | None
    rel_path: str
    sha256: str


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def pvgis_items(manifest: dict[str, Any]) -> list[Item]:
    """One pinned seriescalc request per site, in the manifest's site order."""
    pv = manifest["pvgis"]
    years = f"{pv['params']['startyear']}-{pv['params']['endyear']}"
    items = []
    for site, coords in pv["sites"].items():
        rel = f"pvgis/{site}_{years}.json"
        if rel not in pv["files"]:
            raise DownloadError(f"manifest has no checksum for {rel}")
        params = {"lat": coords["lat"], "lon": coords["lon"], **pv["params"]}
        items.append(Item(pv["url"], params, rel, pv["files"][rel]))
    return items


def gpvs_items(manifest: dict[str, Any], include_mat: bool = False) -> list[Item]:
    """The GPVS-Faults files to fetch: the default set, plus the .mat files if asked."""
    gp = manifest["gpvs_faults"]
    names = list(gp["default_files"])
    if include_mat:
        names += sorted(n for n in gp["files"] if n.endswith(".mat"))
    items = []
    for name in names:
        entry = gp["files"][name]
        url = gp["file_url"].format(id=entry["id"])
        items.append(Item(url, None, f"gpvs-faults/{name}", entry["sha256"]))
    return items


def all_files(manifest: dict[str, Any]) -> dict[str, str]:
    """Every pinned file (relative to data/) and its checksum."""
    files = dict(manifest["pvgis"]["files"])
    for name, entry in manifest["gpvs_faults"]["files"].items():
        files[f"gpvs-faults/{name}"] = entry["sha256"]
    return files


def _get(session: _Session, item: Item, sleep: Callable[[float], None]) -> _Response:
    """GET with a few spaced retries on rate limits, overload and dropped connections.

    PVGIS computes the 5-year series on request and has been seen to close the connection
    without an answer; a later identical request succeeds. Network errors from requests
    subclass OSError, so the fake sessions in the tests need no requests import.
    """
    last = ""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            resp = session.get(
                item.url,
                params=item.params,
                stream=True,
                timeout=TIMEOUT_S,
                headers={"User-Agent": USER_AGENT},
            )
        except OSError as exc:
            last = f"{type(exc).__name__}: {exc}"
        else:
            if resp.status_code == 200:
                return resp
            resp.close()
            last = f"HTTP {resp.status_code}"
            if resp.status_code not in RETRY_STATUS:
                break
        if attempt < ATTEMPTS:
            sleep(BACKOFF_S * attempt)
    raise DownloadError(f"{item.rel_path}: {last} from {item.url}")


def fetch(
    item: Item,
    data_dir: Path,
    session: _Session,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> Path:
    """Download one item, keeping it only if its SHA-256 matches the manifest.

    The body goes to a .part file first and is renamed into place only after the checksum
    matches, so an interrupted or wrong download never leaves a file that looks valid.
    """
    target = data_dir / Path(item.rel_path)
    if target.exists():
        actual = sha256_file(target)
        if actual == item.sha256:
            log(f"ok (already present)  {item.rel_path}")
            return target
        raise DownloadError(
            f"{item.rel_path} exists but its SHA-256 is {actual}, expected {item.sha256}. "
            "It was not overwritten: delete it yourself and run again."
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    resp = _get(session, item, sleep)
    try:
        with part.open("wb") as fh:
            for block in resp.iter_content(CHUNK):
                fh.write(block)
                digest.update(block)
    except OSError as exc:
        part.unlink(missing_ok=True)
        raise DownloadError(f"{item.rel_path}: download interrupted ({exc}); run again") from exc
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    finally:
        resp.close()

    actual = digest.hexdigest()
    if actual != item.sha256:
        part.unlink(missing_ok=True)
        raise DownloadError(
            f"{item.rel_path}: downloaded SHA-256 {actual} does not match the pinned "
            f"{item.sha256}. Nothing was kept. The source may have changed; see data/README.md."
        )
    os.replace(part, target)
    log(f"ok (downloaded)       {item.rel_path}")
    return target


def verify(
    data_dir: Path, files: dict[str, str], log: Callable[[str], None] = print
) -> dict[str, str]:
    """Check files on disk against their checksums. Returns {rel_path: ok|missing|mismatch}."""
    result = {}
    for rel, expected in files.items():
        path = data_dir / Path(rel)
        if not path.exists():
            result[rel] = "missing"
        else:
            actual = sha256_file(path)
            result[rel] = "ok" if actual == expected else "mismatch"
            if actual != expected:
                log(f"mismatch  {rel}: SHA-256 {actual}, expected {expected}")
                continue
        log(f"{result[rel]:<8}  {rel}")
    return result


def _session() -> _Session:
    import requests  # imported here so tests and `verify` never need the network stack

    return requests.Session()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="default: data/")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pvgis", help="PVGIS hourly weather for cairo, aswan, alexandria")
    gp = sub.add_parser("gpvs-faults", help="GPVS-Faults dataset (Mendeley Data)")
    gp.add_argument("--include-mat", action="store_true", help="also fetch the 16 .mat files")
    vf = sub.add_parser("verify", help="check files on disk; no network")
    vf.add_argument("--all", action="store_true", help="also report pinned files never downloaded")
    args = parser.parse_args(argv)

    manifest = load_manifest()
    if args.cmd == "verify":
        files = all_files(manifest)
        if not args.all:
            files = {r: h for r, h in files.items() if (args.data_dir / Path(r)).exists()}
            if not files:
                print("no pinned files found under", args.data_dir)
                return 1
        result = verify(args.data_dir, files)
        return 0 if all(v == "ok" for v in result.values()) else 1

    items = (
        pvgis_items(manifest)
        if args.cmd == "pvgis"
        else gpvs_items(manifest, include_mat=args.include_mat)
    )
    session = _session()
    try:
        for item in items:
            fetch(item, args.data_dir, session)
    except DownloadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
