"""Message format v1 in Python: encode, parse, sign, verify (contract C1, P1.1).

Known-answer tests pin the library to P0.3's three vectors (taken from scripts/message_vector.py,
which test_message_spec_vector.py pins to docs/message-spec.md), so there is one source for the
expected bytes. The negative tests cover the task's "done when" (wrong key, flipped byte, reordered
field) and every value-encoding rule in the spec. The rounding table is the firmware's own
(hardware/firmware/test/test_signing.cpp), so Python and the ESP32 sign the same bytes.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import secrets
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.common import message as m
from trusttwin.common.message import Message, MessageError, parse, sign, verify

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "message_vector", ROOT / "scripts" / "message_vector.py"
)
mv = importlib.util.module_from_spec(_spec)
sys.modules["message_vector"] = mv
_spec.loader.exec_module(mv)

CAIRO_MAIN = DeviceIdentity("cairo", "main")
CAIRO_REFERENCE = DeviceIdentity("cairo", "reference")


class FakeKeyProvider:
    """A C2 KeyProvider over a key held privately (P1.2 builds the real one)."""

    def __init__(self, identity: DeviceIdentity, key: bytes) -> None:
        self._identity = identity
        self.__key = key

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def mac(self, data: bytes) -> bytes:
        return hmac.new(self.__key, data, hashlib.sha256).digest()


def _vector(name: str) -> dict:
    return next(v for v in mv.VECTORS if v["name"] == name)


def _vector_message(name: str) -> Message:
    fields = _vector(name)["fields"]
    return Message(
        site_id=fields["site_id"],
        device_id=fields["device_id"],
        boot_id=fields["boot_id"],
        seq=int(fields["seq"]),
        ts=int(fields["ts"]),
        **{n: Decimal(fields[n]) if fields[n] else None for n in m.DECIMAL_PLACES},
    )


def _vector_provider(name: str) -> FakeKeyProvider:
    vector = _vector(name)
    identity = DeviceIdentity(vector["fields"]["site_id"], vector["fields"]["device_id"])
    return FakeKeyProvider(identity, vector["key"])


MAIN_PAYLOAD = mv.payload(_vector("main-cairo")["fields"], mv.MAIN_TEST_KEY)
MAIN_PROVIDER = _vector_provider("main-cairo")


def _reject(payload: bytes | str, provider: FakeKeyProvider = MAIN_PROVIDER) -> str:
    with pytest.raises(MessageError) as caught:
        verify(payload, provider)
    return caught.value.reason


# --- known answers -------------------------------------------------------------------------------


def test_field_order_matches_the_spec_reference() -> None:
    assert m.FIELDS == mv.FIELDS


@pytest.mark.parametrize("name", ["main-cairo", "reference-cairo"])
def test_spec_vectors_are_reproduced_byte_for_byte(name: str) -> None:
    vector = _vector(name)
    message = _vector_message(name)
    assert m.canonical_bytes(message) == mv.canonical_bytes(vector["fields"])
    payload = sign(message, _vector_provider(name))
    assert payload == mv.payload(vector["fields"], vector["key"]).encode()
    assert payload.endswith(b"\nsig=" + mv.sign(vector["fields"], vector["key"]).encode())


@pytest.mark.parametrize("name", ["main-cairo", "reference-cairo"])
def test_spec_vectors_verify_and_parse_back_to_the_same_message(name: str) -> None:
    vector = _vector(name)
    payload = mv.payload(vector["fields"], vector["key"])
    assert verify(payload, _vector_provider(name)) == _vector_message(name)
    assert verify(payload.encode(), _vector_provider(name)) == _vector_message(name)
    message, sig = parse(payload)
    assert sig == mv.sign(vector["fields"], vector["key"])
    assert message.values() == vector["fields"]


# --- the task's "done when" rejects --------------------------------------------------------------


def test_wrong_key_is_rejected() -> None:
    impostor = FakeKeyProvider(CAIRO_MAIN, secrets.token_bytes(32))
    assert _reject(MAIN_PAYLOAD, impostor) == "bad_signature"


def test_the_other_panels_key_is_rejected() -> None:
    # decision 0003: the reference key never verifies a main reading, even for the same site
    reference_key_as_main = FakeKeyProvider(CAIRO_MAIN, mv.REFERENCE_TEST_KEY)
    assert _reject(MAIN_PAYLOAD, reference_key_as_main) == "bad_signature"


@pytest.mark.parametrize("index", range(len(MAIN_PAYLOAD)))
def test_any_flipped_byte_is_rejected(index: int) -> None:
    raw = bytearray(MAIN_PAYLOAD.encode())
    raw[index] ^= 0x01
    assert _reject(bytes(raw)) in {"malformed", "unknown_device", "wrong_topic", "bad_signature"}


@pytest.mark.parametrize("first", range(len(m.FIELDS)))
def test_a_reordered_field_is_rejected(first: int) -> None:
    lines = MAIN_PAYLOAD.split("\n")
    lines[first], lines[first + 1] = lines[first + 1], lines[first]
    assert _reject("\n".join(lines)) == "malformed"


def test_a_changed_value_with_a_valid_format_is_a_bad_signature() -> None:
    tampered = MAIN_PAYLOAD.replace("voltage_v=13.500", "voltage_v=13.501")
    assert _reject(tampered) == "bad_signature"


def test_signature_is_compared_in_constant_time(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    real = hmac.compare_digest

    def spy(a: bytes, b: bytes) -> bool:
        calls.append((a, b))
        return real(a, b)

    monkeypatch.setattr(m.hmac, "compare_digest", spy)
    verify(MAIN_PAYLOAD, MAIN_PROVIDER)
    assert len(calls) == 1


# --- strict parsing: every value-encoding rule ---------------------------------------------------


def _swap(old: str, new: str) -> str:
    assert old in MAIN_PAYLOAD
    return MAIN_PAYLOAD.replace(old, new, 1)


MALFORMED = {
    "empty": "",
    "missing field": _swap("power_w=56.835\n", ""),
    "missing sig": MAIN_PAYLOAD.rpartition("\n")[0],
    "extra line": MAIN_PAYLOAD + "\nextra=1",
    "duplicated field": _swap("seq=42\n", "seq=42\nseq=42\n"),
    "trailing LF": MAIN_PAYLOAD + "\n",
    "leading LF": "\n" + MAIN_PAYLOAD,
    "CRLF": MAIN_PAYLOAD.replace("\n", "\r\n"),
    "wrong field name": _swap("seq=", "Seq="),
    "space around =": _swap("seq=42", "seq = 42"),
    "empty value": _swap("seq=42", "seq="),
    "= in value": _swap("seq=42", "seq=4=2"),
    "version 2": _swap("v=1\n", "v=2\n"),
    "version 01": _swap("v=1\n", "v=01\n"),
    "uppercase site": _swap("site_id=cairo", "site_id=Cairo"),
    "boot_id uppercase": _swap("0123456789abcdef", "0123456789ABCDEF"),
    "boot_id short": _swap("0123456789abcdef", "0123456789abcde"),
    "seq leading zero": _swap("seq=42", "seq=042"),
    "seq plus": _swap("seq=42", "seq=+42"),
    "seq zero": _swap("seq=42", "seq=0"),
    "seq negative": _swap("seq=42", "seq=-42"),
    "ts decimal": _swap("ts=1700000000000", "ts=1700000000000.0"),
    "too few decimals": _swap("voltage_v=13.500", "voltage_v=13.50"),
    "too many decimals": _swap("voltage_v=13.500", "voltage_v=13.5000"),
    "same number other text": _swap("temperature_c=31.20", "temperature_c=31.2"),
    "decimal leading zero": _swap("voltage_v=13.500", "voltage_v=013.500"),
    "decimal plus": _swap("voltage_v=13.500", "voltage_v=+13.500"),
    "no integer part": _swap("current_a=4.210", "current_a=.210"),
    "no fraction": _swap("current_a=4.210", "current_a=4."),
    "negative zero": _swap("current_a=4.210", "current_a=-0.000"),
    "exponent": _swap("current_a=4.210", "current_a=4.21e0"),
    "sig uppercase": MAIN_PAYLOAD[:-64] + MAIN_PAYLOAD[-64:].upper(),
    "sig short": MAIN_PAYLOAD[:-2],
    "non-ascii": _swap("site_id=cairo", "site_id=caïro"),
    "oversized": MAIN_PAYLOAD + "0" * m.MAX_PAYLOAD_BYTES,
}


@pytest.mark.parametrize("payload", list(MALFORMED.values()), ids=list(MALFORMED))
def test_malformed_payload_is_rejected(payload: str) -> None:
    assert _reject(payload) == "malformed"
    with pytest.raises(MessageError):
        parse(payload)


def test_invalid_utf8_is_malformed_and_hides_the_decode_error() -> None:
    with pytest.raises(MessageError) as caught:
        parse(MAIN_PAYLOAD.encode().replace(b"cairo", b"c\xffiro"))
    assert caught.value.reason == "malformed"
    assert caught.value.__context__ is None and caught.value.__cause__ is None


def test_a_negative_value_keeps_its_sign() -> None:
    fields = dict(_vector("main-cairo")["fields"], current_a="-0.250", temperature_c="-5.13")
    message = verify(mv.payload(fields, mv.MAIN_TEST_KEY), MAIN_PROVIDER)
    assert message.current_a == Decimal("-0.250")
    assert message.values()["temperature_c"] == "-5.13"


def test_an_unknown_device_is_rejected_as_unknown_device() -> None:
    fields = dict(_vector("main-cairo")["fields"], device_id="attacker")
    assert _reject(mv.payload(fields, mv.MAIN_TEST_KEY)) == "unknown_device"


def test_a_malformed_field_wins_over_an_unknown_device() -> None:
    fields = dict(_vector("main-cairo")["fields"], device_id="attacker", seq="0")
    assert _reject(mv.payload(fields, mv.MAIN_TEST_KEY)) == "malformed"


# --- rounding: the firmware's own table ---------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "places", "text"),
    [
        (16842 * 0.00025, 3, "4.211"),  # 4.2105 rounds up
        (-16842 * 0.00025, 3, "-4.211"),  # away from zero
        (4.2104999, 3, "4.210"),  # just below a half rounds down
        (0.0005, 3, "0.001"),
        (-5.125, 2, "-5.13"),
        (-0.0004, 3, "0.000"),  # rounds to zero: no minus sign
        (-0.25, 3, "-0.250"),
        (13.5, 3, "13.500"),
        (31.2, 2, "31.20"),
        (0.0, 3, "0.000"),
        (-0.0, 2, "0.00"),
    ],
)
def test_rounding_matches_the_firmware(value: float, places: int, text: str) -> None:
    assert m._format_decimal(m.fixed_decimal(value, places)) == text


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), 1e10])
def test_a_reading_that_cannot_be_encoded_is_a_caller_error(bad: float) -> None:
    with pytest.raises(ValueError):
        m.fixed_decimal(bad, 3)


# --- building, signing and the round trip --------------------------------------------------------


def _sample(**changes: float) -> SensorSample:
    values = {
        "voltage_v": 13.5,
        "current_a": 4.2105,
        "power_w": 56.8350001,
        "temperature_c": -0.004,
    }
    return SensorSample(**(values | changes))


@pytest.mark.parametrize("identity", [CAIRO_MAIN, CAIRO_REFERENCE])
def test_from_sample_sign_verify_round_trip(identity: DeviceIdentity) -> None:
    provider = FakeKeyProvider(identity, secrets.token_bytes(32))
    message = Message.from_sample(identity, m.new_boot_id(), 1, 1_700_000_000_000, _sample())
    assert message.values()["current_a"] == "4.211"
    assert message.values()["power_w"] == "56.835"
    assert message.values()["temperature_c"] == "0.00"
    assert verify(sign(message, provider), provider) == message


def test_main_and_reference_never_sign_for_each_other() -> None:
    reference = FakeKeyProvider(CAIRO_REFERENCE, secrets.token_bytes(32))
    message = _vector_message("main-cairo")
    with pytest.raises(ValueError):
        sign(message, reference)  # a caller bug
    assert _reject(MAIN_PAYLOAD, reference) == "wrong_topic"  # wire data: a reject, never a crash


def test_a_payload_naming_another_site_is_wrong_topic() -> None:
    fields = dict(_vector("main-cairo")["fields"], site_id="aswan")
    assert _reject(mv.payload(fields, mv.MAIN_TEST_KEY)) == "wrong_topic"


def test_new_boot_id_is_16_lowercase_hex_and_random() -> None:
    ids = {m.new_boot_id() for _ in range(32)}
    assert len(ids) == 32
    assert all(len(b) == 16 and b == b.lower() and int(b, 16) >= 0 for b in ids)


@pytest.mark.parametrize(
    "changes",
    [
        {"boot_id": "XYZ"},
        {"seq": 0},
        {"seq": True},
        {"ts": -1},
        {"ts": 1.5},
        {"device_id": "other"},
        {"site_id": "Cairo"},
        {"voltage_v": Decimal("13.5")},
        {"voltage_v": 13.5},
        {"voltage_v": Decimal("NaN")},
    ],
)
def test_an_invalid_message_cannot_be_built(changes: dict) -> None:
    fields = {
        "site_id": "cairo",
        "device_id": "main",
        "boot_id": "0123456789abcdef",
        "seq": 1,
        "ts": 0,
        "voltage_v": Decimal("13.500"),
        "current_a": Decimal("4.210"),
        "power_w": Decimal("56.835"),
        "temperature_c": Decimal("31.20"),
    }
    with pytest.raises(ValueError):
        Message(**(fields | changes))


# --- the error carries a reason, nothing else ---------------------------------------------------


def test_message_error_carries_only_the_reason() -> None:
    with pytest.raises(MessageError) as caught:
        verify(MAIN_PAYLOAD.replace("13.500", "13.501"), MAIN_PROVIDER)
    error = caught.value
    assert error.reason == "bad_signature"
    assert error.args == ("bad_signature",)
    assert str(error) == "bad_signature"


def test_message_error_reasons_are_the_spec_table() -> None:
    spec = (ROOT / "docs" / "message-spec.md").read_text(encoding="utf-8")
    for reason in m.REJECT_REASONS:
        assert f"`{reason}`" in spec
    with pytest.raises(ValueError):
        MessageError("nope")  # type: ignore[arg-type]


# --- a missing measurement: an empty value, signed (C1, NFR-SEC-16) ------------------------------


MISSING_PAYLOAD = mv.payload(_vector("main-cairo-missing")["fields"], mv.MAIN_TEST_KEY)


def test_missing_vector_signs_to_the_spec_signature() -> None:
    message = _vector_message("main-cairo-missing")
    assert message.missing == ("voltage_v", "current_a", "power_w")
    assert sign(message, MAIN_PROVIDER).decode() == MISSING_PAYLOAD
    assert "\nvoltage_v=\ncurrent_a=\npower_w=\n" in MISSING_PAYLOAD


@pytest.mark.parametrize("gone", [float("nan"), float("inf"), float("-inf")])
def test_a_value_the_sensor_could_not_give_is_sent_as_missing(gone: float) -> None:
    sample = SensorSample(voltage_v=gone, current_a=gone, power_w=gone, temperature_c=31.25)
    message = Message.from_sample(CAIRO_MAIN, "0123456789abcdef", 43, 1_700_000_001_000, sample)
    assert message == _vector_message("main-cairo-missing")


def test_missing_values_survive_the_round_trip() -> None:
    message = verify(MISSING_PAYLOAD, MAIN_PROVIDER)
    assert message.voltage_v is None and message.current_a is None and message.power_w is None
    assert message.temperature_c == Decimal("31.25")
    assert message.values()["voltage_v"] == ""
    assert _vector_message("main-cairo").missing == ()


def test_a_missing_value_cannot_be_filled_in_without_the_key() -> None:
    """Writing a number where the sensor sent none, or the reverse, breaks the signature."""
    filled = MISSING_PAYLOAD.replace("voltage_v=\n", "voltage_v=13.500\n", 1)
    assert _reject(filled) == "bad_signature"
    emptied = MAIN_PAYLOAD.replace("temperature_c=31.20", "temperature_c=", 1)
    assert _reject(emptied) == "bad_signature"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("seq=42", "seq="),
        ("ts=1700000000000", "ts="),
        ("site_id=cairo", "site_id="),
        ("boot_id=0123456789abcdef", "boot_id="),
        ("voltage_v=13.500", "voltage_v= "),
        ("voltage_v=13.500", "voltage_v=-"),
        ("voltage_v=13.500", "voltage_v=nan"),
    ],
)
def test_only_a_measurement_may_be_empty_and_empty_means_empty(old: str, new: str) -> None:
    assert _reject(_swap(old, new)) == "malformed"
