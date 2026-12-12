"""Tests for scripts/download_data.py: pinned requests and checksum checks, with HTTP mocked.

No test touches the network (NFR-REP-05): a fake session serves fixed bytes, and the real
downloads are a manual check recorded in docs/handoff/P0/P0.5.md.
"""

from __future__ import annotations

import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "download_data", ROOT / "scripts" / "download_data.py"
)
dd = importlib.util.module_from_spec(_spec)
sys.modules["download_data"] = dd
_spec.loader.exec_module(dd)

BODY = b'{"outputs": {"hourly": []}}\n'
BODY_SHA = hashlib.sha256(BODY).hexdigest()
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class FakeResponse:
    def __init__(self, status: int, body: bytes = b"", fail_after: int | None = None):
        self.status_code = status
        self._body = body
        self._fail_after = fail_after
        self.closed = False

    def iter_content(self, chunk_size: int):
        for i in range(0, len(self._body), 4):
            if self._fail_after is not None and i >= self._fail_after:
                raise ConnectionError("connection dropped")
            yield self._body[i : i + 4]

    def close(self) -> None:
        self.closed = True


class FakeSession:
    """Serves queued responses and records every request it was asked for."""

    def __init__(self, *responses: FakeResponse):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def get(self, url: str, **kwargs):
        self.calls.append({"url": url, **kwargs})
        return self.responses.pop(0)


def item(sha: str = BODY_SHA, rel: str = "pvgis/cairo_2019-2023.json") -> object:
    return dd.Item("https://example.invalid/x", {"lat": 1}, rel, sha)


def quiet(_msg: str) -> None:
    pass


@pytest.fixture
def manifest() -> dict:
    return dd.load_manifest()


# --- the committed manifest -------------------------------------------------------------------


def test_manifest_pins_pvgis_for_the_three_sites(manifest):
    pv = manifest["pvgis"]
    assert pv["url"] == "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
    assert list(pv["sites"]) == ["cairo", "aswan", "alexandria"]
    assert pv["params"]["raddatabase"] == "PVGIS-SARAH3"
    assert (pv["params"]["startyear"], pv["params"]["endyear"]) == (2019, 2023)
    assert pv["params"]["outputformat"] == "json"
    assert pv["params"]["components"] == 1
    assert pv["params"]["pvcalculation"] == 0


def test_manifest_pins_gpvs_faults_version_and_licence(manifest):
    gp = manifest["gpvs_faults"]
    assert gp["doi"] == "10.17632/n76t439f65.1"
    assert gp["version"] == 1
    assert gp["licence"] == "CC BY 4.0"
    assert len(gp["files"]) == 18
    assert sum(n.endswith(".mat") for n in gp["files"]) == 16
    assert set(gp["default_files"]) == {"ReadMe.pdf", "CSV_Files.zip"}


def test_every_pinned_file_has_a_sha256(manifest):
    files = dd.all_files(manifest)
    assert len(files) == 3 + 18
    assert all(HEX64.match(sha) for sha in files.values())


# --- building the requests ---------------------------------------------------------------------


def test_pvgis_items_send_exactly_the_pinned_parameters(manifest):
    items = dd.pvgis_items(manifest)
    assert [i.rel_path for i in items] == [
        "pvgis/cairo_2019-2023.json",
        "pvgis/aswan_2019-2023.json",
        "pvgis/alexandria_2019-2023.json",
    ]
    cairo = items[0]
    assert cairo.params == {
        "lat": 30.0444,
        "lon": 31.2357,
        "raddatabase": "PVGIS-SARAH3",
        "startyear": 2019,
        "endyear": 2023,
        "components": 1,
        "outputformat": "json",
        "usehorizon": 1,
        "angle": 0,
        "aspect": 0,
        "pvcalculation": 0,
    }
    assert cairo.sha256 == manifest["pvgis"]["files"]["pvgis/cairo_2019-2023.json"]


def test_pvgis_items_refuse_a_site_without_a_checksum(manifest):
    manifest["pvgis"]["sites"]["luxor"] = {"lat": 25.7, "lon": 32.6}
    with pytest.raises(dd.DownloadError, match="no checksum"):
        dd.pvgis_items(manifest)


def test_gpvs_default_set_is_readme_and_csv_zip(manifest):
    items = dd.gpvs_items(manifest)
    assert [i.rel_path for i in items] == ["gpvs-faults/ReadMe.pdf", "gpvs-faults/CSV_Files.zip"]
    assert items[1].url == (
        "https://data.mendeley.com/public-files/datasets/n76t439f65/files/"
        "c4525461-eef2-4df4-9209-e4d79e06765d/file_downloaded"
    )
    assert items[1].params is None


def test_gpvs_include_mat_adds_the_sixteen_mat_files(manifest):
    items = dd.gpvs_items(manifest, include_mat=True)
    assert len(items) == 18
    assert items[2].rel_path == "gpvs-faults/F0L.mat"


# --- fetching -------------------------------------------------------------------------------


def test_fetch_keeps_a_file_whose_checksum_matches(tmp_path):
    session = FakeSession(FakeResponse(200, BODY))
    path = dd.fetch(item(), tmp_path, session, log=quiet)
    assert path == tmp_path / "pvgis" / "cairo_2019-2023.json"
    assert path.read_bytes() == BODY
    assert not list(tmp_path.rglob("*.part"))
    call = session.calls[0]
    assert call["params"] == {"lat": 1}
    assert call["stream"] is True
    assert call["timeout"] == dd.TIMEOUT_S
    assert call["headers"]["User-Agent"] == dd.USER_AGENT


