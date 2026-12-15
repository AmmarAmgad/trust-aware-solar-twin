"""Message format v1: encode, parse, sign and check the signature (contract C1, P0.3 → P1.1).

The wire format is specified in `docs/message-spec.md`; this module is its Python implementation.
The Python devices (P1.4) sign with it, the gateway's Verifier (P1.5) parses and checks with it, and
the ESP32 firmware (P0.8, P1.8) must produce the same bytes, so the encoding rules here mirror the
firmware's to the bit, including how a float is rounded.

What this module does **not** do: the timestamp window and the sequence/replay rule need a clock and
memory of earlier readings, so they live in the Verifier (P1.5). Everything here is stateless.

Errors on the wire raise `MessageError` carrying only a reason code from the spec's table, never
the payload or any key material, so a rejected payload can be logged by its reason without leaking
anything (hard rule 2). A mistake by the caller (signing with the other panel's key, a value too
large to be a measurement) raises `ValueError` instead: that is a bug, not a reject.

A measurement the sensor could not give (NaN or infinite in the `SensorSample`, C3) is **missing**:
it is written as an empty value (`voltage_v=`) and signed like every other field, so the gateway
learns exactly which sensor failed. It is never written as 0 or as the last value (NFR-SEC-16,
SR-27).
"""

from __future__ import annotations

import hmac
import math
import re
import secrets
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final, Literal, get_args

from trusttwin.common.identity import DEVICE_IDS, DeviceIdentity
from trusttwin.common.keys import KeyProvider
from trusttwin.common.sensing import SensorSample

VERSION: Final = 1

# Field order of the canonical string (spec § Fields). `sig` follows and is not signed.
FIELDS: Final = (
    "v",
    "site_id",
    "device_id",
    "boot_id",
    "seq",
    "ts",
    "voltage_v",
    "current_a",
    "power_w",
    "temperature_c",
)

# Fractional digits of each measured value (spec § Fields).
DECIMAL_PLACES: Final = {"voltage_v": 3, "current_a": 3, "power_w": 3, "temperature_c": 2}

# A real payload is about 220 bytes; anything far bigger is rejected before parsing.
MAX_PAYLOAD_BYTES: Final = 512

# Every reject reason in the spec's Verifier table. This module raises `malformed`,
# `unknown_device`, `wrong_topic` and `bad_signature`; the Verifier (P1.5) raises the others.
RejectReason = Literal[
    "malformed",
    "wrong_topic",
    "unknown_device",
    "bad_signature",
    "stale",
    "future",
    "replay",
    "duplicate",
    "sequence_gap",
]
REJECT_REASONS: Final[tuple[str, ...]] = get_args(RejectReason)

_INTEGER = re.compile(r"0|[1-9][0-9]*")
_BOOT_ID = re.compile(r"[0-9a-f]{16}")
_SIG = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[a-z][a-z0-9_-]*")  # the identity pattern; device_id's set is checked apart
_DECIMAL = {
    name: re.compile(rf"-?(0|[1-9][0-9]*)\.[0-9]{{{places}}}")
    for name, places in DECIMAL_PLACES.items()
}

# Floats go to whole nano-units before rounding, as the firmware does (canonical.cpp).
_NANO = 10**9
_MAX_NANO = 9.0e18


class MessageError(Exception):
    """A payload rejected on the wire. `reason` is a code from the spec's reject table only."""

    def __init__(self, reason: RejectReason) -> None:
        if reason not in REJECT_REASONS:
            raise ValueError(f"unknown reject reason {reason!r}")
        super().__init__(reason)
        self.reason: RejectReason = reason


def new_boot_id() -> str:
    """A fresh random `boot_id` (16 lowercase hex digits), drawn once per device boot."""
    return secrets.token_hex(8)


