# Reading store schema (contract C4)

Task P0.7. Version 4, 15 Dec 2026 (version 1: 12 Dec 2026). Status: **draft**. Handoff: [`../handoff/P0/P0.7.md`](../handoff/P0/P0.7.md).

The reading store is one SQLite file on the gateway laptop ([architecture](../architecture.md)). The gateway writes
it; the API, the federated clients and the experiment runner read it; the API also records human approvals in it.
The schema is [`src/trusttwin/store/schema.sql`](../../src/trusttwin/store/schema.sql), created by
`trusttwin.store.create_schema()` and checked by [`tests/test_store_schema.py`](../../tests/test_store_schema.py).
P1.5 adds the code that writes and reads it.

## Rules for every table

- **Times are integer milliseconds since the Unix epoch, UTC**, named `*_ms`: the same value `Clock.now_ms()`
  returns (C3). No time zones, no floats, no text dates.
- **Tables are `STRICT`**: a value of the wrong type is refused, not converted.
- **Foreign keys are on.** Always open the store with `trusttwin.store.connect()`; SQLite turns them off for every
  new connection otherwise.
- **Only the account that runs the system can write the file** (threat model SR-73, NFR-SEC-32). `connect()`
  creates the file owner-only before SQLite opens it, and tightens a file that already exists: mode 0600 on
  POSIX (SQLite gives its journal the same mode); on Windows a protected access list whose one entry gives the
  file's owner full control (SDDL `D:P(A;;FA;;;OW)`), read back to check it took. `connect()` fails rather than
  open a file it cannot make owner-only ([`files.py`](../../src/trusttwin/store/files.py),
  [`tests/test_store_file_permissions.py`](../../tests/test_store_file_permissions.py)). Limits: an administrator
  (root) can always take the file over; on Windows the journal written during a transaction gets the folder's
  access list, so keep the store in a folder only this account can write (the default under the user's profile,
  for example `data/` in a clone there).
- **The schema enforces the safety rules itself**, so a bug in one task's code cannot store a row that breaks a hard
  rule. Each rule has a test.
- **Version** in `PRAGMA user_version` (now 4). Code refuses a store from a newer schema, and one from an older
  schema too: while the schema is a draft there is no migration, so an old development store is deleted and created
  again. A change to a column bumps the version and updates this document and the tests in the same PR.
- **Version 2** (gate P0 review, 15 Dec 2026): the measurement columns of `readings` may be `NULL`, which means the
  sensor could not give that value (C1 "Missing measurements"). Version 1 had them `NOT NULL`.
- **Version 3** (gate P0 review, 15 Dec 2026): `readings.late`, 1 for a reading resent after a link loss and older than
  the timestamp window (C1 "Late readings").
- **Version 4** (gate P0 review, 15 Dec 2026, threat model D-04, SR-58): the approval rules below are triggers, so
  they hold for anyone who can write the file and for an API with a bug. The same version makes `response_actions`
  and `decisions` an audit trail (never changed or deleted) and keeps at least one active admin in `users`
  ([`tests/test_store_audit.py`](../../tests/test_store_audit.py)).

## Tables

