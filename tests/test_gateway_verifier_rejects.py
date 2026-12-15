"""P1.5 "done when": one test per reject case, each quarantined with its cause and never stored.

Trust-boundary tests (tests instructions): forged, tampered, wrong key, wrong topic, unknown device,
stale and future each rejected with the right reason, in the message spec's check order (the first
failure wins). Replay, duplicate and sequence gap are in `test_gateway_verifier_sequence.py`.

Every reject must leave `readings` empty and add exactly one quarantine row with the reason, the
payload's SHA-256 and the claimed identity, never the payload (FR-VER-05).
"""

from __future__ import annotations

import hashlib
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
    vector,
    vector_payload,
    vector_provider,
)

from trusttwin.common import DeviceIdentity
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Rejection, Verifier
from trusttwin.store import connect, create_schema
from trusttwin.store.records import read_quarantine

WINDOW_MS = 5_000
CONFIG = VerifierConfig(known_devices=frozenset({CAIRO_MAIN, CAIRO_REFERENCE}), window_ms=WINDOW_MS)
ASWAN_MAIN = DeviceIdentity("aswan", "main")


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    yield conn
    conn.close()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(VECTOR_TS)


@pytest.fixture
def main() -> FakeKeyProvider:
    return vector_provider("main-cairo")


@pytest.fixture
def verifier(db: sqlite3.Connection, clock: FixedClock, main: FakeKeyProvider) -> Verifier:
    return Verifier(db, CONFIG, [main, vector_provider("reference-cairo")], clock)


def assert_rejected(
    verifier: Verifier,
    db: sqlite3.Connection,
    topic_name: str,
    payload: bytes,
    reason: str,
    identity: DeviceIdentity | None = CAIRO_MAIN,
    publisher: DeviceIdentity | None = None,
) -> None:
    result = verifier.handle(topic_name, payload, publisher=publisher)
    assert result == Rejection(reason, identity)
    assert db.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 0
    [entry] = read_quarantine(db)
    assert entry.cause == reason
    assert entry.identity == identity
    assert entry.payload_sha256 == hashlib.sha256(payload).hexdigest()
    assert entry.payload_size == len(payload)


def replace(payload: bytes, old: bytes, new: bytes) -> bytes:
    assert payload.count(old) == 1
    return payload.replace(old, new)


# malformed


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"not a message",
        b"\xff\xfe\x00",
        b"x" * 600,  # over the 512-byte limit
    ],
)
def test_a_payload_that_does_not_parse_is_malformed(
    verifier: Verifier, db: sqlite3.Connection, payload: bytes
) -> None:
    # Nothing could be read from the payload, so the claim is the topic's.
    assert_rejected(verifier, db, topic(CAIRO_MAIN), payload, "malformed")


def test_a_dropped_field_is_malformed(verifier: Verifier, db: sqlite3.Connection) -> None:
    payload = replace(vector_payload("main-cairo"), b"power_w=56.835\n", b"")
    assert_rejected(verifier, db, topic(CAIRO_MAIN), payload, "malformed")


