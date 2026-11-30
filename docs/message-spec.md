# Message format

**Owner:** Seat 1 (Stage 1 drafts it, Stage 2 freezes v1). **Status:** draft, not started.

Changes after v1 is frozen need a decision record in `decisions/` and the Seat 1 holder's review.

## Topics

| Topic | Publisher | Contents |
|---|---|---|
| _TBD_ | device-main | |
| _TBD_ | device-reference | |

## Fields

| Field | Type | Unit | Notes |
|---|---|---|---|
| `device_id` | string | | `main` / `reference` |
| `seq` | int | | strictly increasing per device |
| `ts` | | | timestamp rule: _TBD_ |
| _measurements_ | | | |
| `sig` | hex | | HMAC-SHA256 over the canonical string |

## Canonical string

_Exact field order and encoding used for signing: TBD._

## Timestamp rule

Window configurable, default 5 s (plan R5). Tested at 5 s, 30 s and under a clock-shift attack (Stage 3).

## Reject reasons (Verifier)

Bad signature · replay · stale timestamp · sequence gap · duplicate. Mapped to `INTEGRITY_VIOLATION` or
`COMM_FAULT` in the quarantine log (Stage 2).

## Test vectors

_At least one known message + key + expected signature, used by every implementation (Python now, ESP32 later)._