| Table | One row is | Written by | Read by | Rules the schema enforces |
|---|---|---|---|---|
| `devices` | a device identity (site, `main` or `reference`) | setup (P1.5) | everyone | `device_id` is `main` or `reference`; main and reference are separate rows (hard rule 3) |
| `readings` | an accepted, verified reading | Verifier (P1.5) | twin, witness, API, federated, experiments | one row per `(site_id, device_id, boot_id, seq)`, so a replay cannot be stored twice (FR-VER-02); `seq` restarts each boot (C1); only verified readings (FR-VER-05/06) |
| `quarantine` | a rejected message and its cause | Verifier (P1.5, P2.2) | API, experiments | cause from a fixed list; keeps the SHA-256 and size of the payload, **never the payload** (C12 never serves raw signed payloads); site and device may be unknown |
| `trust_states` | a node's trust at one time (C9) | trust score (P3.4) | response, decisions, API | score 0–100; state `normal`, `suspect` or `isolated` |
| `diagnoses` | a diagnosis of one window (C8) | classifier (P3.1–P3.3) | decisions, API, assistant | `cause` may be `unknown`; confidence 0–1; conformal set and top SHAP features as valid JSON |
| `decisions` | a cleaning or energy decision with its inputs | P4.1, P4.2 | API, assistant | **`gate_passed` must be 1**: data the trust gate refused cannot become a decision (hard rule 9, FR-TRS-03); inputs as valid JSON; **never changed or deleted** (audit trail) |
| `response_actions` | an autonomous response step with its reason (C10) | response (P3.5) | API | action from a fixed list; **`rotate_key` needs an approved key-rotation request for the same device** (FR-RSP-04), **at most one per approval**; **never changed or deleted** (audit trail) |
| `approvals` | a request that waits for a human (key rotation) | gateway requests; API decides | gateway, API | **born `pending`**; a decided row records who and when; **only an active `admin` may decide** (FR-API-02); **a decision is final** (pending → approved or rejected, approved → executed); the request and the decision cannot be edited; **never deleted** (audit trail); a decision is not older than its request |
| `users` | an API user and their role (C12) | admin through the API (P2.7) | API | role `viewer`, `operator` or `admin`; unique username; only a password hash is stored; **the last active admin cannot be disabled, demoted or deleted** |

### Columns

The SQL file is the reference for exact types and constraints; this is what each column means.

