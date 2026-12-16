"""Write and read the reading store: accepted readings and quarantined messages (C4, P1.5).

The Verifier (P1.5, completed in P2.2) is the only writer of these two tables; the twin, the API,
federated learning and the experiments read them. The code lives here rather than in the gateway
so the API process can read readings without importing gateway code (P0.7, tested in
`tests/test_architecture.py`).

Two rules this module keeps no matter what the caller passes:

- **A rejected message is never stored.** `quarantine` takes the raw payload only to hash and
  measure it; the payload itself is written nowhere (FR-VER-05, C12: the API never serves raw
  signed payloads). The Verifier decides what is accepted; the schema's unique key is the last
  line of defence against storing a replay twice.
- **Every write is committed before returning.** The API reads from its own process and must see
  a reading as soon as the Verifier has accepted it.

Values are stored exactly as they arrived. A faulty or attacked sensor produces odd numbers, and
those must reach the detectors, so nothing here range-checks a measurement. A measurement the
sensor could not give (NaN in the `SensorSample`, an empty value in C1) is stored as NULL and read
back as NaN: missing, never a number.
"""

import hashlib
import math
import sqlite3
from dataclasses import dataclass, fields

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.store import QUARANTINE_CAUSES

# The measurement columns, in `SensorSample`'s order (C3), which is also the SELECT's order below.
_MEASUREMENTS = tuple(f.name for f in fields(SensorSample))


@dataclass(frozen=True, slots=True)
class StoredReading:
    """One accepted reading: who sent it, its place in the device's boot, its times and values.

    `ts_ms` is the device's timestamp from the message; `received_ms` is the gateway's Clock when
    the Verifier accepted it. Both are integer milliseconds since the Unix epoch, UTC (C3).
    """

    identity: DeviceIdentity
    boot_id: str
    seq: int
    ts_ms: int
    received_ms: int
    sample: SensorSample
    late: bool = False  # resent after the timestamp window; never for trust or decisions


@dataclass(frozen=True, slots=True)
class QuarantineEntry:
    """One rejected message: why, when, and a fingerprint of the payload, never the payload.

    `identity` is the device the message claimed to come from, or None when no well-formed
    identity could be read from it (for example a malformed payload). It may name a device the
    store has never registered (`unknown_device`).
    """

    received_ms: int
    cause: str
    payload_sha256: str
    payload_size: int
    identity: DeviceIdentity | None = None
    detail: str | None = None


def register_device(conn: sqlite3.Connection, identity: DeviceIdentity) -> None:
    """Add a device to the store's known devices. Registering one twice does nothing."""
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO devices (site_id, device_id) VALUES (?, ?)",
            (identity.site_id, identity.device_id),
        )


def store_reading(conn: sqlite3.Connection, reading: StoredReading) -> int:
    """Store an accepted reading and return its row id.

    Raises `sqlite3.IntegrityError`, storing nothing, if this (device, boot, seq) is already
    stored, the device is not registered, or a field breaks the schema (for example a `boot_id`
    that is not 16 lowercase hex digits).
    """
    sample = reading.sample
    values = tuple(_stored(getattr(sample, name)) for name in _MEASUREMENTS)
    with conn:
        cur = conn.execute(
            "INSERT INTO readings (site_id, device_id, boot_id, seq, ts_ms, received_ms,"
            " voltage_v, current_a, power_w, temperature_c, late)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                reading.identity.site_id,
                reading.identity.device_id,
                reading.boot_id,
                reading.seq,
                reading.ts_ms,
                reading.received_ms,
                *values,
                int(reading.late),
            ),
        )
    return _row_id(cur)


def quarantine(
    conn: sqlite3.Connection,
    payload: bytes,
    cause: str,
    *,
    received_ms: int,
    identity: DeviceIdentity | None = None,
    detail: str | None = None,
) -> int:
    """Log a rejected message by its cause, SHA-256 and size, and return its row id.

    `payload` is hashed and measured, never stored. `detail` is a short note for humans; never
    put payload content or key material in it. Raises `ValueError`, storing nothing, for a cause
    that is not one of `QUARANTINE_CAUSES`.
    """
    if cause not in QUARANTINE_CAUSES:
        raise ValueError(f"unknown quarantine cause {cause!r}; expected one of {QUARANTINE_CAUSES}")
    with conn:
        cur = conn.execute(
            "INSERT INTO quarantine (received_ms, site_id, device_id, cause, detail,"
            " payload_sha256, payload_size) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                received_ms,
                identity.site_id if identity else None,
                identity.device_id if identity else None,
                cause,
                detail,
                hashlib.sha256(payload).hexdigest(),
                len(payload),
            ),
        )
    return _row_id(cur)


