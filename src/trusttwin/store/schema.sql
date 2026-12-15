-- Reading store schema, contract C4 (owner P0.7; read and write code in P1.5).
-- Documented in docs/design/store.md. Every time is integer milliseconds since the Unix epoch, UTC
-- (Clock.now_ms, C3). Tables are STRICT so a wrong type is refused instead of silently stored.
-- Change this file only together with SCHEMA_VERSION in __init__.py and docs/design/store.md.

PRAGMA user_version = 4;

-- Device identities (C2): one row per (site, device). Main and reference are separate rows.
CREATE TABLE IF NOT EXISTS devices (
    site_id   TEXT NOT NULL CHECK (length(site_id) > 0),
    device_id TEXT NOT NULL CHECK (device_id IN ('main', 'reference')),
    PRIMARY KEY (site_id, device_id)
) STRICT;

-- Accepted readings only (FR-VER-06). A rejected message never lands here (FR-VER-05).
-- Measurement columns are SensorSample's fields (C3, tested) and are aligned with C1 (P0.3).
-- A measurement is NULL when the sensor could not give it (C1 "Missing measurements", version 2):
-- missing, never 0 or the last value, so the detectors see the failed sensor.
-- power_w is what the sensor reported, kept so the V/I/P check (physics spec §8.4) can run.
-- seq restarts at 1 on every boot (C1 sequence rule), so a reading is unique per boot_id and seq.
CREATE TABLE IF NOT EXISTS readings (
    id            INTEGER PRIMARY KEY,
    site_id       TEXT    NOT NULL,
    device_id     TEXT    NOT NULL,
    boot_id       TEXT    NOT NULL CHECK (   -- 16 lowercase hex digits, random per boot (C1)
                      length(boot_id) = 16 AND boot_id NOT GLOB '*[^0-9a-f]*'),
    seq           INTEGER NOT NULL CHECK (seq >= 1),
    ts_ms         INTEGER NOT NULL,          -- the device's timestamp, from the message
    received_ms   INTEGER NOT NULL,          -- the gateway's clock when it was accepted
    voltage_v     REAL,                      -- NULL: missing (C1)
    current_a     REAL,
    power_w       REAL,                      -- the sensor's own power reading (Q12)
    temperature_c REAL,
    -- 1: resent after a link loss, older than the timestamp window (C1 "Late readings", version 3).
    -- Kept for history; never used for the current trust state or a decision (NFR-SEC-08).
    late          INTEGER NOT NULL DEFAULT 0 CHECK (late IN (0, 1)),
    UNIQUE (site_id, device_id, boot_id, seq),  -- a replay cannot be stored twice (FR-VER-02)
    FOREIGN KEY (site_id, device_id) REFERENCES devices (site_id, device_id)
) STRICT;
CREATE INDEX IF NOT EXISTS readings_by_device_time ON readings (site_id, device_id, ts_ms);

-- Rejected messages with their cause (FR-VER-05). The device may be unknown, so no foreign key.
-- Causes are the message spec's reject reasons (C1), kept equal to QUARANTINE_CAUSES (tested).
-- Only a SHA-256 of the payload is kept: the API never serves raw signed payloads (C12).
CREATE TABLE IF NOT EXISTS quarantine (
    id             INTEGER PRIMARY KEY,
    received_ms    INTEGER NOT NULL,
    site_id        TEXT,
    device_id      TEXT,
    cause          TEXT    NOT NULL CHECK (cause IN (
                       'malformed', 'wrong_topic', 'unknown_device', 'bad_signature',
                       'stale', 'future', 'replay', 'duplicate', 'sequence_gap')),
    detail         TEXT,
    payload_sha256 TEXT    NOT NULL CHECK (
                       length(payload_sha256) = 64 AND payload_sha256 NOT GLOB '*[^0-9a-f]*'),
    payload_size   INTEGER NOT NULL CHECK (payload_size >= 0)
) STRICT;
CREATE INDEX IF NOT EXISTS quarantine_by_time ON quarantine (received_ms);

