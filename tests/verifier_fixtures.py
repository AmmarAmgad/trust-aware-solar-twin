"""Shared test doubles for the Verifier tests (P1.5).

- `FakeKeyProvider`: a C2 KeyProvider over a key it keeps private. P1.2 builds the real one
  (blocked on P0.4); at the end-of-phase join the Verifier tests should also run with P1.2's.
- `FixedClock`: a C3 Clock the test sets by hand; never the wall clock (tests instructions).
- The two P0.3 test vectors, read from `scripts/message_vector.py` (one source for the expected
  bytes), with their `SIM-ONLY-NOT-A-REAL-KEY` placeholder keys.
- `signed`: a fresh message signed with a throwaway key, for everything the vectors don't cover.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import secrets
import sys
from pathlib import Path

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.common.message import Message, sign

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "message_vector", ROOT / "scripts" / "message_vector.py"
)
mv = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("message_vector", mv)
_spec.loader.exec_module(mv)

CAIRO_MAIN = DeviceIdentity("cairo", "main")
CAIRO_REFERENCE = DeviceIdentity("cairo", "reference")
VECTOR_TS = 1_700_000_000_000  # both vectors' `ts`
TOPIC = "twin/v1/{site_id}/{device_id}/reading"  # C16, broker/acl-policy.md
SAMPLE = SensorSample(voltage_v=13.5, current_a=4.21, power_w=56.835, temperature_c=31.2)


class FakeKeyProvider:
    """A C2 KeyProvider over a key held privately."""

    def __init__(self, identity: DeviceIdentity, key: bytes) -> None:
        self._identity = identity
        self.__key = key

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def mac(self, data: bytes) -> bytes:
        return hmac.new(self.__key, data, hashlib.sha256).digest()


class FixedClock:
    """A C3 Clock that says whatever time the test sets."""

    def __init__(self, now_ms: int) -> None:
        self.now = now_ms

    def now_ms(self) -> int:
        return self.now


def topic(identity: DeviceIdentity) -> str:
    return TOPIC.format(site_id=identity.site_id, device_id=identity.device_id)


def vector(name: str) -> dict:
    return next(v for v in mv.VECTORS if v["name"] == name)


def vector_payload(name: str) -> bytes:
    v = vector(name)
    return mv.payload(v["fields"], v["key"]).encode()


def vector_provider(name: str) -> FakeKeyProvider:
    fields = vector(name)["fields"]
    return FakeKeyProvider(
        DeviceIdentity(fields["site_id"], fields["device_id"]), vector(name)["key"]
    )


def throwaway_provider(identity: DeviceIdentity) -> FakeKeyProvider:
    """A provider with a fresh random key: never shared between devices (hard rule 3)."""
    return FakeKeyProvider(identity, secrets.token_bytes(32))


def signed(
    provider: FakeKeyProvider,
    *,
    seq: int = 1,
    ts: int = VECTOR_TS,
    boot_id: str = "0123456789abcdef",
    sample: SensorSample = SAMPLE,
) -> bytes:
    """A valid payload from `provider`'s device."""
    return sign(Message.from_sample(provider.identity, boot_id, seq, ts, sample), provider)
