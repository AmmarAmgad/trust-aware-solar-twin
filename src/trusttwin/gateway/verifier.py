"""The Verifier: the gateway's first check on every message (P1.5; completed in P2.2).

A message is stored only if every check passes; anything else is quarantined with its reason and
never reaches `readings` (fails closed, FR-VER-05). The checks run in the message spec's order
(C1, "Verifier checks and reject reasons"), and the first failure wins:

1. the payload parses as message v1 (`malformed`; a `device_id` other than main/reference is
   `unknown_device`, raised by the parser);
2. the topic, and the publisher when the broker reports one, name the payload's device
   (`wrong_topic`);
3. the device is one of this experiment's (`unknown_device`);
4. the HMAC matches that device's key (`bad_signature`);
5. `ts` is inside the window around the gateway's Clock (`stale` / `future`), or is a late
   reading (below);
6. `boot_id` and `seq` pass the sequence rule (`replay` / `duplicate`).

Steps 1 and 4 are P1.1's stateless `trusttwin.common.message`; the topic, known devices, time window
and sequence rule are the Verifier's.

**Sequence rule** (spec "Sequence rule", with the open points decided with the task owner on
15 Dec 2026). Per device the Verifier remembers the boot it last accepted and its last `seq`:

- same boot, higher `seq`: accepted; skipped numbers are reported as `Accepted.missed`. A gap is
  detected, not rejected (FR-VER-04 says detect; the spec lets `seq` rise "by at least 1"), so a
  lost packet never makes the next good reading be thrown away. `sequence_gap` is therefore not
  raised in P1.5; P2.2 decides whether gaps get their own log.
- same boot, equal `seq`: `duplicate`; lower `seq`: `replay`.
- a boot seen before that is not the current one: `replay`, whatever its `seq`.
- a new boot: accepted as a reboot (its `ts` already passed the window); a first `seq` above 1
  reports the readings it missed.
- the first message from a device the store holds no reading of: accepted with nothing reported, as
  its history is unknown.

The state is kept in memory and **reloaded from the store when the Verifier starts** (SR-04, gate
P0 review, inbox m-1): each device's current boot and `seq` are those of its reading stored last,
and every other boot it has readings from is a past boot. So a message held back across a gateway
restart is still a `replay`, and the boot stored last can still send late readings. The store's
unique key also refuses a reading it already holds (`duplicate`). Only an accepted and stored
message moves the state, so a rejected one (a forgery with a huge `seq`) cannot lock out the real
device.

**Late readings** (spec "Late readings", gate P0 review M2). A device resends what it buffered
during a link loss with the original `ts`, which is older than the window. Such a reading is stored
and marked `late` when it belongs to the device's **current** boot (one the Verifier accepted with a
fresh `ts`, so a replay cannot open a boot in the past) and is at most `late_max_ms` old (default
15 min); the sequence rule still applies, so a resent copy is `duplicate` or `replay`. Anything
else older than the window is `stale`, including every old reading of a device with nothing in the
store, when no boot is current yet. A late reading moves the sequence state like any other, but is
never used for the current trust state or a decision (NFR-SEC-08): its readers filter on `late`.

**Publisher identity.** Until the broker has TLS (P2.1), the gateway cannot tell which client
published a message, so `publisher` is optional and the topic alone is checked. Once P2.1 passes the
TLS identity, a publisher that differs from the payload's device is `wrong_topic`.

Time comes only from the injected Clock (hard rule 4); settings come from `VerifierConfig` (C14).
Each device is checked with its own KeyProvider and never another's (hard rule 3).
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from trusttwin.common import Clock, DeviceIdentity, KeyProvider, SensorSample
from trusttwin.common.message import Message, MessageError, RejectReason, parse, verify
from trusttwin.gateway.config import VerifierConfig
from trusttwin.store.records import (
    SequenceHistory,
    StoredReading,
    quarantine,
    read_sequence_history,
    register_device,
    store_reading,
)

_TOPIC_PREFIX = ("twin", "v1")  # C16: twin/v1/{site_id}/{device_id}/reading
_TOPIC_SUFFIX = "reading"


@dataclass(frozen=True, slots=True)
class Accepted:
    """A stored reading, and how many readings of this device were skipped just before it."""

    reading: StoredReading  # `reading.late` says whether it came after the window
    missed: int


@dataclass(frozen=True, slots=True)
class Rejection:
    """Why a message was not stored, and which device it claimed to come from (None if unknown)."""

    reason: RejectReason
    identity: DeviceIdentity | None


class _Sequence:
    """One device's sequence state: its current boot, last accepted `seq`, and its past boots."""

    def __init__(self, history: SequenceHistory | None = None) -> None:
        self.boot_id: str | None = history.boot_id if history else None
        self.seq = history.seq if history else 0
        self.past_boots: set[str] = set(history.past_boots) if history else set()

    def missed_before(self, message: Message) -> int:
        """How many readings were skipped before `message`; raises if it must be rejected."""
        if self.boot_id is None:
            return 0  # first message since the gateway started: history unknown
        if message.boot_id == self.boot_id:
            if message.seq == self.seq:
                raise MessageError("duplicate")
            if message.seq < self.seq:
                raise MessageError("replay")
            return message.seq - self.seq - 1
        if message.boot_id in self.past_boots:
            raise MessageError("replay")
        return message.seq - 1  # a reboot; seq starts at 1

    def is_current_boot(self, message: Message) -> bool:
        """True when `message` belongs to the boot this device last had accepted."""
        return self.boot_id is not None and message.boot_id == self.boot_id

    def accept(self, message: Message) -> None:
        if self.boot_id is not None and message.boot_id != self.boot_id:
            self.past_boots.add(self.boot_id)
        self.boot_id = message.boot_id
        self.seq = message.seq


