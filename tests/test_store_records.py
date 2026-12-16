"""P1.5: writing and reading the store (`trusttwin.store.records`, contract C4).

The Verifier stores accepted readings and quarantines rejected messages through these functions;
the API, the twin and the experiments read them back. What they must guarantee:

- an accepted reading comes back exactly as stored, per device, in time order;
- the same (device, boot, seq) is never stored twice, and an unregistered device is refused;
- a rejected message keeps only its cause, SHA-256 and size: the raw payload is stored nowhere,
  and nothing rejected reaches `readings` (FR-VER-05, hard rule 9, C12);
- every write is committed, so a second connection (the API process) sees it.

Fresh in-memory databases, except the commit test, which needs two connections to one file.
"""

import hashlib
import math
import sqlite3
from collections.abc import Iterator

import pytest

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.store import QUARANTINE_CAUSES, connect, create_schema
from trusttwin.store.records import (
    QuarantineEntry,
    SequenceHistory,
    StoredReading,
    quarantine,
    read_quarantine,
    read_readings,
    read_sequence_history,
    register_device,
    store_reading,
)

T0 = 1_765_500_000_000
BOOT = "0123456789abcdef"
MAIN = DeviceIdentity("cairo", "main")
REFERENCE = DeviceIdentity("cairo", "reference")
SAMPLE = SensorSample(voltage_v=13.5, current_a=4.21, power_w=56.835, temperature_c=31.2)
PAYLOAD = b"v=1\nsite_id=cairo\ndevice_id=main\nboot_id=0123456789abcdef\nseq=42\nsig=" + b"0" * 64


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    register_device(conn, MAIN)
    register_device(conn, REFERENCE)
    yield conn
    conn.close()


def reading(
    seq: int,
    identity: DeviceIdentity = MAIN,
    boot_id: str = BOOT,
    sample: SensorSample = SAMPLE,
) -> StoredReading:
    ts = T0 + seq * 1_000
    return StoredReading(identity, boot_id, seq, ts_ms=ts, received_ms=ts + 20, sample=sample)


COUNT_SQL = {
    "devices": "SELECT COUNT(*) FROM devices",
    "readings": "SELECT COUNT(*) FROM readings",
    "quarantine": "SELECT COUNT(*) FROM quarantine",
}


def count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(COUNT_SQL[table]).fetchone()[0]


# Devices


def test_registering_a_device_twice_is_harmless(db: sqlite3.Connection) -> None:
    register_device(db, MAIN)
    assert count(db, "devices") == 2


# Accepted readings


def test_a_stored_reading_comes_back_unchanged(db: sqlite3.Connection) -> None:
    stored = reading(42)
    row_id = store_reading(db, stored)
    assert isinstance(row_id, int)
    assert read_readings(db, MAIN) == [stored]


def test_readings_are_kept_per_device_in_time_order(db: sqlite3.Connection) -> None:
    for seq in (3, 1, 2):
        store_reading(db, reading(seq))
    store_reading(db, reading(1, identity=REFERENCE))
    assert [r.seq for r in read_readings(db, MAIN)] == [1, 2, 3]
    assert [r.identity for r in read_readings(db, REFERENCE)] == [REFERENCE]


def test_readings_can_be_read_for_a_time_range(db: sqlite3.Connection) -> None:
    for seq in range(1, 6):
        store_reading(db, reading(seq))
    window = read_readings(db, MAIN, since_ms=T0 + 2_000, until_ms=T0 + 4_000)
    assert [r.seq for r in window] == [2, 3, 4]  # both ends included


def test_a_reboot_may_reuse_a_sequence_number(db: sqlite3.Connection) -> None:
    store_reading(db, reading(1))
    store_reading(db, reading(1, boot_id="fedcba9876543210"))
    assert len(read_readings(db, MAIN)) == 2


def test_the_same_reading_is_never_stored_twice(db: sqlite3.Connection) -> None:
    store_reading(db, reading(7))
    with pytest.raises(sqlite3.IntegrityError):
        store_reading(db, reading(7))
    assert count(db, "readings") == 1