-- Trust per node over time (C9). The state is stored, not recomputed, so P3.4 may hold one.
CREATE TABLE IF NOT EXISTS trust_states (
    id        INTEGER PRIMARY KEY,
    site_id   TEXT    NOT NULL,
    device_id TEXT    NOT NULL,
    ts_ms     INTEGER NOT NULL,
    score     REAL    NOT NULL CHECK (score BETWEEN 0 AND 100),
    state     TEXT    NOT NULL CHECK (state IN ('normal', 'suspect', 'isolated')),
    FOREIGN KEY (site_id, device_id) REFERENCES devices (site_id, device_id)
) STRICT;
CREATE INDEX IF NOT EXISTS trust_by_device_time ON trust_states (site_id, device_id, ts_ms);

-- Diagnoses (C8 is P3.1-P3.3's: these columns are provisional). `cause` may be 'unknown'; the
-- classifier never forces a cause. JSON columns must hold valid JSON.
CREATE TABLE IF NOT EXISTS diagnoses (
    id              INTEGER PRIMARY KEY,
    site_id         TEXT    NOT NULL,
    device_id       TEXT    NOT NULL,
    window_start_ms INTEGER NOT NULL,
    window_end_ms   INTEGER NOT NULL,
    cause           TEXT    NOT NULL CHECK (length(cause) > 0),
    confidence      REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    prediction_set  TEXT    NOT NULL CHECK (json_valid(prediction_set)),  -- conformal set
    top_features    TEXT    NOT NULL CHECK (json_valid(top_features)),    -- top SHAP features
    model_version   TEXT    NOT NULL,
    created_ms      INTEGER NOT NULL,
    CHECK (window_end_ms >= window_start_ms),
    FOREIGN KEY (site_id, device_id) REFERENCES devices (site_id, device_id)
) STRICT;
CREATE INDEX IF NOT EXISTS diagnoses_by_device_time ON diagnoses (site_id, device_id, window_end_ms);

-- Cleaning and energy decisions with the inputs they used (P4.1, P4.2). Only data that passed the
-- trust gate may become a decision (hard rule 9), so a row that did not pass cannot be stored.
CREATE TABLE IF NOT EXISTS decisions (
    id           INTEGER PRIMARY KEY,
    site_id      TEXT    NOT NULL CHECK (length(site_id) > 0),
    kind         TEXT    NOT NULL CHECK (kind IN ('cleaning', 'energy')),
    ts_ms        INTEGER NOT NULL,
    action       TEXT    NOT NULL CHECK (length(action) > 0),
    inputs       TEXT    NOT NULL CHECK (json_valid(inputs)),  -- trust state, forecast, cost...
    cost_egp     REAL,
    diagnosis_id INTEGER REFERENCES diagnoses (id),
    gate_passed  INTEGER NOT NULL CHECK (gate_passed = 1)
) STRICT;
CREATE INDEX IF NOT EXISTS decisions_by_site_time ON decisions (site_id, ts_ms);

-- A decision is the record of what the system did and why: never rewritten or deleted (v4).
CREATE TRIGGER IF NOT EXISTS decisions_never_updated
BEFORE UPDATE ON decisions
BEGIN
    SELECT RAISE(ABORT, 'decisions are an audit trail and are never changed');
END;

CREATE TRIGGER IF NOT EXISTS decisions_never_deleted
BEFORE DELETE ON decisions
BEGIN
    SELECT RAISE(ABORT, 'decisions are an audit trail and are never deleted');
END;

-- Users and roles for the API (C12). Only a password hash is stored; hashing is P2.7's.
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    username      TEXT    NOT NULL UNIQUE CHECK (length(username) > 0),
    password_hash TEXT    NOT NULL CHECK (length(password_hash) > 0),
    role          TEXT    NOT NULL CHECK (role IN ('viewer', 'operator', 'admin')),
    created_ms    INTEGER NOT NULL,
    disabled      INTEGER NOT NULL DEFAULT 0 CHECK (disabled IN (0, 1))
) STRICT;