def fixed_decimal(value: float, places: int) -> Decimal:
    """`value` rounded to `places` fractional digits exactly as the firmware rounds it.

    A double cannot hold most decimal halves (4.2105 is 4.21049999…), so rounding it directly would
    round some halves down. Like `fixed_decimal` in the firmware, go to whole nano-units first
    (the same double multiply, then the nearest integer), then round half away from zero in exact
    arithmetic. A value that rounds to zero is +0, never -0, so it is written `0.000`.
    """
    if not math.isfinite(value):
        raise ValueError("a measured value must be finite")
    nano_d = value * 1e9
    if abs(nano_d) > _MAX_NANO:
        raise ValueError("a measured value is out of range")
    nano = Decimal(nano_d).to_integral_value(rounding=ROUND_HALF_UP)  # = llround
    rounded = (nano / _NANO).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return rounded.copy_abs() if rounded.is_zero() else rounded


def _format_decimal(value: Decimal) -> str:
    text = format(value, "f")
    return text[1:] if text.startswith("-") and value.is_zero() else text


def _format_measurement(value: Decimal | None) -> str:
    """A measurement's wire text: its fixed decimal, or empty when it is missing."""
    return "" if value is None else _format_decimal(value)


@dataclass(frozen=True, slots=True)
class Message:
    """One reading in message format v1, without its signature.

    Measured values are `Decimal` with the spec's exact number of fractional digits, so a parsed
    message turns back into the very same text, or `None` when the sensor could not give the value
    (written as an empty value on the wire). Build one from a sensor reading with
    `Message.from_sample`; construction checks every field so an invalid message cannot exist.
    """

    site_id: str
    device_id: str
    boot_id: str
    seq: int
    ts: int
    voltage_v: Decimal | None
    current_a: Decimal | None
    power_w: Decimal | None
    temperature_c: Decimal | None

    def __post_init__(self) -> None:
        DeviceIdentity(self.site_id, self.device_id)  # raises ValueError if either is invalid
        if not isinstance(self.boot_id, str) or not _BOOT_ID.fullmatch(self.boot_id):
            raise ValueError("boot_id must be 16 lowercase hex digits")
        if type(self.seq) is not int or self.seq < 1:
            raise ValueError("seq must be an int, 1 or more")
        if type(self.ts) is not int or self.ts < 0:
            raise ValueError("ts must be an int of milliseconds, 0 or more")
        for name, places in DECIMAL_PLACES.items():
            value = getattr(self, name)
            if value is None:
                continue  # missing: the sensor gave no value
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError(f"{name} must be a finite Decimal")
            if value.as_tuple().exponent != -places:
                raise ValueError(f"{name} must have exactly {places} fractional digits")

    @classmethod
    def from_sample(
        cls, identity: DeviceIdentity, boot_id: str, seq: int, ts: int, sample: SensorSample
    ) -> Message:
        """The message for one sensor reading, its floats rounded the firmware's way.

        A NaN or infinite value is a measurement the sensor could not give: it becomes `None`
        (missing), never a number.
        """
        values = {name: getattr(sample, name) for name in DECIMAL_PLACES}
        return cls(
            site_id=identity.site_id,
            device_id=identity.device_id,
            boot_id=boot_id,
            seq=seq,
            ts=ts,
            **{
                name: fixed_decimal(value, DECIMAL_PLACES[name]) if math.isfinite(value) else None
                for name, value in values.items()
            },
        )

    @property
    def identity(self) -> DeviceIdentity:
        """The device that sent (or will send) this reading."""
        return DeviceIdentity(self.site_id, self.device_id)

    @property
    def missing(self) -> tuple[str, ...]:
        """The measurements the sensor could not give, in spec order (empty when none)."""
        return tuple(name for name in DECIMAL_PLACES if getattr(self, name) is None)

    def values(self) -> dict[str, str]:
        """The ten canonical fields as their wire text, in spec order."""
        return {
            "v": str(VERSION),
            "site_id": self.site_id,
            "device_id": self.device_id,
            "boot_id": self.boot_id,
            "seq": str(self.seq),
            "ts": str(self.ts),
            **{name: _format_measurement(getattr(self, name)) for name in DECIMAL_PLACES},
        }