def test_a_reading_from_an_unregistered_device_is_refused(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        store_reading(db, reading(1, identity=DeviceIdentity("aswan", "main")))
    assert count(db, "readings") == 0


def test_odd_measurements_are_stored_as_they_came(db: sqlite3.Connection) -> None:
    # The store does not judge values: a faulty or attacked sensor must reach the detectors.
    odd = SensorSample(voltage_v=-0.25, current_a=0.0, power_w=999.999, temperature_c=-40.5)
    store_reading(db, reading(1, sample=odd))
    assert read_readings(db, MAIN)[0].sample == odd


def test_a_missing_measurement_is_stored_as_null_and_read_back_as_nan(
    db: sqlite3.Connection,
) -> None:
    # C3: NaN means missing; C4 keeps it as NULL, never as a number.
    gone = SensorSample(
        voltage_v=math.nan, current_a=math.inf, power_w=-math.inf, temperature_c=31.2
    )
    store_reading(db, reading(1, sample=gone))
    row = db.execute("SELECT voltage_v, current_a, power_w, temperature_c FROM readings").fetchone()
    assert row == (None, None, None, 31.2)
    back = read_readings(db, MAIN)[0].sample
    assert math.isnan(back.voltage_v) and math.isnan(back.current_a) and math.isnan(back.power_w)
    assert back.temperature_c == 31.2


# Quarantine


def test_quarantine_keeps_the_cause_hash_and_size(db: sqlite3.Connection) -> None:
    row_id = quarantine(db, PAYLOAD, "bad_signature", received_ms=T0, identity=MAIN, detail="mac")
    assert isinstance(row_id, int)
    assert read_quarantine(db) == [
        QuarantineEntry(
            received_ms=T0,
            cause="bad_signature",
            payload_sha256=hashlib.sha256(PAYLOAD).hexdigest(),
            payload_size=len(PAYLOAD),
            identity=MAIN,
            detail="mac",
        )
    ]


def test_the_raw_payload_is_stored_nowhere(db: sqlite3.Connection) -> None:
    quarantine(db, PAYLOAD, "malformed", received_ms=T0)
    dump = "\n".join(db.iterdump())  # every row of every table, as SQL text
    assert 'INSERT INTO "quarantine"' in dump  # the dump does include the quarantine row
    for fragment in ("sig=", "boot_id=", "site_id=cairo", PAYLOAD.hex()):
        assert fragment not in dump, f"payload fragment {fragment!r} found in the store"


def test_a_rejected_message_never_reaches_readings(db: sqlite3.Connection) -> None:
    for cause in QUARANTINE_CAUSES:
        quarantine(db, PAYLOAD, cause, received_ms=T0, identity=MAIN)
    assert count(db, "quarantine") == len(QUARANTINE_CAUSES)
    assert count(db, "readings") == 0


def test_an_unknown_cause_is_refused_before_writing(db: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="cause"):
        quarantine(db, PAYLOAD, "looked_odd", received_ms=T0)
    assert count(db, "quarantine") == 0


def test_quarantine_accepts_a_message_with_no_usable_identity(db: sqlite3.Connection) -> None:
    # A malformed message may name no device at all; an unknown one names a device the store
    # has never registered, so quarantine has no foreign key.
    quarantine(db, b"\xff\xfe not even text", "malformed", received_ms=T0)
    quarantine(
        db, PAYLOAD, "unknown_device", received_ms=T0, identity=DeviceIdentity("aswan", "main")
    )
    entries = read_quarantine(db)
    assert entries[0].identity is None
    assert entries[1].identity == DeviceIdentity("aswan", "main")


def test_quarantine_can_be_read_for_a_time_range(db: sqlite3.Connection) -> None:
    for offset in (3_000, 1_000, 2_000):
        quarantine(db, PAYLOAD, "stale", received_ms=T0 + offset)
    window = read_quarantine(db, since_ms=T0 + 1_000, until_ms=T0 + 2_000)
    assert [e.received_ms for e in window] == [T0 + 1_000, T0 + 2_000]


# Durability: the API reads the store from its own process.


def test_writes_are_committed_for_other_connections(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    writer = connect(path)
    create_schema(writer)
    register_device(writer, MAIN)
    store_reading(writer, reading(1))
    quarantine(writer, PAYLOAD, "replay", received_ms=T0, identity=MAIN)
    reader = connect(path)
    try:
        assert [r.seq for r in read_readings(reader, MAIN)] == [1]
        assert [e.cause for e in read_quarantine(reader)] == ["replay"]
    finally:
        reader.close()
        writer.close()


# Sequence history (reloaded by the Verifier on start, SR-04)


def test_a_device_with_no_readings_has_no_history(db: sqlite3.Connection) -> None:
    assert read_sequence_history(db, MAIN) is None


def test_history_is_the_reading_stored_last_and_the_other_boots(db: sqlite3.Connection) -> None:
    other, newest = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb"
    for r in (reading(7, boot_id=other), reading(41), reading(2, boot_id=newest)):
        store_reading(db, r)
    store_reading(db, reading(99, identity=REFERENCE))  # another device's numbers do not count
    assert read_sequence_history(db, MAIN) == SequenceHistory(
        boot_id=newest, seq=2, past_boots=frozenset({other, BOOT})
    )
    assert read_sequence_history(db, REFERENCE) == SequenceHistory(BOOT, 99, frozenset())
