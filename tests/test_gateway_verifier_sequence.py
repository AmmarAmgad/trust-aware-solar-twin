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
- the first message from a device the store holds no reading of: accepted, nothing reported, since
  its history is unknown.

State is kept per device, so main and reference never affect each other, and is reloaded from the
store when the Verifier starts, so a gateway restart forgets nothing (SR-04, inbox m-1).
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


def restart(db: sqlite3.Connection, *providers: FakeKeyProvider) -> Verifier:
    """A new Verifier on the same store: what the gateway builds when it starts again."""
    return Verifier(db, CONFIG, providers, FixedClock(VECTOR_TS))


def test_after_a_gateway_restart_a_stored_reading_is_a_duplicate(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    first = restart(db, main, reference)
    send(first, main, 3)
    restarted = restart(db, main, reference)
    assert rejected(send(restarted, main, 3)) == "duplicate"
    assert len(read_readings(db, CAIRO_MAIN)) == 1
    assert [e.cause for e in read_quarantine(db)] == ["duplicate"]


def test_a_held_back_message_released_after_a_gateway_restart_is_a_replay(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    """SR-04 (gate P0 review): the attacker holds seq 2 back, lets seq 3 through, waits for a
    gateway restart and releases seq 2 inside the time window. Before the Verifier reloaded its
    state from the store, seq 2 was taken as the first message since the start and stored."""
    held_back = signed(main, seq=2, boot_id=BOOT_A, ts=VECTOR_TS + 2)
    first = restart(db, main, reference)
    send(first, main, 1)
    send(first, main, 3)
    restarted = restart(db, main, reference)
    assert rejected(restarted.handle(topic(CAIRO_MAIN), held_back)) == "replay"
    assert [r.seq for r in read_readings(db, CAIRO_MAIN)] == [1, 3]
    assert [e.cause for e in read_quarantine(db)] == ["replay"]


def test_an_old_boot_after_a_gateway_restart_is_a_replay(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    # Boot A ended before the restart; a message of it that was never stored is still a replay.
    first = restart(db, main, reference)
    send(first, main, 10)
    send(first, main, 1, boot_id=BOOT_B)
    restarted = restart(db, main, reference)
    assert rejected(send(restarted, main, 11)) == "replay"
    assert missed(send(restarted, main, 2, boot_id=BOOT_B)) == 0  # the current boot goes on


def test_after_a_gateway_restart_the_sequence_goes_on_where_it_stopped(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    first = restart(db, main, reference)
    send(first, main, 3)
    restarted = restart(db, main, reference)
    assert missed(send(restarted, main, 6)) == 2  # 4 and 5 were lost around the restart
    assert missed(send(restarted, reference, 9)) == 0  # nothing stored for it: history unknown


def test_the_reloaded_state_is_the_last_stored_reading_not_the_highest_ts(
    db: sqlite3.Connection, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    # A reboot's first readings have a lower seq (and here a lower ts) than the old boot's last:
    # the current boot is the one accepted last, whatever its numbers.
    first = restart(db, main, reference)
    send(first, main, 41)
    send(first, main, 2, boot_id=BOOT_B)
    restarted = restart(db, main, reference)
    assert rejected(send(restarted, main, 2, boot_id=BOOT_B)) == "duplicate"
    assert rejected(send(restarted, main, 42)) == "replay"
    assert missed(send(restarted, main, 3, boot_id=BOOT_B)) == 0


def test_a_restart_on_a_store_file_reloads_the_state(
    tmp_path, main: FakeKeyProvider, reference: FakeKeyProvider
) -> None:
    # The real restart: a new process opens the same file with a new connection.
    path = tmp_path / "store.sqlite"
    conn = connect(path)
    create_schema(conn)
    send(restart(conn, main, reference), main, 5)
    conn.close()
    conn = connect(path)
    try:
        assert rejected(send(restart(conn, main, reference), main, 4)) == "replay"
    finally:
        conn.close()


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