**`readings`**: `boot_id` (16 lowercase hex digits, random per device boot, C1), `seq` (the device's sequence
number within that boot, from 1), `ts_ms` (the device's timestamp from the message),
`received_ms` (the gateway's clock when it accepted the reading), `voltage_v`, `current_a`, `power_w` (the
sensor's own power reading, for the V/I/P check), `temperature_c`: exactly `SensorSample`'s fields (C3; a test
keeps the two in step). A measurement is `NULL` when the sensor could not give it (an empty value in C1, NaN in a
`SensorSample`); it is never stored as 0 or as the last value, and has no default (NFR-SEC-16). `late` is 1 for a
reading accepted after the timestamp window as a late reading (C1), 0 otherwise. **A late reading is never used for the
current trust state or a decision** (NFR-SEC-08): the twin, CUSUM, trust score and decisions read `late = 0` for the
present and may use late rows only to fill in history.

**`quarantine`**: `received_ms`, `site_id` and `device_id` (null when unknown), `cause`, `detail` (free text for
humans), `payload_sha256`, `payload_size`. Causes are the message spec's reject reasons (C1), in check order:
`malformed`, `wrong_topic`, `unknown_device`, `bad_signature`, `stale`, `future`, `replay`, `duplicate`,
`sequence_gap` (`trusttwin.store.QUARANTINE_CAUSES`; a test keeps the code, the schema and the spec in step).

**`trust_states`**: `ts_ms`, `score`, `state`.

**`diagnoses`**: `window_start_ms`, `window_end_ms`, `cause`, `confidence`, `prediction_set` (JSON list of causes,
the conformal set), `top_features` (JSON, top SHAP features), `model_version`, `created_ms`.

**`decisions`**: `site_id`, `kind` (`cleaning` or `energy`), `ts_ms`, `action`, `inputs` (JSON: the trust state,
soiling forecast, cost and forecast weather it used, so the dashboard and assistant can explain it), `cost_egp`,
`diagnosis_id` (optional), `gate_passed`.

**`response_actions`**: `ts_ms`, `action` (`down_weight`, `isolate`, `continue_on_twin`, `recover`,
`propose_key_rotation`, `rotate_key`), `reason`, `approval_id`.

**`approvals`**: `kind` (`key_rotation`), `site_id`, `device_id`, `requested_ms`, `reason`, `status` (`pending`,
`approved`, `rejected`, `executed`), `decided_by` (a user id), `decided_ms`.

**`users`**: `username`, `password_hash`, `role`, `created_ms`, `disabled`.

## Approvals: how the API reaches the gateway

The API and the gateway are separate processes ([architecture](../architecture.md#deployment)). A key rotation
goes through the `approvals` table instead of a new network channel:

1. The response (P3.5) decides a key rotation is needed: it writes a `propose_key_rotation` action and a `pending`
   approval with the reason.
2. The dashboard shows pending approvals. An admin approves or rejects through the API (P2.7); the API writes the
   status, the admin's user id and the time. The schema refuses the decision from anyone who is not an admin.
3. The gateway sees the approved row, rotates the key, writes a `rotate_key` action pointing at the approval and
   sets the approval to `executed`, in that order. The schema refuses `rotate_key` without that approved row, and a
   second `rotate_key` for the same approval.

What the schema refuses, so no bug or file edit turns a refusal into a rotation (SR-58,
[`tests/test_store_approvals.py`](../../tests/test_store_approvals.py)): a row inserted already decided; any status
change other than pending → approved or rejected and approved → executed; a decision by anyone but an active admin
(disabling the admin later does not undo it); a change to the request's kind, site, device, time or reason, or to
who decided and when; a decision dated before the request; deleting a row; using one approval twice or for another
device.

The table is the record of every rotation and who allowed it. The state diagram is in
[`interfaces.md`](interfaces.md#key-rotation-approval).

## Diagram

```mermaid
erDiagram
    devices ||--o{ readings : "has"
    devices ||--o{ trust_states : "has"
    devices ||--o{ diagnoses : "has"
    devices ||--o{ response_actions : "has"
    devices ||--o{ approvals : "has"
    diagnoses |o--o{ decisions : "may justify"
    approvals |o--o{ response_actions : "allows rotate_key"
    users |o--o{ approvals : "decides"

    devices {
        TEXT site_id PK
        TEXT device_id PK "main or reference"
    }
    readings {
        INTEGER id PK
        TEXT boot_id "random per boot"
        INTEGER seq "unique per device and boot"
        INTEGER ts_ms
        INTEGER received_ms
        REAL voltage_v
        REAL current_a
        REAL power_w
        REAL temperature_c
        INTEGER late "1: resent after the window"
    }
    quarantine {
        INTEGER id PK
        INTEGER received_ms
        TEXT cause
        TEXT payload_sha256 "no raw payload"
    }
    trust_states {
        INTEGER id PK
        INTEGER ts_ms
        REAL score "0 to 100"
        TEXT state "normal, suspect, isolated"
    }
    diagnoses {
        INTEGER id PK
        TEXT cause "may be unknown"
        REAL confidence
        TEXT prediction_set "JSON"
        TEXT top_features "JSON"
    }
    decisions {
        INTEGER id PK
        TEXT kind "cleaning or energy"
        TEXT inputs "JSON"
        INTEGER gate_passed "must be 1"
    }
    response_actions {
        INTEGER id PK
        TEXT action
        TEXT reason
    }
    approvals {
        INTEGER id PK
        TEXT kind "key_rotation"
        TEXT status "pending, approved, rejected, executed"
        INTEGER decided_ms
    }
    users {
        INTEGER id PK
        TEXT username "unique"
        TEXT role "viewer, operator, admin"
    }
```

`quarantine` has no foreign key: a rejected message may come from a device the store does not know.

## Provisional parts and their owners

These columns store other contracts' data. They follow the current drafts and change when the owner decides; the
owner updates the schema, this document and the tests in the same PR, and bumps the version.

| Part | Depends on | Owner |
|---|---|---|
| `readings` measurement columns; `boot_id` and the `UNIQUE (site_id, device_id, boot_id, seq)` rule | C1 measurement fields and its restart-safe sequence rule | P0.3 (draft), P1.1 |
| `quarantine.cause` values | the Verifier's reject causes | P1.5, P2.2 |
| `diagnoses` columns | C8 diagnosis result | P3.1–P3.3 |
| `response_actions.action` values | C10 response and approval API | P3.5 |
| `decisions.inputs` content | what the decisions record | P4.1, P4.2 |
