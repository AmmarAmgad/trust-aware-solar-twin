"""P1.5: the restart-safe sequence rule (message spec C1, FR-VER-02, FR-VER-04).

Per device, the Verifier remembers the `boot_id` and `seq` it last accepted. Decided with the
task owner (15 Dec 2026), where the spec leaves it open:

- same boot, `seq` higher: accepted; any skipped numbers are reported as `missed` (a gap is
  detected, not rejected: the spec lets `seq` rise "by at least 1", and a lost packet must not
  make the next good reading be thrown away);
- same boot, `seq` equal to the last: `duplicate` (for example a broker redelivery);
- same boot, `seq` lower: `replay`;
- a `boot_id` seen before that is not the current one: `replay`;
- a new `boot_id`: accepted as a reboot (its `ts` already passed the window); if it does not
  start at 1, the missing readings are reported;
- the first message from a device since the gateway started: accepted, nothing reported, since its
  history is unknown.

State is kept per device, so main and reference never affect each other.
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

from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Accepted, Rejection, Verifier
from trusttwin.store import connect, create_schema
from trusttwin.store.records import read_quarantine, read_readings

CONFIG = VerifierConfig(known_devices=frozenset({CAIRO_MAIN, CAIRO_REFERENCE}))
BOOT_A = "aaaaaaaaaaaaaaaa"
BOOT_B = "bbbbbbbbbbbbbbbb"
BOOT_C = "cccccccccccccccc"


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
def reference() -> FakeKeyProvider:
    return throwaway_provider(CAIRO_REFERENCE)


@pytest.fixture
def verifier(db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider) -> Verifier:
    return Verifier(db, CONFIG, [main, reference], FixedClock(VECTOR_TS))


def send(
    verifier: Verifier, provider: FakeKeyProvider, seq: int, boot_id: str = BOOT_A
) -> Accepted | Rejection:
    payload = signed(provider, seq=seq, boot_id=boot_id, ts=VECTOR_TS + seq)
    return verifier.handle(topic(provider.identity), payload)


def missed(result: Accepted | Rejection) -> int:
    assert isinstance(result, Accepted), result
    return result.missed


def rejected(result: Accepted | Rejection) -> str:
    assert isinstance(result, Rejection), result
    return result.reason


# Within one boot


def test_increasing_seq_is_accepted_with_nothing_missed(
    verifier: Verifier, main: FakeKeyProvider, db: sqlite3.Connection
) -> None:
    assert [missed(send(verifier, main, seq)) for seq in (1, 2, 3)] == [0, 0, 0]
    assert [r.seq for r in read_readings(db, CAIRO_MAIN)] == [1, 2, 3]


def test_a_gap_is_accepted_and_reported(
    verifier: Verifier, main: FakeKeyProvider, db: sqlite3.Connection
) -> None:
    send(verifier, main, 5)
    assert missed(send(verifier, main, 9)) == 3  # 6, 7 and 8 never arrived
    assert [r.seq for r in read_readings(db, CAIRO_MAIN)] == [5, 9]
    assert read_quarantine(db) == []


def test_the_same_seq_again_is_a_duplicate(
    verifier: Verifier, main: FakeKeyProvider, db: sqlite3.Connection
) -> None:
    send(verifier, main, 4)
    assert rejected(send(verifier, main, 4)) == "duplicate"
    assert [e.cause for e in read_quarantine(db)] == ["duplicate"]
    assert len(read_readings(db, CAIRO_MAIN)) == 1


def test_a_lower_seq_is_a_replay(
    verifier: Verifier, main: FakeKeyProvider, db: sqlite3.Connection
) -> None:
    send(verifier, main, 4)
    send(verifier, main, 5)
    assert rejected(send(verifier, main, 4)) == "replay"
    assert rejected(send(verifier, main, 1)) == "replay"
    assert [r.seq for r in read_readings(db, CAIRO_MAIN)] == [4, 5]


def test_a_rejected_message_does_not_move_the_sequence(
    verifier: Verifier, main: FakeKeyProvider
) -> None:
    send(verifier, main, 4)
    forged = signed(throwaway_provider(CAIRO_MAIN), seq=100, boot_id=BOOT_A)
    assert rejected(verifier.handle(topic(CAIRO_MAIN), forged)) == "bad_signature"
    assert missed(send(verifier, main, 5)) == 0  # seq 100 was never accepted


# Reboots


def test_a_new_boot_starting_at_1_is_accepted(
    verifier: Verifier, main: FakeKeyProvider, db: sqlite3.Connection
) -> None:
    send(verifier, main, 41)
    assert missed(send(verifier, main, 1, boot_id=BOOT_B)) == 0
    assert missed(send(verifier, main, 2, boot_id=BOOT_B)) == 0
    assert [(r.boot_id, r.seq) for r in read_readings(db, CAIRO_MAIN)] == [
        (BOOT_B, 1),
        (BOOT_B, 2),
        (BOOT_A, 41),
    ]  # ordered by ts: the test's ts is VECTOR_TS + seq


def test_a_new_boot_not_starting_at_1_reports_the_missing_readings(
    verifier: Verifier, main: FakeKeyProvider
) -> None:
    send(verifier, main, 10)
    assert missed(send(verifier, main, 4, boot_id=BOOT_B)) == 3


def test_an_old_boot_is_a_replay(verifier: Verifier, main: FakeKeyProvider) -> None:
    send(verifier, main, 10)
    send(verifier, main, 1, boot_id=BOOT_B)
    assert rejected(send(verifier, main, 11)) == "replay"  # boot A is over, even with a higher seq
    send(verifier, main, 1, boot_id=BOOT_C)
    assert rejected(send(verifier, main, 2, boot_id=BOOT_B)) == "replay"


# Per device, and across a gateway restart


def test_main_and_reference_keep_their_own_sequence(
    verifier: Verifier, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    send(verifier, main, 7)
    assert missed(send(verifier, reference, 7)) == 0  # same numbers, other device
    assert rejected(send(verifier, reference, 7)) == "duplicate"
    assert missed(send(verifier, main, 8)) == 0


def test_the_first_message_from_a_device_reports_nothing_missed(
    verifier: Verifier, main: FakeKeyProvider
) -> None:
    # The gateway does not know what the device sent before it started.
    assert missed(send(verifier, main, 500)) == 0


def test_after_a_gateway_restart_a_stored_reading_is_a_duplicate(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    # Sequence state is in memory; the store's unique key still refuses the same reading.
    first = Verifier(db, CONFIG, [main, reference], FixedClock(VECTOR_TS))
    send(first, main, 3)
    restarted = Verifier(db, CONFIG, [main, reference], FixedClock(VECTOR_TS))
    assert rejected(send(restarted, main, 3)) == "duplicate"
    assert len(read_readings(db, CAIRO_MAIN)) == 1
    assert [e.cause for e in read_quarantine(db)] == ["duplicate"]


def test_sequence_is_checked_after_the_timestamp(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    clock = FixedClock(VECTOR_TS)
    verifier = Verifier(db, CONFIG, [main, reference], clock)
    send(verifier, main, 4)
    clock.now = VECTOR_TS + 60_000  # a resent copy within the late limit: the sequence rule decides
    assert rejected(send(verifier, main, 4)) == "duplicate"
    clock.now = VECTOR_TS + CONFIG.late_max_ms + 60_000  # past the late limit: stale comes first
    assert rejected(send(verifier, main, 4)) == "stale"
