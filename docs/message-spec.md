# Message format (contract C1)

**Owner tasks:** P0.3 drafts it, P1.1 implements and tests it in Python, P0.8 and P1.8 implement it in the ESP32
firmware; it is frozen once P1 is done and P2 starts using it.
**Status:** draft, v1 content specified 2026-12-13; implemented in Python by P1.1 in
[`trusttwin.common.message`](../src/trusttwin/common/message.py).

Changes after v1 is frozen need a record in [`decisions/`](decisions/README.md) and must update this spec, the
signing code, the firmware and their tests in the same PR. The test vectors below are the known-answer check every
implementation must reproduce.

## Wire format at a glance

One reading is a UTF-8 payload of `name=value` lines in a fixed order, ending with a `sig=<hex>` line:

```text
v=1
site_id=cairo
device_id=main
boot_id=0123456789abcdef
seq=42
ts=1700000000000
voltage_v=13.500
current_a=4.210
power_w=56.835
temperature_c=31.20
sig=0f92767eaf7b16b5380541d2dec860d40841c2beb566638a552006e2627a9b89
```

The payload is deliberately line-oriented and integer/decimal rather than JSON: no floating-point formatting or
key-order differences between Python and C, so the ESP32 firmware reproduces the bytes exactly. Nothing is
encrypted here; transport security is P2.1 (mTLS).

## Topics

Topics belong to contract C16, [`broker/acl-policy.md`](../broker/acl-policy.md). One scope per site and panel; no
device may publish or subscribe across the main and reference panels.

| Purpose | Topic | Publisher | Subscriber |
|---|---|---|---|
| Main-panel reading | `twin/v1/{site_id}/main/reading` | `device-main` of that site | gateway |
| Reference-panel reading | `twin/v1/{site_id}/reference/reading` | `device-reference` of that site | gateway |
| Load-relay command (reserved) | `twin/v1/{site_id}/main/command` | gateway only | `device-main` of that site |

`{site_id}` is one of `cairo`, `aswan`, `alexandria`. The topic's `site_id` and `device_id` must match the payload's
values and the publisher's identity; a mismatch is rejected. Until the broker has TLS (P2.1) the gateway cannot
know the publisher, so only the topic is checked; from P2.1 the publisher's certificate identity is checked too, and a
reject counts against a node only if it came over that node's own connection (NFR-SEC-17).

