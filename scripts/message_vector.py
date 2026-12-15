"""Reference implementation of the message-format v1 test vectors (contract C1).

This is a specification aid, not the production encoder: P1.1 builds the signing library in
``trusttwin.common`` and pins it against these vectors. It uses only the standard library so a
teammate can run it on a fresh clone and the firmware in P0.8 can match the bytes.

The test keys are public placeholders (``SIM-ONLY-NOT-A-REAL-KEY``); no device uses them. Main
and reference panels get different keys, following decision 0003.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
from collections.abc import Mapping

# Field order of the canonical string; see docs/message-spec.md.
FIELDS = (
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

MAIN_TEST_KEY = b"SIM-ONLY-NOT-A-REAL-KEY-main-0001"
REFERENCE_TEST_KEY = b"SIM-ONLY-NOT-A-REAL-KEY-reference-0001"

VECTORS = (
    {
        "name": "main-cairo",
        "key": MAIN_TEST_KEY,
        "fields": {
            "v": "1",
            "site_id": "cairo",
            "device_id": "main",
            "boot_id": "0123456789abcdef",
            "seq": "42",
            "ts": "1700000000000",
            "voltage_v": "13.500",
            "current_a": "4.210",
            "power_w": "56.835",
            "temperature_c": "31.20",
        },
    },
    {
        "name": "reference-cairo",
        "key": REFERENCE_TEST_KEY,
        "fields": {
            "v": "1",
            "site_id": "cairo",
            "device_id": "reference",
            "boot_id": "fedcba9876543210",
            "seq": "7",
            "ts": "1700000000000",
            "voltage_v": "13.500",
            "current_a": "0.503",
            "power_w": "6.791",
            "temperature_c": "34.70",
        },
    },
    {
        # The INA226 did not answer: voltage, current and power are missing and written as empty
        # values (never 0, never the last value), signed like every other field (NFR-SEC-16).
        "name": "main-cairo-missing",
        "key": MAIN_TEST_KEY,
        "fields": {
            "v": "1",
            "site_id": "cairo",
            "device_id": "main",
            "boot_id": "0123456789abcdef",
            "seq": "43",
            "ts": "1700000001000",
            "voltage_v": "",
            "current_a": "",
            "power_w": "",
            "temperature_c": "31.25",
        },
    },
)


def canonical_string(fields: Mapping[str, str]) -> str:
    """Return the exact signed text: fixed field order, LF-separated, no trailing newline."""
    return "\n".join(f"{name}={fields[name]}" for name in FIELDS)


def canonical_bytes(fields: Mapping[str, str]) -> bytes:
    """Return the UTF-8 bytes the HMAC is computed over."""
    return canonical_string(fields).encode("utf-8")


def sign(fields: Mapping[str, str], key: bytes) -> str:
    """Return the lowercase hex HMAC-SHA256 of the canonical bytes."""
    return hmac.new(key, canonical_bytes(fields), hashlib.sha256).hexdigest()


def payload(fields: Mapping[str, str], key: bytes) -> str:
    """Return the full wire payload: canonical string plus the final ``sig=`` line."""
    return f"{canonical_string(fields)}\nsig={sign(fields, key)}"


def vector_report() -> list[dict[str, str]]:
    """Return every vector with its key, canonical string, signature and payload."""
    report = []
    for vector in VECTORS:
        fields = vector["fields"]
        report.append(
            {
                "name": vector["name"],
                "key": vector["key"].decode("ascii"),
                "canonical": canonical_string(fields),
                "sig": sign(fields, vector["key"]),
                "payload": payload(fields, vector["key"]),
            }
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Recompute the message-format v1 test vectors.")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args()
    report = vector_report()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    for item in report:
        print(f"[{item['name']}]")
        print(f"key: {item['key']}")
        print("canonical:")
        print(item["canonical"])
        print(f"sig: {item['sig']}")
        print()


if __name__ == "__main__":
    main()
