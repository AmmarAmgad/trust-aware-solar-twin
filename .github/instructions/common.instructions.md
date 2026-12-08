---
applyTo: "src/trusttwin/common/**"
---

# Shared contracts (`trusttwin.common`): path-specific rules

Narrows `AGENTS.md` hard rules 2, 3, 4 and 7. Everything else in the repo depends on these files, so a change here
is a change to every task that uses them.

## Who owns what

| Contract | Owner tasks |
|---|---|
| C1 Message format v1: fields (incl. `site_id`, `boot_id`), canonical string, HMAC-SHA256 signing, sequence number, timestamp rule | P0.3 (draft) → P1.1 |
| C2 KeyProvider, one key per device identity | P0.7 (signature) → P1.2 |
| C3 Sensor and Clock interfaces | P0.7 → P1.2 |

Every other task **uses** these contracts and does not reshape them. If a change is needed, raise it in the PR or an
issue and tell the owner task's author; once a contract is frozen the change needs a record in `docs/decisions/`.

## Rules

- **Interfaces stay hardware-agnostic.** The ESP32 firmware (emulated, then real in P6) replaces the Python
  devices by sending the same message, so nothing that calls these interfaces changes. No `time.time()`,
  `datetime.now()`, file paths to keys, or hardware imports in an interface.
- **Message format v1** (`docs/message-spec.md`) is the only wire format once frozen. A change needs a record in
  `docs/decisions/`, and updates the spec, the signing code, the firmware in `hardware/` and their tests in the
  same PR.
- **Signing:** compare MACs with `hmac.compare_digest`, never `==`. The canonical string order is fixed by the
  spec; a test pins it with a known-answer vector.
- **Keys:** KeyProvider never returns or logs key bytes in `repr`, `str`, exceptions or log lines. Main and
  reference panels get separate KeyProvider instances and identities; there is no shared or "default" key.
- **Interface changes** update `docs/architecture.md` in the same PR.

## Tests

Every contract has unit tests, including negative ones: wrong key, flipped byte, reordered field, missing field,
old sequence number, stale timestamp.
