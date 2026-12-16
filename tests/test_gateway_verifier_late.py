"""Late readings (message spec "Late readings", gate P0 review M2, finding F1, NFR-SEC-08).

A device resends what it buffered during a link loss with the original `ts`. Before this rule the
Verifier rejected all of it as `stale`, so a short network cut lost that data for good. Now a
reading older than the window is stored and marked late when it belongs to the device's current
boot and is at most `late_max_ms` old; otherwise it is still `stale`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from verifier_fixtures import (
    CAIRO_MAIN,
    CAIRO_REFERENCE,
    VECTOR_TS,
    FakeKeyProvider,
    FixedClock,
    signed,
    throwaway_provider,
    topic,
)

from trusttwin.common import SensorSample
from trusttwin.devices.device import VirtualDevice
from trusttwin.gateway.config import DEFAULT_LATE_MAX_MS, VerifierConfig
from trusttwin.gateway.verifier import Accepted, Rejection, Verifier
from trusttwin.store import connect, create_schema
from trusttwin.store.records import read_readings

CONFIG = VerifierConfig(known_devices=frozenset({CAIRO_MAIN, CAIRO_REFERENCE}))
BOOT = "aaaaaaaaaaaaaaaa"
OTHER_BOOT = "bbbbbbbbbbbbbbbb"
MINUTE = 60_000


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    yield conn
    conn.close()


@pytest.fixture
def main() -> FakeKeyProvider:
    return throwaway_provider(CAIRO_MAIN)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(VECTOR_TS)


@pytest.fixture
def verifier(db: sqlite3.Connection, main: FakeKeyProvider, clock: FixedClock) -> Verifier:
    return Verifier(db, CONFIG, [main, throwaway_provider(CAIRO_REFERENCE)], clock)


def send(
    verifier: Verifier, provider: FakeKeyProvider, seq: int, ts: int, boot_id: str = BOOT
) -> Accepted | Rejection:
    return verifier.handle(
        topic(provider.identity), signed(provider, seq=seq, ts=ts, boot_id=boot_id)
    )


def reason(result: Accepted | Rejection) -> str:
    assert isinstance(result, Rejection), result
    return result.reason


def test_the_default_late_limit_is_15_minutes() -> None:
    assert CONFIG.late_max_ms == DEFAULT_LATE_MAX_MS == 15 * MINUTE


def test_a_reading_resent_after_a_link_loss_is_stored_as_late(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock, db: sqlite3.Connection
) -> None:
    assert isinstance(send(verifier, main, 1, VECTOR_TS), Accepted)
    clock.now = VECTOR_TS + 5 * MINUTE  # the link came back; seq 2 was taken a minute in
    result = send(verifier, main, 2, VECTOR_TS + MINUTE)
    assert isinstance(result, Accepted) and result.reading.late and result.missed == 0
    fresh = send(verifier, main, 3, clock.now)
    assert isinstance(fresh, Accepted) and not fresh.reading.late
    assert [(r.seq, r.late) for r in read_readings(db, CAIRO_MAIN)] == [
        (1, False),
        (2, True),
        (3, False),
    ]


def test_late_is_measured_from_the_gateway_clock_at_the_limit(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock
) -> None:
    send(verifier, main, 1, VECTOR_TS)
    clock.now = VECTOR_TS + CONFIG.late_max_ms + 1
    assert isinstance(send(verifier, main, 2, VECTOR_TS + 1), Accepted)  # exactly at the limit
    assert reason(send(verifier, main, 3, VECTOR_TS)) == "stale"  # 1 ms past it


def test_an_old_reading_from_a_new_boot_is_stale(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock
) -> None:
    """A boot must start with a fresh `ts`: a replay cannot open a boot in the past."""
    send(verifier, main, 1, VECTOR_TS)
    clock.now = VECTOR_TS + 5 * MINUTE
    assert reason(send(verifier, main, 1, VECTOR_TS + MINUTE, boot_id=OTHER_BOOT)) == "stale"


def test_with_nothing_stored_no_reading_can_be_late(
    db: sqlite3.Connection, main: FakeKeyProvider, clock: FixedClock
) -> None:
    # No boot of this device was ever accepted, so none is current: an old reading is stale.
    clock.now = VECTOR_TS + 5 * MINUTE
    restarted = Verifier(db, CONFIG, [main, throwaway_provider(CAIRO_REFERENCE)], clock)
    assert reason(send(restarted, main, 7, VECTOR_TS)) == "stale"


def test_after_a_gateway_restart_the_stored_boot_can_still_send_late_readings(
    db: sqlite3.Connection, main: FakeKeyProvider, verifier: Verifier, clock: FixedClock
) -> None:
    # The boot was opened by a fresh reading before the restart and reloaded from the store, so
    # what the device buffered while the gateway was down is late, not lost. Another boot is not.
    send(verifier, main, 1, VECTOR_TS)
    clock.now = VECTOR_TS + 5 * MINUTE
    restarted = Verifier(db, CONFIG, [main, throwaway_provider(CAIRO_REFERENCE)], clock)
    result = send(restarted, main, 2, VECTOR_TS + MINUTE)
    assert isinstance(result, Accepted) and result.reading.late
    assert reason(send(restarted, main, 1, VECTOR_TS + MINUTE, boot_id=OTHER_BOOT)) == "stale"


def test_a_resent_copy_is_still_a_duplicate_or_replay(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock
) -> None:
    send(verifier, main, 1, VECTOR_TS)
    send(verifier, main, 2, VECTOR_TS + 1000)
    clock.now = VECTOR_TS + 5 * MINUTE
    assert reason(send(verifier, main, 2, VECTOR_TS + 1000)) == "duplicate"
    assert reason(send(verifier, main, 1, VECTOR_TS)) == "replay"


def test_a_late_reading_is_checked_only_after_the_signature(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock
) -> None:
    send(verifier, main, 1, VECTOR_TS)
    clock.now = VECTOR_TS + 5 * MINUTE
    forged = signed(throwaway_provider(CAIRO_MAIN), seq=2, ts=VECTOR_TS + MINUTE, boot_id=BOOT)
    assert reason(verifier.handle(topic(CAIRO_MAIN), forged)) == "bad_signature"


def test_future_is_never_late(verifier: Verifier, main: FakeKeyProvider) -> None:
    send(verifier, main, 1, VECTOR_TS)
    assert reason(send(verifier, main, 2, VECTOR_TS + CONFIG.window_ms + 1)) == "future"


def test_the_late_limit_comes_from_config(
    db: sqlite3.Connection, main: FakeKeyProvider, clock: FixedClock
) -> None:
    config = VerifierConfig.from_experiment({"sites": ["cairo"], "late_max_s": 60})
    assert config.late_max_ms == MINUTE
    verifier = Verifier(db, config, [main, throwaway_provider(CAIRO_REFERENCE)], clock)
    send(verifier, main, 1, VECTOR_TS)
    clock.now = VECTOR_TS + 2 * MINUTE
    assert reason(send(verifier, main, 2, VECTOR_TS + 1000)) == "stale"


@pytest.mark.parametrize("late_max_ms", [4_999, 0, -1, 1.5, True])
def test_a_late_limit_below_the_window_or_not_an_int_is_refused(late_max_ms: object) -> None:
    with pytest.raises(ValueError, match="late_max_ms"):
        VerifierConfig(known_devices=CONFIG.known_devices, late_max_ms=late_max_ms)


class _LinkPublisher:
    """A publisher whose link the test cuts; it delivers straight to the Verifier."""

    def __init__(self, verifier: Verifier, provider: FakeKeyProvider) -> None:
        self.identity = provider.identity
        self.up = True
        self.results: list[Accepted | Rejection] = []
        self._verifier = verifier

    def publish(self, payload: bytes) -> bool:
        if not self.up:
            return False
        self.results.append(self._verifier.handle(topic(self.identity), payload))
        return True


class _Sensor:
    def read(self) -> SensorSample:
        return SensorSample(voltage_v=18.0, current_a=5.0, power_w=90.0, temperature_c=40.0)


def test_a_devices_backlog_after_a_link_cut_is_kept_not_lost(
    verifier: Verifier, main: FakeKeyProvider, clock: FixedClock, db: sqlite3.Connection
) -> None:
    """Finding F1 end to end: the P1.4 device's outbox and the P1.5 Verifier agree."""
    link = _LinkPublisher(verifier, main)
    device = VirtualDevice(main, _Sensor(), clock, link)
    device.step()  # seq 1, live
    link.up = False
    for _ in range(5):  # one reading a minute while the link is down
        clock.now += MINUTE
        device.step()
    link.up = True
    clock.now += MINUTE
    device.step()  # the backlog (seq 2-6, 1-5 min old) and then seq 7, live
    assert all(isinstance(r, Accepted) for r in link.results), link.results
    stored = read_readings(db, CAIRO_MAIN)
    assert [r.seq for r in stored] == list(range(1, 8))
    assert [r.late for r in stored] == [False, True, True, True, True, True, False]
