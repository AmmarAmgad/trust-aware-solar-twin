"""Known-answer tests for message format v1 (contract C1).

These pin the wire format that P1.1 (Python) and P0.8 (ESP32 firmware) must reproduce: the field
order, the canonical bytes, the published HMAC-SHA256 signatures and the topics in C16. The
expected values are also printed in docs/message-spec.md and must stay equal to it.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "message_vector", ROOT / "scripts" / "message_vector.py"
)
mv = importlib.util.module_from_spec(_spec)
sys.modules["message_vector"] = mv
_spec.loader.exec_module(mv)

SPEC = (ROOT / "docs" / "message-spec.md").read_text(encoding="utf-8")
ACL = (ROOT / "broker" / "acl-policy.md").read_text(encoding="utf-8")

MAIN_SIG = "0f92767eaf7b16b5380541d2dec860d40841c2beb566638a552006e2627a9b89"
REFERENCE_SIG = "066258c7899d80dacfb14464ac4a684e76de3dc2bbbbabef67c8493a26e6f39f"

MAIN_CANONICAL = (
    "v=1\n"
    "site_id=cairo\n"
    "device_id=main\n"
    "boot_id=0123456789abcdef\n"
    "seq=42\n"
    "ts=1700000000000\n"
    "voltage_v=13.500\n"
    "current_a=4.210\n"
    "power_w=56.835\n"
    "temperature_c=31.20"
)


def _fields(name: str) -> dict[str, str]:
    for vector in mv.VECTORS:
        if vector["name"] == name:
            return vector["fields"]
    raise AssertionError(f"no vector named {name}")


def _acl_rows() -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in ACL.splitlines():
        line = line.strip()
        if not line.startswith("| `"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        identity = cells[0].strip("`")
        rows[identity] = cells
    return rows


def test_field_order_is_fixed() -> None:
    assert mv.FIELDS == (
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


def test_main_vector_canonical_bytes_and_signature() -> None:
    fields = _fields("main-cairo")
    assert mv.canonical_string(fields) == MAIN_CANONICAL
    assert mv.canonical_bytes(fields) == MAIN_CANONICAL.encode("utf-8")
    assert mv.sign(fields, mv.MAIN_TEST_KEY) == MAIN_SIG


def test_reference_vector_uses_a_different_key() -> None:
    assert mv.sign(_fields("reference-cairo"), mv.REFERENCE_TEST_KEY) == REFERENCE_SIG
    assert REFERENCE_SIG != MAIN_SIG


def test_payload_is_canonical_then_sig_with_no_trailing_newline() -> None:
    text = mv.payload(_fields("main-cairo"), mv.MAIN_TEST_KEY)
    assert not text.endswith("\n")
    canonical, signature = text.rsplit("\n", 1)
    assert canonical == MAIN_CANONICAL
    assert signature == f"sig={MAIN_SIG}"


def test_flipped_canonical_byte_changes_signature() -> None:
    fields = _fields("main-cairo")
    forged = bytearray(mv.canonical_bytes(fields))
    forged[0] ^= 0x01
    forged_sig = hmac.new(mv.MAIN_TEST_KEY, bytes(forged), hashlib.sha256).hexdigest()
    assert forged_sig != MAIN_SIG


def test_wrong_key_changes_signature() -> None:
    assert mv.sign(_fields("main-cairo"), mv.REFERENCE_TEST_KEY) != MAIN_SIG


def test_spec_publishes_every_field_and_the_pinned_signatures() -> None:
    for name in mv.FIELDS:
        assert f"{name}=" in SPEC, f"field {name} missing from docs/message-spec.md"
    assert MAIN_SIG in SPEC
    assert REFERENCE_SIG in SPEC


def test_spec_and_acl_agree_on_the_topic_templates() -> None:
    for panel in ("main", "reference"):
        template = f"twin/v1/{{site_id}}/{panel}/reading"
        assert template in SPEC, f"{template} missing from docs/message-spec.md"
        assert template in ACL, f"{template} missing from broker/acl-policy.md"


def test_devices_publish_only_their_own_panel_topic() -> None:
    rows = _acl_rows()
    for site in ("cairo", "aswan", "alexandria"):
        for panel in ("main", "reference"):
            identity = f"{site}-{panel}"
            assert identity in rows, f"{identity} missing from the ACL matrix"
            publish = rows[identity][1]
            subscribe = rows[identity][2]
            assert f"twin/v1/{site}/{panel}/reading" in publish
            other = "reference" if panel == "main" else "main"
            assert f"/{other}/" not in publish
            assert "command" not in publish, f"{identity} must never publish a command"
            # The one subscribe grant is a main node's own relay-command topic (decision 0012).
            allowed = f"`twin/v1/{site}/main/command`" if panel == "main" else "\u2014"
            assert subscribe == allowed, f"{identity} may subscribe only to {allowed}"


def test_gateway_reads_both_panels_and_never_publishes_a_reading() -> None:
    rows = _acl_rows()
    assert "gateway" in rows
    publish = rows["gateway"][1]
    subscribe = rows["gateway"][2]
    assert "/main/reading" in subscribe
    assert "/reference/reading" in subscribe
    # The gateway does not sign readings; its only publish grants are the relay commands.
    assert "reading" not in publish
    assert all(topic.endswith("/main/command`") for topic in publish.split(", "))


def test_only_the_gateway_publishes_relay_commands() -> None:
    """FR-BRK-04: the command topic is reserved for the gateway (decision 0012)."""
    template = "twin/v1/{site_id}/main/command"
    assert template in SPEC and template in ACL
    rows = _acl_rows()
    publishers = {identity for identity, cells in rows.items() if "/command" in cells[1]}
    assert publishers == {"gateway"}
    for site in ("cairo", "aswan", "alexandria"):
        assert f"twin/v1/{site}/main/command" in rows["gateway"][1]