-- Someone must always be able to approve a key rotation (FR-RSP-04): the last active admin cannot
-- be disabled, demoted or deleted (v4). Creating the first admin and re-enabling one stay allowed.
CREATE TRIGGER IF NOT EXISTS users_keep_an_admin_update
BEFORE UPDATE OF role, disabled ON users
WHEN OLD.role = 'admin' AND OLD.disabled = 0
 AND NOT (NEW.role = 'admin' AND NEW.disabled = 0)
 AND NOT EXISTS (SELECT 1 FROM users WHERE id <> OLD.id AND role = 'admin' AND disabled = 0)
BEGIN
    SELECT RAISE(ABORT, 'the last active admin cannot be disabled, demoted or deleted');
END;

CREATE TRIGGER IF NOT EXISTS users_keep_an_admin_delete
BEFORE DELETE ON users
WHEN OLD.role = 'admin' AND OLD.disabled = 0
 AND NOT EXISTS (SELECT 1 FROM users WHERE id <> OLD.id AND role = 'admin' AND disabled = 0)
BEGIN
    SELECT RAISE(ABORT, 'the last active admin cannot be disabled, demoted or deleted');
END;

-- Human approvals (FR-RSP-04). The gateway writes a pending request; the API records the decision
-- with who and when; the gateway acts only on an approved row. This table is the channel between
-- the two processes and its audit trail. Version 4 (gate P0 review, threat model D-04, SR-58): the
-- rules below hold even for someone who can write the file or an API with a bug. A row is born
-- pending, a decision is final and made by an active admin, what was requested and who decided are
-- fixed, an approval is used once for its own device, and no row is ever deleted.
CREATE TABLE IF NOT EXISTS approvals (
    id           INTEGER PRIMARY KEY,
    kind         TEXT    NOT NULL CHECK (kind IN ('key_rotation')),
    site_id      TEXT    NOT NULL,
    device_id    TEXT    NOT NULL,
    requested_ms INTEGER NOT NULL,
    reason       TEXT    NOT NULL CHECK (length(reason) > 0),
    status       TEXT    NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending', 'approved', 'rejected', 'executed')),
    decided_by   INTEGER REFERENCES users (id),
    decided_ms   INTEGER,
    CHECK ((status = 'pending' AND decided_by IS NULL AND decided_ms IS NULL)
        OR (status <> 'pending' AND decided_by IS NOT NULL AND decided_ms IS NOT NULL)),
    CHECK (decided_ms IS NULL OR decided_ms >= requested_ms),
    FOREIGN KEY (site_id, device_id) REFERENCES devices (site_id, device_id)
) STRICT;
CREATE INDEX IF NOT EXISTS approvals_by_status ON approvals (status, requested_ms);

-- A request is born pending: only the API, through an admin, decides it.
CREATE TRIGGER IF NOT EXISTS approvals_born_pending
BEFORE INSERT ON approvals
WHEN NEW.status IS NOT 'pending'
BEGIN
    SELECT RAISE(ABORT, 'an approval starts pending');
END;

-- Only an active admin may decide an approval (FR-API-02), even if the API forgets to check. It
-- fires when the decider is set, so disabling the admin later does not undo their decision.
CREATE TRIGGER IF NOT EXISTS approvals_admin_update
BEFORE UPDATE OF decided_by ON approvals
WHEN NEW.decided_by IS NOT NULL AND NEW.decided_by IS NOT OLD.decided_by
 AND NOT EXISTS (
     SELECT 1 FROM users WHERE id = NEW.decided_by AND role = 'admin' AND disabled = 0)
BEGIN
    SELECT RAISE(ABORT, 'only an active admin may decide an approval');
