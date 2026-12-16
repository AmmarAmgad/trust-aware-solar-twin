# Message format (contract C1)

**Owner tasks:** P0.3 drafts it, P1.1 implements and tests it in Python, P0.8 and P1.8 implement it in the ESP32
firmware; it is frozen once P1 is done and P2 starts using it.
**Status:** draft, v1 content specified 2026-12-13; implemented in Python by P1.1 in
[`trusttwin.common.message`](../src/trusttwin/common/message.py). Changed by the gate P0 review (2026-12-15): a
measurement the sensor could not give is sent as an empty value (see "Missing measurements"), and a reading resent
after a link loss is stored as late instead of rejected (see "Late readings"); vectors 1 and 2 are unchanged.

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
| 7 | `voltage_v` | decimal or empty | volts, exactly 3 fractional digits; empty when missing |
| 8 | `current_a` | decimal or empty | amperes, exactly 3 fractional digits; empty when missing |
| 9 | `power_w` | decimal or empty | watts, exactly 3 fractional digits (the INA226's own reading, physics spec Q12); empty when missing |
| 10 | `temperature_c` | decimal or empty | degrees Celsius, exactly 2 fractional digits; may be negative; empty when missing |
| 11 | `sig` | string | 64 lowercase hex digits, HMAC-SHA256 (not signed) |

The measurement names are the `SensorSample` fields (C3): `voltage_v`, `current_a`, `power_w`, `temperature_c`.
`power_w` is required so the V/I/P check (physics spec §8.4) can run.

The charge-controller state (physics spec Q1) is **not** in v1; see "Known limits".

### Missing measurements

A measurement the sensor could not give (the INA226 did not answer, the DS18B20 returned its error value, or the
`SensorSample` holds NaN or infinity) is sent as an **empty value**: the line is still there, with nothing after the
`=` (`voltage_v=`). The reading keeps its `seq` and is signed like any other, so:

- the gateway learns exactly which sensor failed and when, and a sensor that stops answering is a fault it can
  diagnose rather than a silence it cannot tell from a link drop;
- a missing value is never written as `0`, as the last good value or as any other number (NFR-SEC-16, SR-27), and
  nobody on the wire can fill one in or empty one out without breaking the signature.

Only the four measurements may be empty; an empty `v`, `site_id`, `device_id`, `boot_id`, `seq`, `ts` or `sig` is
`malformed`. The store keeps a missing value as SQL `NULL` (C4). What a missing value means for the twin, CUSUM and
the trust score is theirs to decide (P2.2–P2.4); it is never treated as zero. Vector 3 below is a reading with a
missing INA226.

## Canonical string and bytes

The canonical string is lines 1–10 in the order above, joined by a single LF (`\n`, byte `0x0A`), with **no trailing
newline**. Its UTF-8 encoding is the canonical bytes (v1 is ASCII, so the bytes equal the characters). Line
separators are never CRLF.

Value encoding rules, checked by the Verifier and by every encoder:

- Integer fields (`v`, `seq`, `ts`): `0` or a digit `1`–`9` followed by digits; no leading zeros, no `+`, no sign.
- Decimal fields: at least one digit, a `.`, then exactly the fixed number of fractional digits (`voltage_v`,
  `current_a`, `power_w`: 3; `temperature_c`: 2). No leading zeros except a single `0` before the `.`; no `+`; a
  leading `-` only where the value is negative. Example: `13.500`, `0.503`, `-0.250`, `31.20`. A missing
  measurement is the empty string, and nothing else (no space, `nan` or `-`).
- String fields: `site_id` and `device_id` from their sets; `boot_id` exactly 16 lowercase hex digits.
- No whitespace, `=`, or LF inside a value. Field names are exactly as listed.
- **Rounding a measured value** (a float from the sensor) to its fixed digits, so Python and the firmware write
  the same text: multiply by 10⁹ in double precision and take the nearest integer, halves away from zero (C
  `llround`); then round that integer of nano-units to the field's digits, halves away from zero. A value that
  rounds to zero is written without a minus sign (`-0.0004` → `0.000`). Examples: `4.2105` → `4.211`, `-4.2105` →
  `-4.211`, `-5.125` → `-5.13`. A NaN or infinite value is never written as a number: it is missing (empty). (Added in P1.1; this is what the P0.8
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
| a new `boot_id` | accepted, provided `ts` is fresh (see timestamp rule; a new boot is never late): a legitimate reboot; a first `seq` above 1 reports `seq - 1` missed |
| the first message from a device the store holds no reading of | accepted; nothing reported (history unknown) |

- **Gaps are detected, not rejected.** `seq` rises "by at least 1", and the firmware uses up a `seq` when a publish
  fails, so a lost packet must not get the next good reading thrown away. `sequence_gap` stays in the reason list
  but is **not raised in v1**.
- `ts` freshness is what stops an old boot's payload from being replayed after a reboot; `seq` stops replays within
  a boot.
- The state survives a gateway restart (SR-04): the Verifier keeps it in memory and **reloads it from the store when
  it starts**. A device's current boot and `seq` are those of its reading stored last, and every other boot it has
  readings from is a past boot. So a message held back across a restart is still a `replay`. The store's unique key
  `(site_id, device_id, boot_id, seq)` (C4) also refuses a reading it already holds (`duplicate`).

These meanings were settled with the P1.5 Verifier (15 Dec 2026), which implements them.

## Timestamp rule

`ts` is `Clock.now_ms()`: integer milliseconds since the Unix epoch, UTC. The Verifier accepts a reading only when

```text
now_ms - window_ms <= ts <= now_ms + window_ms
```

with `now_ms` from the gateway's `Clock.now_ms()` and `window_ms` configurable, default **5000 ms** (tested at 5 s,
30 s and under a clock-shift attack in P3.6/P5.2). A `ts` outside the window is rejected as **stale** (too old) or
**future** (too far ahead), except for a late reading (below). A device whose clock drifts beyond the window produces
stale rejections — a communication fault, not a forgery — so devices must sync their clock.

### Late readings

A device keeps the readings it could not send during a link loss and resends them, oldest first, with their original
`seq` and `ts` (FR-DEV-03). Those timestamps are older than the window. A reading older than the window is
**accepted and stored marked `late`** when all of these hold; otherwise it is `stale`:

- its `boot_id` is the device's **current** boot, one the Verifier has already accepted with a fresh `ts`. A boot is
  only ever opened by a fresh reading, so a captured old message cannot start a boot in the past. The current boot is
  reloaded from the store after a gateway restart (see the sequence rule), so a device's buffered readings are
  still late, not lost; a device with nothing in the store has no current boot, and nothing of it can be late;
- it is at most `late_max_ms` old: `now_ms - ts <= late_max_ms`, configurable (`late_max_s` in C14), default
  **15 min** and never less than the window;
- it passes the sequence rule: a higher `seq` than the last accepted one. A resent copy of a reading already stored is
  still `duplicate` or `replay`.

A late reading moves the sequence state like any other and is kept for history, the twin's backfill and the report,
but it is **never used for the current trust state or a decision** (NFR-SEC-08, SR-07): readers of the store filter on
its `late` flag (C4). Readings older than `late_max_ms` are lost, as before, and show as a gap the next accepted
reading reports.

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
| Payload parses, exactly the 11 lines in order, `v=1`, values well-formed (only a measurement may be empty) | `malformed` | `INTEGRITY_VIOLATION` |
| Topic `site_id`/`device_id` equal the payload's and the publisher's identity | `wrong_topic` | `INTEGRITY_VIOLATION` |
| `site_id` and `device_id` are known | `unknown_device` | `INTEGRITY_VIOLATION` |
| HMAC matches under the device's key (`compare_digest`) | `bad_signature` | `INTEGRITY_VIOLATION` |
| `ts` inside the window, or a late reading of the current boot within `late_max_ms` (stored marked `late`) | `stale` / `future` | `COMM_FAULT` |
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
and `P1.1`'s library must reproduce all three signatures. Recompute them on a fresh clone with:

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

### Vector 3 — main panel, Cairo, INA226 missing (same key as vector 1)

The next reading after vector 1, 1 s later, with no answer from the INA226: voltage, current and power are empty.

```text
key: SIM-ONLY-NOT-A-REAL-KEY-main-0001
v=1
site_id=cairo
device_id=main
boot_id=0123456789abcdef
seq=43
ts=1700000001000
voltage_v=
current_a=
power_w=
temperature_c=31.25
sig=c67ddb0b0afcd0299e67f1854cccff22624486f809c035d61f5533d6c059798c
```

## Known limits and open points

- **No encryption in C1.** Confidentiality and device authentication on the wire are P2.1 (mTLS). C1 covers
  integrity and authenticity of the payload via the HMAC.
- **Controller state (physics Q1) is out of v1.** Detecting the battery-full / controller-limited gap needs an
  additive field later; that changes C1 and C4 and needs a decision record. Handed to P1.6/P4.2.
- **Store unique key** includes `boot_id`: `(site_id, device_id, boot_id, seq)`, done in P1.5.
- **Clock sync** is assumed within the window; a bad device clock looks like a comm fault. A device clock that runs
  behind by less than `late_max_ms` makes its readings late rather than stale; P2.2 reports a node whose readings
  are late while its link is up (NFR-SEC-14).
- **Retained messages** on reading topics are decided in P2.1 (recommended: not retained); never on the command topic.
- **Load-relay command:** the topic is reserved; the signed command message is P4.2's (decision 0012).
- **C5 O1/O2:** the label time basis is `ts` (int ms UTC) and the node field is `device_id`; both are applied in
  `labels/README.md` (C5 `draft-2`).