def test_fetch_keeps_nothing_when_the_checksum_differs(tmp_path):
    session = FakeSession(FakeResponse(200, BODY + b"x"))
    with pytest.raises(dd.DownloadError, match="does not match"):
        dd.fetch(item(), tmp_path, session, log=quiet)
    assert not list(tmp_path.rglob("*.json"))
    assert not list(tmp_path.rglob("*.part"))


def test_fetch_skips_a_present_file_that_matches(tmp_path):
    target = tmp_path / "pvgis" / "cairo_2019-2023.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(BODY)
    session = FakeSession()
    dd.fetch(item(), tmp_path, session, log=quiet)
    assert session.calls == []


def test_fetch_never_overwrites_a_present_file_that_differs(tmp_path):
    target = tmp_path / "pvgis" / "cairo_2019-2023.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"edited by hand")
    session = FakeSession(FakeResponse(200, BODY))
    with pytest.raises(dd.DownloadError, match="not overwritten"):
        dd.fetch(item(), tmp_path, session, log=quiet)
    assert target.read_bytes() == b"edited by hand"
    assert session.calls == []


def test_fetch_removes_the_partial_file_when_the_connection_drops(tmp_path):
    session = FakeSession(FakeResponse(200, BODY, fail_after=8))
    with pytest.raises(dd.DownloadError, match="connection dropped"):
        dd.fetch(item(), tmp_path, session, log=quiet)
    assert not list(tmp_path.rglob("*.part"))
    assert not list(tmp_path.rglob("*.json"))


class DroppingSession(FakeSession):
    """Closes the connection before answering, the first `drops` times (seen from PVGIS)."""

    def __init__(self, drops: int, *responses: FakeResponse):
        super().__init__(*responses)
        self.drops = drops

    def get(self, url: str, **kwargs):
        if self.drops:
            self.drops -= 1
            self.calls.append({"url": url, **kwargs})
            raise ConnectionError("Remote end closed connection without response")
        return super().get(url, **kwargs)


def test_fetch_retries_a_connection_closed_before_the_answer(tmp_path):
    sleeps: list[float] = []
    session = DroppingSession(1, FakeResponse(200, BODY))
    dd.fetch(item(), tmp_path, session, sleep=sleeps.append, log=quiet)
    assert len(session.calls) == 2
    assert sleeps == [dd.BACKOFF_S]


def test_fetch_reports_a_connection_that_keeps_dropping(tmp_path):
    session = DroppingSession(dd.ATTEMPTS)
    with pytest.raises(dd.DownloadError, match="closed connection"):
        dd.fetch(item(), tmp_path, session, sleep=lambda _s: None, log=quiet)
    assert len(session.calls) == dd.ATTEMPTS


def test_fetch_retries_rate_limits_then_succeeds(tmp_path):
    sleeps: list[float] = []
    session = FakeSession(FakeResponse(429), FakeResponse(529), FakeResponse(200, BODY))
    dd.fetch(item(), tmp_path, session, sleep=sleeps.append, log=quiet)
    assert len(session.calls) == 3
    assert sleeps == [dd.BACKOFF_S, 2 * dd.BACKOFF_S]


def test_fetch_gives_up_on_a_client_error_without_retrying(tmp_path):
    session = FakeSession(FakeResponse(400))
    with pytest.raises(dd.DownloadError, match="HTTP 400"):
        dd.fetch(item(), tmp_path, session, sleep=lambda _s: None, log=quiet)
    assert len(session.calls) == 1


def test_fetch_gives_up_after_the_last_attempt(tmp_path):
    session = FakeSession(*(FakeResponse(503) for _ in range(dd.ATTEMPTS)))
    with pytest.raises(dd.DownloadError, match="HTTP 503"):
        dd.fetch(item(), tmp_path, session, sleep=lambda _s: None, log=quiet)
    assert len(session.calls) == dd.ATTEMPTS


# --- verifying ------------------------------------------------------------------------------


def test_verify_reports_ok_missing_and_one_changed_byte(tmp_path):
    good = tmp_path / "pvgis" / "cairo_2019-2023.json"
    bad = tmp_path / "pvgis" / "aswan_2019-2023.json"
    good.parent.mkdir(parents=True)
    good.write_bytes(BODY)
    bad.write_bytes(BODY[:-1] + b" ")
    files = {
        "pvgis/cairo_2019-2023.json": BODY_SHA,
        "pvgis/aswan_2019-2023.json": BODY_SHA,
        "pvgis/alexandria_2019-2023.json": BODY_SHA,
    }
    assert dd.verify(tmp_path, files, log=quiet) == {
        "pvgis/cairo_2019-2023.json": "ok",
        "pvgis/aswan_2019-2023.json": "mismatch",
        "pvgis/alexandria_2019-2023.json": "missing",
    }


def test_sha256_file_matches_hashlib(tmp_path):
    path = tmp_path / "f.bin"
    path.write_bytes(BODY)
    assert dd.sha256_file(path) == BODY_SHA


def test_verify_command_fails_when_nothing_is_downloaded(tmp_path, capsys):
    assert dd.main(["--data-dir", str(tmp_path), "verify"]) == 1
    assert "no pinned files" in capsys.readouterr().out