def canonical_bytes(message: Message) -> bytes:
    """What is signed: the ten `name=value` lines joined by LF, no trailing newline, UTF-8."""
    return "\n".join(f"{name}={value}" for name, value in message.values().items()).encode()


def sign(message: Message, provider: KeyProvider) -> bytes:
    """The published payload: the canonical bytes, an LF, then `sig=<64 lowercase hex>`.

    Main and reference never sign with each other's key (hard rule 3): a provider for another
    device than the message's raises `ValueError`, since choosing it is the caller's job.
    """
    if provider.identity != message.identity:
        raise ValueError("the key provider belongs to another device than the message")
    body = canonical_bytes(message)
    return body + b"\nsig=" + provider.mac(body).hex().encode()


def _decode(payload: bytes | str) -> str:
    if isinstance(payload, str):
        if not payload.isascii():
            raise MessageError("malformed")
        payload = payload.encode()
    if len(payload) > MAX_PAYLOAD_BYTES or not payload.isascii():
        raise MessageError("malformed")
    return payload.decode("ascii")


def parse(payload: bytes | str) -> tuple[Message, str]:
    """The message and its hex signature from a payload, checked strictly against the spec.

    Raises `MessageError("malformed")` for anything that is not exactly the eleven lines in order
    with well-formed values (only a measurement may be empty, meaning missing), and
    `MessageError("unknown_device")` for a well-formed payload whose `device_id` is not `main` or
    `reference`. Whether the site is a known one is the Verifier's
    check. Does not check the signature: use `verify`.
    """
    lines = _decode(payload).split("\n")
    names = (*FIELDS, "sig")
    if len(lines) != len(names):
        raise MessageError("malformed")
    text: dict[str, str] = {}
    for name, line in zip(names, lines, strict=True):
        key, sep, value = line.partition("=")
        if key != name or not sep or "=" in value:
            raise MessageError("malformed")
        if not value and name not in DECIMAL_PLACES:
            raise MessageError("malformed")  # only a measurement may be empty (missing)
        text[name] = value

    well_formed = (
        text["v"] == str(VERSION)
        and _NAME.fullmatch(text["site_id"])
        and _NAME.fullmatch(text["device_id"])
        and _BOOT_ID.fullmatch(text["boot_id"])
        and _INTEGER.fullmatch(text["seq"])
        and text["seq"] != "0"
        and _INTEGER.fullmatch(text["ts"])
        and _SIG.fullmatch(text["sig"])
        and all(not text[n] or _DECIMAL[n].fullmatch(text[n]) for n in DECIMAL_PLACES)
        # "a leading - only where the value is negative": -0.000 is not a v1 value
        and not any(text[n].startswith("-") and Decimal(text[n]).is_zero() for n in DECIMAL_PLACES)
    )
    if not well_formed:
        raise MessageError("malformed")
    if text["device_id"] not in DEVICE_IDS:
        raise MessageError("unknown_device")

    message = Message(
        site_id=text["site_id"],
        device_id=text["device_id"],
        boot_id=text["boot_id"],
        seq=int(text["seq"]),
        ts=int(text["ts"]),
        **{name: Decimal(text[name]) if text[name] else None for name in DECIMAL_PLACES},
    )
    return message, text["sig"]


def verify(payload: bytes | str, provider: KeyProvider) -> Message:
    """The message, if `payload` is well formed and signed with `provider`'s key.

    `provider` is the key of the device the caller expects (the Verifier picks it from the topic
    and the publisher, P1.5). Raises `MessageError`: `malformed`, `unknown_device`, `wrong_topic`
    when the payload names another device than `provider`'s, or `bad_signature`. The payload comes
    from the wire, so nothing in it can raise anything else. The HMAC is recomputed over the bytes
    before the last LF and compared with `hmac.compare_digest`.
    """
    message, sig = parse(payload)
    if provider.identity != message.identity:
        raise MessageError("wrong_topic")
    signed = _decode(payload).rpartition("\n")[0].encode()  # exactly the bytes that came in
    if not hmac.compare_digest(provider.mac(signed), bytes.fromhex(sig)):
        raise MessageError("bad_signature")
    return message