The command topic is **reserved** for the load relay ([decision 0012](decisions/0012-load-relay-on-the-main-node.md)):
only the gateway publishes it, only the site's main node subscribes, and nothing is retained on it. The signed
command message is not part of v1; P4.2 defines it (a new message type needs its own record, and the gateway signs
with its own key, never a device's).

## Fields

Fixed order, one per line, `name=value`, no spaces. The first ten lines are the canonical string; `sig` is last and
is not signed.

| # | Field | Type | Notes |
|---|---|---|---|
| 1 | `v` | integer | format version; `1` for this spec |
| 2 | `site_id` | string | `cairo` / `aswan` / `alexandria`; used by federated learning |
| 3 | `device_id` | string | `main` / `reference`, unique within a site |
| 4 | `boot_id` | string | 16 lowercase hex digits, random per boot (see sequence rule) |
| 5 | `seq` | integer | strictly increasing within a boot, starts at 1 |
| 6 | `ts` | integer | milliseconds since the Unix epoch, UTC (`Clock.now_ms()`) |
| 7 | `voltage_v` | decimal | volts, exactly 3 fractional digits |
| 8 | `current_a` | decimal | amperes, exactly 3 fractional digits |
| 9 | `power_w` | decimal | watts, exactly 3 fractional digits (the INA226's own reading, physics spec Q12) |
| 10 | `temperature_c` | decimal | degrees Celsius, exactly 2 fractional digits; may be negative |
| 11 | `sig` | string | 64 lowercase hex digits, HMAC-SHA256 (not signed) |

The measurement names are the `SensorSample` fields (C3): `voltage_v`, `current_a`, `power_w`, `temperature_c`.
`power_w` is required so the V/I/P check (physics spec §8.4) can run.

The charge-controller state (physics spec Q1) is **not** in v1; see "Known limits".

## Canonical string and bytes

The canonical string is lines 1–10 in the order above, joined by a single LF (`\n`, byte `0x0A`), with **no trailing
newline**. Its UTF-8 encoding is the canonical bytes (v1 is ASCII, so the bytes equal the characters). Line
separators are never CRLF.

Value encoding rules, checked by the Verifier and by every encoder:

- Integer fields (`v`, `seq`, `ts`): `0` or a digit `1`–`9` followed by digits; no leading zeros, no `+`, no sign.
- Decimal fields: at least one digit, a `.`, then exactly the fixed number of fractional digits (`voltage_v`,
  `current_a`, `power_w`: 3; `temperature_c`: 2). No leading zeros except a single `0` before the `.`; no `+`; a
  leading `-` only where the value is negative. Example: `13.500`, `0.503`, `-0.250`, `31.20`.
- String fields: `site_id` and `device_id` from their sets; `boot_id` exactly 16 lowercase hex digits.
- No whitespace, `=`, or LF inside a value. Field names are exactly as listed.
- **Rounding a measured value** (a float from the sensor) to its fixed digits, so Python and the firmware write
  the same text: multiply by 10⁹ in double precision and take the nearest integer, halves away from zero (C
  `llround`); then round that integer of nano-units to the field's digits, halves away from zero. A value that
  rounds to zero is written without a minus sign (`-0.0004` → `0.000`). Examples: `4.2105` → `4.211`, `-4.2105` →
  `-4.211`, `-5.125` → `-5.13`. A NaN or infinite value is never encoded. (Added in P1.1; this is what the P0.8
  firmware already does.)
- A payload longer than **512 bytes** is rejected as `malformed` before it is parsed (a real one is about 220).

## Signature

The signature is HMAC-SHA256 over the canonical bytes, keyed with the device's key bytes from the KeyProvider
(C2): `KeyProvider.mac(canonical_bytes)` is already defined to be HMAC-SHA256. The result is 32 bytes, written as
64 lowercase hex digits.

The published payload is the canonical string, a single LF, then `sig=<hex>`. The Verifier splits the last line off,
recomputes the HMAC over the preceding bytes and compares with `hmac.compare_digest` — never `==` (timing). Main and
reference panels use different keys (decision 0003); a key never crosses between them.

## Sequence rule (restart-safe)

The store must never confuse a reading from a new boot with a replayed old one, so the sequence is scoped to a boot:

- Each boot draws a fresh random 64-bit `boot_id`. `seq` starts at `1` and increases by at least 1 per reading.
- The Verifier keeps, per `(site_id, device_id)`, the `boot_id` and `seq` of the last message it **stored** (a
  rejected message never moves this state, so a forged message with a huge `seq` cannot lock the real device out):

| Message | Result |
|---|---|
| same `boot_id`, higher `seq` | accepted; any skipped numbers are reported as missed readings |
| same `boot_id`, equal `seq` | **`duplicate`** |
| same `boot_id`, lower `seq` | **`replay`** |
| a `boot_id` seen before that is not the current one | **`replay`** |
| a new `boot_id` | accepted, provided `ts` is fresh (see timestamp rule): a legitimate reboot; a first `seq` above 1 reports `seq - 1` missed |
| the first message from a device since the gateway started | accepted; nothing reported (history unknown) |

- **Gaps are detected, not rejected.** `seq` rises "by at least 1", and the firmware uses up a `seq` when a publish
  fails, so a lost packet must not get the next good reading thrown away. `sequence_gap` stays in the reason list
  but is **not raised in v1**.
- `ts` freshness is what stops an old boot's payload from being replayed after a reboot; `seq` stops replays within
  a boot.
- The state is in memory. After a gateway restart, a reading already in the store is refused by the store's unique
  key `(site_id, device_id, boot_id, seq)` (C4) and quarantined as `duplicate`.

These meanings were settled with the P1.5 Verifier (15 Dec 2026), which implements them.

## Timestamp rule

`ts` is `Clock.now_ms()`: integer milliseconds since the Unix epoch, UTC. The Verifier accepts a reading only when

```text
now_ms - window_ms <= ts <= now_ms + window_ms
```

with `now_ms` from the gateway's `Clock.now_ms()` and `window_ms` configurable, default **5000 ms** (tested at 5 s,
30 s and under a clock-shift attack in P3.6/P5.2). A `ts` outside the window is rejected as **stale** (too old) or
**future** (too far ahead). A device whose clock drifts beyond the window produces stale rejections — a communication
fault, not a forgery — so devices must sync their clock.

Where each clock gets its time (NFR-SEC-14, SR-25):

| Clock | Source |
|---|---|
| Python devices | the `Clock` they are given (C3): `SteppedClock` on the simulated clock, or `SystemClock` |
| Firmware, emulated | the simulator's own time server set from the run's config (`epoch_s`) in esp32sim; Wokwi's time server in Wokwi (`hardware/README.md`) |
| Firmware, real boards (P6) | NTP from the gateway laptop's network |
| Gateway | `SystemClock`, or the run's `SteppedClock` in experiments |

A clock jump above a set limit is logged (NFR-SEC-14), and an honest device that keeps restarting (many new
`boot_id`s in a short time) is reported as a communication fault (NFR-SEC-15); both are the Verifier's work in P2.2.

## Verifier checks and reject reasons

In order; the first failure wins. The quarantine cause mapping is provisional for P2.2/C4.

| Check | Reject reason | Cause |
|---|---|---|
| Payload parses, exactly the 11 lines in order, `v=1`, values well-formed | `malformed` | `INTEGRITY_VIOLATION` |
| Topic `site_id`/`device_id` equal the payload's and the publisher's identity | `wrong_topic` | `INTEGRITY_VIOLATION` |
| `site_id` and `device_id` are known | `unknown_device` | `INTEGRITY_VIOLATION` |
| HMAC matches under the device's key (`compare_digest`) | `bad_signature` | `INTEGRITY_VIOLATION` |
| `ts` inside the window | `stale` / `future` | `COMM_FAULT` |
| `seq`/`boot_id` accepted by the sequence rule | `replay` / `duplicate` (`sequence_gap` not raised in v1) | `COMM_FAULT` |

`trusttwin.common.message.verify` (P1.1) runs the stateless checks and raises `MessageError` with the reason
code only: `malformed`, `unknown_device` (a `device_id` other than `main`/`reference`), `wrong_topic` (the payload
names another device than the key the caller chose) and `bad_signature`. Whether a well-formed `site_id` is a known
site, the topic and publisher checks, the timestamp window and the sequence rule are the Verifier's (P1.5).

A rejected payload is written to quarantine with the payload's SHA-256 only, never stored in `readings` (hard rule 9
and C4).

