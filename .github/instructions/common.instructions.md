---
applyTo: "src/trusttwin/common/**"
---

# Shared contracts (`trusttwin.common`): path-specific rules

Narrows `AGENTS.md` hard rules 2, 3, 4 and 7. Everything else in the repo depends on these files, so a change here
is a change to every seat.

## Who owns what

| Contract | Owner seat |
|---|---|
| Message format, canonical string, HMAC-SHA256 signing, sequence number, timestamp rule | 1 |
| Sensor and Clock interfaces | 3 |
| KeyProvider interface, one key per device identity | 7 |

A task in another seat **uses** these contracts and does not reshape them. If a change is needed, raise it with the
owning seat (issue or PR comment) and get that seat's review.

## Rules

- **Interfaces stay hardware-agnostic.** Stage 5 swaps simulated sensors, clocks and keys for ESP32 drivers and
  eFuse keys without changing callers. No `time.time()`, `datetime.now()`, file paths to keys, or hardware
  imports in an interface.
- **Message format v1** (`docs/message-spec.md`) is the only wire format once frozen in Stage 2. A change needs a
  record in `docs/decisions/` and seat 1's review, and updates the spec, the signing code and its tests in the
  same PR.
- **Signing:** compare MACs with `hmac.compare_digest`, never `==`. The canonical string order is fixed by the
  spec; a test pins it with a known-answer vector.
- **Keys:** KeyProvider never returns or logs key bytes in `repr`, `str`, exceptions or log lines. Main and
  reference panels get separate KeyProvider instances and identities; there is no shared or "default" key.
- **Interface changes** update `docs/architecture.md` in the same PR.

## Tests

Every contract has unit tests, including negative ones: wrong key, flipped byte, reordered field, missing field,
old sequence number, stale timestamp.