def read_readings(
    conn: sqlite3.Connection,
    identity: DeviceIdentity,
    *,
    since_ms: int | None = None,
    until_ms: int | None = None,
) -> list[StoredReading]:
    """One device's accepted readings, oldest first, optionally within [since_ms, until_ms].

    Ordered by the device's timestamp, then by arrival, so readings from two boots interleave in
    the order they were taken.
    """
    rows = conn.execute(
        "SELECT boot_id, seq, ts_ms, received_ms, late,"
        " voltage_v, current_a, power_w, temperature_c"
        " FROM readings WHERE site_id = ? AND device_id = ?"
        " AND (? IS NULL OR ts_ms >= ?) AND (? IS NULL OR ts_ms <= ?)"
        " ORDER BY ts_ms, id",
        (identity.site_id, identity.device_id, since_ms, since_ms, until_ms, until_ms),
    )
    return [
        StoredReading(
            identity=identity,
            boot_id=boot_id,
            seq=seq,
            ts_ms=ts_ms,
            received_ms=received_ms,
            sample=SensorSample(*(_loaded(value) for value in measurements)),
            late=bool(late),
        )
        for boot_id, seq, ts_ms, received_ms, late, *measurements in rows
    ]


@dataclass(frozen=True, slots=True)
class SequenceHistory:
    """What the store says about one device's sequence: its current boot and the boots before it.

    The Verifier reloads this when it starts, so a gateway restart does not forget which messages
    were already accepted (SR-04).
    """

    boot_id: str  # the boot of the reading stored last
    seq: int  # that reading's `seq`, the highest of its boot
    past_boots: frozenset[str]  # every other boot this device has readings from


def read_sequence_history(
    conn: sqlite3.Connection, identity: DeviceIdentity
) -> SequenceHistory | None:
    """The device's sequence state as the store holds it, or None if it has no readings.

    "Last" is the reading stored last (highest row id), not the highest `ts` or `seq`: a reboot
    starts again at `seq` 1, and a late reading carries an old `ts`. Within a boot the Verifier
    stores only rising `seq`, so the last row of the current boot also has its highest `seq`.
    """
    last = conn.execute(
        "SELECT boot_id, seq FROM readings WHERE site_id = ? AND device_id = ?"
        " ORDER BY id DESC LIMIT 1",
        (identity.site_id, identity.device_id),
    ).fetchone()
    if last is None:
        return None
    boot_id, seq = last
    past = conn.execute(
        "SELECT DISTINCT boot_id FROM readings"
        " WHERE site_id = ? AND device_id = ? AND boot_id != ?",
        (identity.site_id, identity.device_id, boot_id),
    )
    return SequenceHistory(boot_id, seq, frozenset(row[0] for row in past))


def _stored(value: float) -> float | None:
    """A measurement as stored: NULL when the sensor could not give it (NaN or infinite, C3)."""
    return value if math.isfinite(value) else None


def _loaded(value: float | None) -> float:
    """A stored measurement back in a `SensorSample`: NaN when it was missing (C3's convention)."""
    return math.nan if value is None else value


def read_quarantine(
    conn: sqlite3.Connection,
    *,
    since_ms: int | None = None,
    until_ms: int | None = None,
) -> list[QuarantineEntry]:
    """Quarantined messages, oldest first, optionally received within [since_ms, until_ms]."""
    rows = conn.execute(
        "SELECT received_ms, cause, payload_sha256, payload_size, site_id, device_id, detail"
        " FROM quarantine"
        " WHERE (? IS NULL OR received_ms >= ?) AND (? IS NULL OR received_ms <= ?)"
        " ORDER BY received_ms, id",
        (since_ms, since_ms, until_ms, until_ms),
    )
    return [
        QuarantineEntry(
            received_ms=received_ms,
            cause=cause,
            payload_sha256=sha,
            payload_size=size,
            identity=_identity_or_none(site_id, device_id),
            detail=detail,
        )
        for received_ms, cause, sha, size, site_id, device_id, detail in rows
    ]


def _identity_or_none(site_id: str | None, device_id: str | None) -> DeviceIdentity | None:
    if site_id is None or device_id is None:
        return None
    return DeviceIdentity(site_id, device_id)


def _row_id(cur: sqlite3.Cursor) -> int:
    row_id = cur.lastrowid
    if row_id is None:  # an INSERT always sets it; this would be a bug in sqlite3, not here
        raise RuntimeError("insert returned no row id")
    return row_id


__all__ = [
    "QuarantineEntry",
    "SequenceHistory",
    "StoredReading",
    "quarantine",
    "read_quarantine",
    "read_readings",
    "read_sequence_history",
    "register_device",
    "store_reading",
]