END;

-- A decision is final: pending -> approved | rejected, approved -> executed, nothing else.
CREATE TRIGGER IF NOT EXISTS approvals_status_forward
BEFORE UPDATE OF status ON approvals
WHEN NEW.status IS NOT OLD.status
 AND NOT ((OLD.status = 'pending' AND NEW.status IN ('approved', 'rejected'))
       OR (OLD.status = 'approved' AND NEW.status = 'executed'))
BEGIN
    SELECT RAISE(ABORT, 'an approval decision is final');
END;

-- What was requested never changes, and once decided, neither does who decided or when.
CREATE TRIGGER IF NOT EXISTS approvals_fixed_fields
BEFORE UPDATE ON approvals
WHEN NEW.id IS NOT OLD.id OR NEW.kind IS NOT OLD.kind OR NEW.site_id IS NOT OLD.site_id
  OR NEW.device_id IS NOT OLD.device_id OR NEW.requested_ms IS NOT OLD.requested_ms
  OR NEW.reason IS NOT OLD.reason
  OR (OLD.decided_by IS NOT NULL
      AND (NEW.decided_by IS NOT OLD.decided_by OR NEW.decided_ms IS NOT OLD.decided_ms))
BEGIN
    SELECT RAISE(ABORT, 'an approval request and its decision are fixed');
END;

-- The table is the audit trail of human decisions: rows are never deleted.
CREATE TRIGGER IF NOT EXISTS approvals_never_deleted
BEFORE DELETE ON approvals
BEGIN
    SELECT RAISE(ABORT, 'approvals are an audit trail and are never deleted');
END;

-- Autonomous response actions with their reason (C10 is P3.5's: the action list is provisional).
CREATE TABLE IF NOT EXISTS response_actions (
    id          INTEGER PRIMARY KEY,
    site_id     TEXT    NOT NULL,
    device_id   TEXT    NOT NULL,
    ts_ms       INTEGER NOT NULL,
    action      TEXT    NOT NULL CHECK (action IN (
                    'down_weight', 'isolate', 'continue_on_twin', 'recover',
                    'propose_key_rotation', 'rotate_key')),
    reason      TEXT    NOT NULL CHECK (length(reason) > 0),
    approval_id INTEGER REFERENCES approvals (id),
    FOREIGN KEY (site_id, device_id) REFERENCES devices (site_id, device_id)
) STRICT;
CREATE INDEX IF NOT EXISTS response_by_device_time ON response_actions (site_id, device_id, ts_ms);

-- A response action is the record of what the system did and why: never rewritten or deleted (v4).
CREATE TRIGGER IF NOT EXISTS response_actions_never_updated
BEFORE UPDATE ON response_actions
BEGIN
    SELECT RAISE(ABORT, 'response actions are an audit trail and are never changed');
END;

CREATE TRIGGER IF NOT EXISTS response_actions_never_deleted
BEFORE DELETE ON response_actions
BEGIN
    SELECT RAISE(ABORT, 'response actions are an audit trail and are never deleted');
END;

-- An approval is used once: at most one rotate_key per approval (SR-58).
CREATE UNIQUE INDEX IF NOT EXISTS response_one_rotation_per_approval
ON response_actions (approval_id) WHERE action = 'rotate_key';

-- A key rotation needs an approved request for the same device (FR-RSP-04). The gateway logs the
-- rotate_key action first, then sets the approval to executed.
CREATE TRIGGER IF NOT EXISTS rotate_key_needs_approval
BEFORE INSERT ON response_actions
WHEN NEW.action = 'rotate_key'
 AND NOT EXISTS (
     SELECT 1 FROM approvals
     WHERE id = NEW.approval_id AND status = 'approved' AND kind = 'key_rotation'
       AND site_id = NEW.site_id AND device_id = NEW.device_id)
BEGIN
    SELECT RAISE(ABORT, 'key rotation needs an approved request for this device');
END;