## One reading, end to end

```mermaid
sequenceDiagram
    participant S as Sensor
    participant D as Device (main or reference)
    participant B as MQTT broker
    participant V as Gateway Verifier
    participant T as Store
    D->>S: read voltage, current, power, temperature
    S-->>D: SensorSample
    D->>D: ts = Clock.now_ms()
    D->>D: build canonical string (fixed order)
    D->>D: sig = HMAC-SHA256(key, canonical bytes)
    D->>B: PUBLISH twin/v1/site/device/reading
    B-->>V: deliver payload
    V->>V: parse fields, check v=1 and topic matches identity
    V->>V: recompute HMAC, hmac.compare_digest
    V->>V: check ts window and seq/boot replay
    alt every check passes
        V->>T: store accepted reading
    else any check fails
        V->>T: write quarantine (payload SHA-256 only)
    end
```

## Test vectors

Placeholder keys only (`SIM-ONLY-NOT-A-REAL-KEY`); they are public and are never used on a device. `P0.8`'s firmware
and `P1.1`'s library must reproduce these signatures. Recompute them on a fresh clone with:

```bash
uv run python scripts/message_vector.py          # human-readable
uv run python scripts/message_vector.py --json   # machine-readable
```

### Vector 1 — main panel, Cairo

```text
key: SIM-ONLY-NOT-A-REAL-KEY-main-0001
v=1
site_id=cairo
device_id=main
boot_id=0123456789abcdef
seq=42
ts=1700000000000
voltage_v=13.500
current_a=4.210
power_w=56.835
temperature_c=31.20
sig=0f92767eaf7b16b5380541d2dec860d40841c2beb566638a552006e2627a9b89
```

### Vector 2 — reference panel, Cairo (different key, decision 0003)

```text
key: SIM-ONLY-NOT-A-REAL-KEY-reference-0001
v=1
site_id=cairo
device_id=reference
boot_id=fedcba9876543210
seq=7
ts=1700000000000
voltage_v=13.500
current_a=0.503
power_w=6.791
temperature_c=34.70
sig=066258c7899d80dacfb14464ac4a684e76de3dc2bbbbabef67c8493a26e6f39f
```

## Known limits and open points

- **No encryption in C1.** Confidentiality and device authentication on the wire are P2.1 (mTLS). C1 covers
  integrity and authenticity of the payload via the HMAC.
- **Controller state (physics Q1) is out of v1.** Detecting the battery-full / controller-limited gap needs an
  additive field later; that changes C1 and C4 and needs a decision record. Handed to P1.6/P4.2.
- **Store unique key** includes `boot_id`: `(site_id, device_id, boot_id, seq)`, done in P1.5.
- **Clock sync** is assumed within the window; a bad device clock looks like a comm fault.
- **Retained messages** on reading topics are decided in P2.1 (recommended: not retained); never on the command topic.
- **Load-relay command:** the topic is reserved; the signed command message is P4.2's (decision 0012).
- **C5 O1/O2:** the label time basis is `ts` (int ms UTC) and the node field is `device_id`; both are applied in
  `labels/README.md` (C5 `draft-2`).
