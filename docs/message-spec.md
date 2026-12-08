# Message format (contract C1)

**Owner tasks:** P0.3 drafts it, P1.1 implements and tests it in Python, P0.8 and P1.8 implement it in the ESP32
firmware; it is frozen once P1 is done and P2 starts using it.
**Status:** draft, not started.

Changes after v1 is frozen need a record in `decisions/` and must update this spec, the signing code and its
tests in the same PR.

## Topics

Defined with the ACL policy (contract C16, `broker/acl-policy.md`). One scope per device and site; no wildcard grant
covers both panels.

| Topic | Publisher | Contents |
|---|---|---|
| _TBD_ | device-main of a site | signed main-panel reading |
| _TBD_ | device-reference of a site | signed reference-panel reading |

## Fields

| Field | Type | Unit | Notes |
|---|---|---|---|
| `site_id` | string | | site the device belongs to (`cairo`, `aswan`, `alexandria`); used by federated learning |
| `device_id` | string | | `main` / `reference`, unique within a site |
| `boot_id` | | | changes at every device boot, so a sequence restart after a reboot is not a replay (decision 0010); format: _TBD_ |
| `seq` | int | | strictly increasing per device and boot |
| `ts` | | | timestamp rule: _TBD_ |
| _measurements_ | | | voltage, current, temperature… with units |
| `sig` | hex | | HMAC-SHA256 over the canonical string |

## Canonical string

_Exact field order and encoding used for signing: TBD. `site_id` is part of the signed string._

## Timestamp rule

Window configurable, default 5 s. Tested at 5 s, 30 s and under a clock-shift attack (P3.6, P5.2). The rule must
allow for device clocks that drift: emulated boards run slower than real time (decision 0010). Exact rule: _TBD in
P0.3_.

## Reject reasons (Verifier)

Bad signature · replay · stale timestamp · sequence gap · duplicate · unknown device or site. Mapped to
`INTEGRITY_VIOLATION` or `COMM_FAULT` in the quarantine log (P2.2).

## Test vectors

_At least one known message + key + expected signature, used by every implementation: the Python library (P1.1)
and the ESP32 firmware (P0.8, P1.8). Test-vector keys are placeholders, never real keys._
