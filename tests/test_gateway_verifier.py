"""P1.5: the Verifier accepts only fully verified messages and stores them (step 4: the clean path).

Clean traffic must pass with no false rejections (gateway instructions): both P0.3 vectors are
accepted and stored with exactly their values, the gateway's Clock stamps `received_ms`, and the
Verifier is set up from config and one key provider per known device. Reject cases, one test each,
are in `test_gateway_verifier_rejects.py`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest
from verifier_fixtures import (
    CAIRO_MAIN,
    CAIRO_REFERENCE,
    VECTOR_TS,
    FixedClock,
    signed,
    throwaway_provider,
    topic,
    vector,
    vector_payload,
    vector_provider,
)

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Accepted, Verifier
from trusttwin.store import connect, create_schema
from trusttwin.store.records import StoredReading, read_quarantine, read_readings

CONFIG = VerifierConfig(known_devices=frozenset({CAIRO_MAIN, CAIRO_REFERENCE}))
ARRIVAL = VECTOR_TS + 120  # 120 ms after the device stamped it


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    yield conn
    conn.close()


@pytest.fixture
def verifier(db: sqlite3.Connection) -> Verifier:
    providers = [vector_provider("main-cairo"), vector_provider("reference-cairo")]
    return Verifier(db, CONFIG, providers, FixedClock(ARRIVAL))


# Clean traffic: both spec vectors


@pytest.mark.parametrize("name", ["main-cairo", "reference-cairo"])
def test_a_spec_vector_is_accepted_and_stored_as_sent(
    verifier: Verifier, db: sqlite3.Connection, name: str
) -> None:
    fields = vector(name)["fields"]
    identity = DeviceIdentity(fields["site_id"], fields["device_id"])
    result = verifier.handle(topic(identity), vector_payload(name))
    expected = StoredReading(
        identity=identity,
        boot_id=fields["boot_id"],
        seq=int(fields["seq"]),
        ts_ms=int(fields["ts"]),
        received_ms=ARRIVAL,
        sample=SensorSample(
            voltage_v=float(fields["voltage_v"]),
            current_a=float(fields["current_a"]),
            power_w=float(fields["power_w"]),
            temperature_c=float(fields["temperature_c"]),
        ),
    )
    assert result == Accepted(expected, missed=0)
    assert read_readings(db, identity) == [expected]
    assert read_quarantine(db) == []


def test_a_reading_with_a_missing_sensor_is_accepted_and_stored_as_null(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    """Vector 3, the INA226 missing, follows vector 1: it is a signed reading like any other."""
    assert isinstance(verifier.handle(topic(CAIRO_MAIN), vector_payload("main-cairo")), Accepted)
    result = verifier.handle(topic(CAIRO_MAIN), vector_payload("main-cairo-missing"))
    assert isinstance(result, Accepted) and result.missed == 0
    assert read_quarantine(db) == []
    row = db.execute(
        "SELECT voltage_v, current_a, power_w, temperature_c FROM readings WHERE seq = 43"
    ).fetchone()
    assert row == (None, None, None, 31.25)


def test_main_and_reference_are_stored_apart(verifier: Verifier, db: sqlite3.Connection) -> None:
    verifier.handle(topic(CAIRO_MAIN), vector_payload("main-cairo"))
    verifier.handle(topic(CAIRO_REFERENCE), vector_payload("reference-cairo"))
    assert [r.seq for r in read_readings(db, CAIRO_MAIN)] == [42]
    assert [r.seq for r in read_readings(db, CAIRO_REFERENCE)] == [7]


def test_received_ms_comes_from_the_gateway_clock(db: sqlite3.Connection) -> None:
    main = throwaway_provider(CAIRO_MAIN)
    clock = FixedClock(VECTOR_TS)
    verifier = Verifier(db, CONFIG, [main, throwaway_provider(CAIRO_REFERENCE)], clock)
    clock.now = VECTOR_TS + 1_234
    stored = verifier.handle(topic(CAIRO_MAIN), signed(main, ts=VECTOR_TS))
    assert isinstance(stored, Accepted)
    stored = stored.reading
    assert stored.received_ms == VECTOR_TS + 1_234
    assert stored.ts_ms == VECTOR_TS  # the device's own time, kept apart


def test_a_matching_publisher_is_accepted(verifier: Verifier, db: sqlite3.Connection) -> None:
    # From P2.1 the broker's TLS identity says who published; it must match the payload.
    result = verifier.handle(topic(CAIRO_MAIN), vector_payload("main-cairo"), publisher=CAIRO_MAIN)
    assert isinstance(result, Accepted)


def test_the_verifier_registers_its_known_devices(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    rows = db.execute("SELECT site_id, device_id FROM devices ORDER BY device_id").fetchall()
    assert rows == [("cairo", "main"), ("cairo", "reference")]


# Set-up: one key provider per known device, no more, no less


def test_every_known_device_needs_a_key_provider(db: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="no key provider"):
        Verifier(db, CONFIG, [throwaway_provider(CAIRO_MAIN)], FixedClock(VECTOR_TS))


def test_a_key_provider_for_an_unknown_device_is_refused(db: sqlite3.Connection) -> None:
    extra = throwaway_provider(DeviceIdentity("aswan", "main"))
    providers = [throwaway_provider(CAIRO_MAIN), throwaway_provider(CAIRO_REFERENCE), extra]
    with pytest.raises(ValueError, match="not in the config"):
        Verifier(db, CONFIG, providers, FixedClock(VECTOR_TS))


def test_two_key_providers_for_one_device_are_refused(db: sqlite3.Connection) -> None:
    providers = [
        throwaway_provider(CAIRO_MAIN),
        throwaway_provider(CAIRO_MAIN),
        throwaway_provider(CAIRO_REFERENCE),
    ]
    with pytest.raises(ValueError, match="two key providers"):
        Verifier(db, CONFIG, providers, FixedClock(VECTOR_TS))