def test_malformed_on_a_bad_topic_claims_no_device(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    assert_rejected(verifier, db, "twin/v1/cairo", b"junk", "malformed", identity=None)


# wrong_topic


def test_a_payload_on_another_devices_topic_is_wrong_topic(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    # A valid, correctly signed main reading published on the reference topic.
    assert_rejected(
        verifier, db, topic(CAIRO_REFERENCE), vector_payload("main-cairo"), "wrong_topic"
    )


@pytest.mark.parametrize(
    "bad_topic",
    [
        "twin/v1/cairo/main",
        "twin/v1/cairo/main/reading/extra",
        "twin/v2/cairo/main/reading",
        "other/v1/cairo/main/reading",
        "twin/v1/cairo/main/status",
        "twin/v1/Cairo/main/reading",
        "twin/v1/+/main/reading",
        "",
    ],
)
def test_a_topic_that_is_not_a_reading_topic_is_wrong_topic(
    verifier: Verifier, db: sqlite3.Connection, bad_topic: str
) -> None:
    assert_rejected(verifier, db, bad_topic, vector_payload("main-cairo"), "wrong_topic")


def test_a_publisher_that_is_not_the_payloads_device_is_wrong_topic(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    # From P2.1 the broker reports who published: the reference node posting as main.
    assert_rejected(
        verifier,
        db,
        topic(CAIRO_MAIN),
        vector_payload("main-cairo"),
        "wrong_topic",
        publisher=CAIRO_REFERENCE,
    )


# unknown_device


def test_a_site_not_in_the_config_is_unknown_device(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    aswan = throwaway_provider(ASWAN_MAIN)  # signed with some key, but no such device here
    assert_rejected(
        verifier, db, topic(ASWAN_MAIN), signed(aswan), "unknown_device", identity=ASWAN_MAIN
    )


def test_a_device_other_than_main_or_reference_is_unknown_device(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    payload = replace(vector_payload("main-cairo"), b"device_id=main", b"device_id=spare")
    # `spare` is not a device identity at all, and the topic names main: the claim is the topic's.
    assert_rejected(verifier, db, topic(CAIRO_MAIN), payload, "unknown_device")


# bad_signature


def test_a_tampered_value_is_bad_signature(verifier: Verifier, db: sqlite3.Connection) -> None:
    payload = replace(vector_payload("main-cairo"), b"current_a=4.210", b"current_a=9.210")
    assert_rejected(verifier, db, topic(CAIRO_MAIN), payload, "bad_signature")


def test_a_forgery_with_another_key_is_bad_signature(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    forger = throwaway_provider(CAIRO_MAIN)  # right device name, wrong key
    assert_rejected(verifier, db, topic(CAIRO_MAIN), signed(forger), "bad_signature")


def test_main_signed_with_the_reference_key_is_bad_signature(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    # Hard rule 3: the reference panel's key never vouches for the main panel.
    as_main = FakeKeyProvider(CAIRO_MAIN, vector("reference-cairo")["key"])
    assert_rejected(verifier, db, topic(CAIRO_MAIN), signed(as_main), "bad_signature")


# stale / future: now - window <= ts <= now + window, from the gateway's Clock


@pytest.mark.parametrize("offset", [-WINDOW_MS, 0, WINDOW_MS])
def test_a_timestamp_inside_the_window_is_accepted(
    verifier: Verifier, clock: FixedClock, main: FakeKeyProvider, offset: int
) -> None:
    clock.now = VECTOR_TS - offset  # the message's ts is `offset` ms from the gateway's now
    assert not isinstance(verifier.handle(topic(CAIRO_MAIN), signed(main)), Rejection)


def test_a_timestamp_older_than_the_window_is_stale(
    verifier: Verifier, db: sqlite3.Connection, clock: FixedClock, main: FakeKeyProvider
) -> None:
    clock.now = VECTOR_TS + WINDOW_MS + 1
    assert_rejected(verifier, db, topic(CAIRO_MAIN), signed(main), "stale")


def test_a_timestamp_beyond_the_window_is_future(
    verifier: Verifier, db: sqlite3.Connection, clock: FixedClock, main: FakeKeyProvider
) -> None:
    clock.now = VECTOR_TS - WINDOW_MS - 1
    assert_rejected(verifier, db, topic(CAIRO_MAIN), signed(main), "future")


@pytest.mark.parametrize(("window_ms", "stale"), [(5_000, True), (30_000, False)])
def test_the_window_comes_from_the_config(
    db: sqlite3.Connection, main: FakeKeyProvider, window_ms: int, stale: bool
) -> None:
    # Experiment 12: the same 20 s-old message is stale with a 5 s window, fresh with 30 s.
    config = VerifierConfig(known_devices=CONFIG.known_devices, window_ms=window_ms)
    clock = FixedClock(VECTOR_TS + 20_000)
    verifier = Verifier(db, config, [main, vector_provider("reference-cairo")], clock)
    result = verifier.handle(topic(CAIRO_MAIN), signed(main))
    assert (result == Rejection("stale", CAIRO_MAIN)) is stale


# The first failing check wins (spec order)


def test_a_bad_signature_is_reported_before_a_stale_timestamp(
    verifier: Verifier, db: sqlite3.Connection, clock: FixedClock
) -> None:
    # Old and forged: the signature check comes first, and a forger must not learn the window.
    clock.now = VECTOR_TS + 60_000
    forger = throwaway_provider(CAIRO_MAIN)
    assert_rejected(verifier, db, topic(CAIRO_MAIN), signed(forger), "bad_signature")


def test_wrong_topic_is_reported_before_unknown_device(
    verifier: Verifier, db: sqlite3.Connection
) -> None:
    aswan = throwaway_provider(ASWAN_MAIN)
    assert_rejected(
        verifier, db, topic(CAIRO_MAIN), signed(aswan), "wrong_topic", identity=ASWAN_MAIN
    )


def test_every_reject_is_logged_and_nothing_is_stored(
    verifier: Verifier, db: sqlite3.Connection, clock: FixedClock
) -> None:
    payloads = [
        (topic(CAIRO_MAIN), b"junk"),
        (topic(CAIRO_REFERENCE), vector_payload("main-cairo")),
        (topic(CAIRO_MAIN), signed(throwaway_provider(CAIRO_MAIN))),
    ]
    for topic_name, payload in payloads:
        verifier.handle(topic_name, payload)
    assert [e.cause for e in read_quarantine(db)] == ["malformed", "wrong_topic", "bad_signature"]
    assert db.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 0