class Verifier:
    """Checks each incoming message and stores it or quarantines it. One per gateway, all sites."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        config: VerifierConfig,
        providers: Iterable[KeyProvider],
        clock: Clock,
    ) -> None:
        self._conn = conn
        self._config = config
        self._clock = clock
        self._providers = _one_provider_per_device(providers, config)
        for identity in sorted(config.known_devices, key=str):
            register_device(conn, identity)
        # Reload what was accepted before this start (SR-04): a gateway restart must not turn a
        # held-back older message into "the first message from this device".
        self._sequences = {
            identity: _Sequence(read_sequence_history(conn, identity))
            for identity in config.known_devices
        }

    def handle(
        self, topic: str, payload: bytes, publisher: DeviceIdentity | None = None
    ) -> Accepted | Rejection:
        """Verify one message from `topic`; store it, or quarantine it and say why."""
        received_ms = self._clock.now_ms()
        try:
            message, missed, late = self._check(topic, payload, publisher, received_ms)
            reading = _to_reading(message, received_ms, late)
            _store_once(self._conn, reading)
        except MessageError as err:
            # The claim is what the payload says if it parsed far enough, else the topic's.
            identity = _claimed_identity(payload) or topic_identity(topic)
            quarantine(self._conn, payload, err.reason, received_ms=received_ms, identity=identity)
            return Rejection(err.reason, identity)
        self._sequences[message.identity].accept(message)  # only a stored message moves it
        return Accepted(reading, missed)

    def _check(
        self, topic: str, payload: bytes, publisher: DeviceIdentity | None, now_ms: int
    ) -> tuple[Message, int, bool]:
        message, _sig = parse(payload)  # 1. malformed / unknown_device (not main or reference)
        identity = message.identity
        if topic_identity(topic) != identity or publisher not in (None, identity):
            raise MessageError("wrong_topic")  # 2.
        if not self._config.knows(identity):
            raise MessageError("unknown_device")  # 3.
        message = verify(payload, self._providers[identity])  # 4. bad_signature
        # 5. Only after the signature: an unsigned payload must not learn the window.
        window = self._config.window_ms
        sequence = self._sequences[identity]
        if message.ts > now_ms + window:
            raise MessageError("future")
        late = message.ts < now_ms - window
        if late and (
            now_ms - message.ts > self._config.late_max_ms or not sequence.is_current_boot(message)
        ):
            raise MessageError("stale")
        missed = sequence.missed_before(message)  # 6. replay / duplicate
        return message, missed, late


def _store_once(conn: sqlite3.Connection, reading: StoredReading) -> None:
    """Store `reading`; one already in the store (after a gateway restart) is a duplicate."""
    try:
        store_reading(conn, reading)
    except sqlite3.IntegrityError as err:
        if "UNIQUE" not in str(err):
            raise  # any other schema refusal is a bug here, not a message to quarantine
        raise MessageError("duplicate") from None


def topic_identity(topic: str) -> DeviceIdentity | None:
    """The device a C16 reading topic names, or None if it is not a well-formed reading topic."""
    parts = topic.split("/")
    if len(parts) != 5 or tuple(parts[:2]) != _TOPIC_PREFIX or parts[4] != _TOPIC_SUFFIX:
        return None
    try:
        return DeviceIdentity(parts[2], parts[3])
    except ValueError:
        return None


def _claimed_identity(payload: bytes) -> DeviceIdentity | None:
    try:
        return parse(payload)[0].identity
    except MessageError:
        return None


def _to_reading(message: Message, received_ms: int, late: bool) -> StoredReading:
    # The store keeps REAL columns (C4); the Decimal text has at most 3 fractional digits. A missing
    # value (empty in C1) is NaN in the sample, C3's convention, and NULL in the store.
    return StoredReading(
        identity=message.identity,
        boot_id=message.boot_id,
        seq=message.seq,
        ts_ms=message.ts,
        received_ms=received_ms,
        sample=SensorSample(
            voltage_v=_measured(message.voltage_v),
            current_a=_measured(message.current_a),
            power_w=_measured(message.power_w),
            temperature_c=_measured(message.temperature_c),
        ),
        late=late,
    )


def _measured(value: Decimal | None) -> float:
    return math.nan if value is None else float(value)


def _one_provider_per_device(
    providers: Iterable[KeyProvider], config: VerifierConfig
) -> dict[DeviceIdentity, KeyProvider]:
    by_device: dict[DeviceIdentity, KeyProvider] = {}
    for provider in providers:
        identity = provider.identity
        if identity in by_device:
            raise ValueError(f"two key providers for {identity}")
        if not config.knows(identity):
            raise ValueError(f"a key provider for {identity}, which is not in the config")
        by_device[identity] = provider
    missing = sorted(str(d) for d in config.known_devices - by_device.keys())
    if missing:
        raise ValueError(f"no key provider for {', '.join(missing)}")
    return by_device


__all__ = ["Accepted", "Rejection", "Verifier", "topic_identity"]
