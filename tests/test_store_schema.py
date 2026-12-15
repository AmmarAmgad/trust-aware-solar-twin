"""Contract C4: the reading store schema in `trusttwin.store` (P0.7).

P0.7 is done when "the schema creates a database" (this file). Beyond creating the tables, the
schema itself refuses rows that would break a hard rule or a requirement, so a bug in P1.5, P3.5
or P4.x cannot store them either:

- a duplicate (site, device, boot, seq) reading (FR-VER-02; `seq` restarts each boot, C1);
- a decision whose trust gate did not pass (hard rule 9, FR-TRS-03);
- a key rotation without an approved request, or an approval by a non-admin (FR-RSP-04, FR-API-02);
- unknown roles, states, causes and statuses, and scores outside 0-100.

Every test uses a fresh in-memory database (tests instructions: no files, no network).
"""

import dataclasses
import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from trusttwin.common import DEVICE_IDS, SensorSample, TrustState
from trusttwin.store import QUARANTINE_CAUSES, ROLES, SCHEMA_VERSION, connect, create_schema

T0 = 1_765_500_000_000
TABLES = {
    "devices",
    "readings",
    "quarantine",
    "trust_states",
    "diagnoses",
    "decisions",
    "response_actions",
    "approvals",
    "users",
}
SHA = "ab" * 32
BOOT = "0123456789abcdef"
MESSAGE_SPEC = Path(__file__).resolve().parents[1] / "docs" / "message-spec.md"


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    conn.executemany(
        "INSERT INTO devices (site_id, device_id) VALUES (?, ?)",
        [("cairo", "main"), ("cairo", "reference")],
    )
    conn.executemany(
        "INSERT INTO users (username, password_hash, role, created_ms) VALUES (?, ?, ?, ?)",
        [
            ("vera", "hash-v", "viewer", T0),
            ("omar", "hash-o", "operator", T0),
            ("ada", "hash-a", "admin", T0),
        ],
    )
    yield conn
    conn.close()


def user_id(conn: sqlite3.Connection, name: str) -> int:
    return conn.execute("SELECT id FROM users WHERE username = ?", (name,)).fetchone()[0]


def add_reading(
    conn: sqlite3.Connection, seq: int, device: str = "main", boot_id: str = BOOT
) -> None:
    conn.execute(
        "INSERT INTO readings (site_id, device_id, boot_id, seq, ts_ms, received_ms, voltage_v,"
        " current_a, power_w, temperature_c)"
        " VALUES ('cairo', ?, ?, ?, ?, ?, 18.2, 5.1, 92.82, 41.5)",
        (device, boot_id, seq, T0 + seq, T0 + seq + 20),
    )


def request_rotation(conn: sqlite3.Connection) -> int:
    cur = conn.execute(
        "INSERT INTO approvals (kind, site_id, device_id, requested_ms, reason)"
        " VALUES ('key_rotation', 'cairo', 'main', ?, 'forged messages with a valid MAC')",
        (T0,),
    )
    return cur.lastrowid


# Done when: the schema creates a database.


def test_schema_creates_every_table(db: sqlite3.Connection) -> None:
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert names >= TABLES


def test_schema_records_its_version(db: sqlite3.Connection) -> None:
    assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 4


def test_creating_twice_is_safe_and_keeps_data(db: sqlite3.Connection) -> None:
    add_reading(db, 1)
    create_schema(db)
    assert db.execute("SELECT COUNT(*) FROM readings").fetchone()[0] == 1


def test_refuses_a_database_from_a_newer_schema() -> None:
    conn = connect(":memory:")
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    with pytest.raises(RuntimeError, match="newer"):
        create_schema(conn)


def test_refuses_a_database_from_an_older_schema() -> None:
    # Version 1 had NOT NULL measurements; IF NOT EXISTS would keep that table under version 2.
    conn = connect(":memory:")
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION - 1}")
    with pytest.raises(RuntimeError, match="older"):
        create_schema(conn)


def test_creates_a_database_file(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    with connect(path) as conn:
        create_schema(conn)
    with connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_connections_enforce_foreign_keys(db: sqlite3.Connection) -> None:
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):  # aswan/main was never registered
        db.execute(
            "INSERT INTO trust_states (site_id, device_id, ts_ms, score, state)"
            " VALUES ('aswan', 'main', ?, 80, 'normal')",
            (T0,),
        )


def test_tables_are_strict(db: sqlite3.Connection) -> None:
    # STRICT tables refuse a string where a number belongs instead of silently storing it.
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO readings (site_id, device_id, boot_id, seq, ts_ms, received_ms, voltage_v,"
            " current_a, power_w, temperature_c)"
            " VALUES ('cairo', 'main', ?, 1, 'noon', 0, 1, 1, 1, 1)",
            (BOOT,),
        )


# Names shared with the code (C2, C9, C12) cannot drift.


def test_device_ids_match_common(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO devices (site_id, device_id) VALUES ('cairo', 'both')")
    sql = db.execute("SELECT sql FROM sqlite_master WHERE name = 'devices'").fetchone()[0]
    assert all(f"'{d}'" in sql for d in DEVICE_IDS)


def test_trust_states_match_common(db: sqlite3.Connection) -> None:
    for state in TrustState:
        db.execute(
            "INSERT INTO trust_states (site_id, device_id, ts_ms, score, state)"
            " VALUES ('cairo', 'main', ?, 50, ?)",
            (T0, state.value),
        )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO trust_states (site_id, device_id, ts_ms, score, state)"
            " VALUES ('cairo', 'main', ?, 50, 'trusted')",
            (T0,),
        )


@pytest.mark.parametrize("score", [-1, 100.5])
def test_trust_score_stays_within_0_to_100(db: sqlite3.Connection, score: float) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO trust_states (site_id, device_id, ts_ms, score, state)"
            " VALUES ('cairo', 'main', ?, ?, 'normal')",
            (T0, score),
        )


def test_roles_are_viewer_operator_admin(db: sqlite3.Connection) -> None:
    assert ROLES == ("viewer", "operator", "admin")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO users (username, password_hash, role, created_ms)"
            " VALUES ('root', 'h', 'superuser', ?)",
            (T0,),
        )


def test_usernames_are_unique(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO users (username, password_hash, role, created_ms)"
            " VALUES ('ada', 'h', 'viewer', ?)",
            (T0,),
        )


def test_readings_columns_match_the_sensor_sample(db: sqlite3.Connection) -> None:
    # The stored measurements are exactly SensorSample's fields (C3), power included (Q12).
    columns = {row[1]: row for row in db.execute("PRAGMA table_info(readings)")}
    for field in dataclasses.fields(SensorSample):
        assert field.name in columns, f"readings has no {field.name} column"
        # REAL and nullable: NULL is a value the sensor could not give (C1 "Missing measurements").
        assert columns[field.name][2] == "REAL" and columns[field.name][3] == 0
        assert columns[field.name][4] is None, "no default: a missing value is never a number"


def test_a_missing_power_is_stored_as_null_never_as_a_number(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO readings (site_id, device_id, boot_id, seq, ts_ms, received_ms, voltage_v,"
        " current_a, temperature_c) VALUES ('cairo', 'main', ?, 1, ?, ?, 18.2, 5.1, 41.5)",
        (BOOT, T0, T0),
    )
    assert db.execute("SELECT power_w FROM readings").fetchone() == (None,)


def test_a_measurement_must_still_be_a_number_or_null(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.Error):
        db.execute(
            "INSERT INTO readings (site_id, device_id, boot_id, seq, ts_ms, received_ms, voltage_v,"
            " current_a, power_w, temperature_c)"
            " VALUES ('cairo', 'main', ?, 1, ?, ?, 'n/a', 5.1, 93.0, 41.5)",
            (BOOT, T0, T0),
        )


# Verifier (FR-VER-02, FR-VER-05)


def test_a_sequence_number_is_stored_once_per_device_and_boot(db: sqlite3.Connection) -> None:
    # C1: `seq` restarts at 1 on every boot, so uniqueness is per (site, device, boot, seq).
    add_reading(db, 7)
    add_reading(db, 7, device="reference")  # other device, same seq: fine
    add_reading(db, 7, boot_id="fedcba9876543210")  # same device after a reboot: fine
    with pytest.raises(sqlite3.IntegrityError):
        add_reading(db, 7)


def test_a_reading_needs_its_boot_id(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO readings (site_id, device_id, seq, ts_ms, received_ms, voltage_v,"
            " current_a, power_w, temperature_c)"
            " VALUES ('cairo', 'main', 1, ?, ?, 18.2, 5.1, 92.82, 41.5)",
            (T0, T0),
        )


@pytest.mark.parametrize(
    "boot_id", ["0123456789ABCDEF", "0123456789abcde", "0123456789abcdefa", "g" * 16]
)
def test_boot_id_is_16_lowercase_hex_digits(db: sqlite3.Connection, boot_id: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        add_reading(db, 1, boot_id=boot_id)


def test_seq_starts_at_1(db: sqlite3.Connection) -> None:
    add_reading(db, 1)
    with pytest.raises(sqlite3.IntegrityError):
        add_reading(db, 0)


def test_quarantine_keeps_a_cause_and_a_hash_not_the_payload(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO quarantine (received_ms, site_id, device_id, cause, payload_sha256,"
        " payload_size) VALUES (?, NULL, NULL, 'unknown_device', ?, 120)",
        (T0, SHA),
    )
    columns = {row[1] for row in db.execute("PRAGMA table_info(quarantine)")}
    assert "payload" not in columns
    for bad in ({"cause": "looked_odd"}, {"payload_sha256": "abc"}):
        values = {"cause": "bad_signature", "payload_sha256": SHA} | bad
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO quarantine (received_ms, cause, payload_sha256, payload_size)"
                " VALUES (?, ?, ?, 10)",
                (T0, values["cause"], values["payload_sha256"]),
            )


def spec_reject_reasons() -> list[str]:
    """The reject reasons in the message spec's Verifier table, in order."""
    text = MESSAGE_SPEC.read_text(encoding="utf-8")
    section = text.split("## Verifier checks and reject reasons")[1].split("\n## ")[0]
    reasons: list[str] = []
    for row in re.findall(r"^\|[^|\n]+\|([^|\n]+)\|[^|\n]+\|$", section, flags=re.MULTILINE):
        reasons += re.findall(r"`([a-z_]+)`", row)
    return reasons


def test_quarantine_causes_are_the_message_spec_reject_reasons() -> None:
    # One name per reject from the Verifier to the store, the API and P2.2: the spec's reasons.
    assert list(QUARANTINE_CAUSES) == spec_reject_reasons()
    assert len(QUARANTINE_CAUSES) == 9


def test_quarantine_accepts_exactly_its_causes(db: sqlite3.Connection) -> None:
    insert = (
        "INSERT INTO quarantine (received_ms, cause, payload_sha256, payload_size)"
        " VALUES (?, ?, ?, 10)"
    )
    for cause in QUARANTINE_CAUSES:
        db.execute(insert, (T0, cause, SHA))
    for retired in ("old_sequence", "timestamp_out_of_window", "INTEGRITY_VIOLATION"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(insert, (T0, retired, SHA))


# Diagnoses: UNKNOWN allowed, JSON columns must be JSON.


def test_diagnosis_may_be_unknown_but_needs_valid_json(db: sqlite3.Connection) -> None:
    insert = (
        "INSERT INTO diagnoses (site_id, device_id, window_start_ms, window_end_ms, cause,"
        " confidence, prediction_set, top_features, model_version, created_ms)"
        " VALUES ('cairo', 'main', ?, ?, 'unknown', 0.3, ?, '[]', 'v0', ?)"
    )
    db.execute(insert, (T0, T0 + 60_000, '["dust", "shading"]', T0))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, (T0, T0 + 60_000, "dust or shading", T0))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, (T0 + 60_000, T0, "[]", T0))  # window ends before it starts


# Hard rule 9: only gated data becomes a decision.


def test_a_decision_must_have_passed_the_trust_gate(db: sqlite3.Connection) -> None:
    insert = (
        "INSERT INTO decisions (site_id, kind, ts_ms, action, inputs, gate_passed)"
        " VALUES ('cairo', 'cleaning', ?, 'clean_tomorrow', '{\"trust\": \"normal\"}', ?)"
    )
    db.execute(insert, (T0, 1))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(insert, (T0, 0))


# FR-RSP-04 and FR-API-02: key rotation only after an admin approves.


def test_approval_starts_pending_and_an_admin_approves(db: sqlite3.Connection) -> None:
    approval = request_rotation(db)
    assert db.execute("SELECT status FROM approvals WHERE id = ?", (approval,)).fetchone()[0] == (
        "pending"
    )
    db.execute(
        "UPDATE approvals SET status = 'approved', decided_by = ?, decided_ms = ? WHERE id = ?",
        (user_id(db, "ada"), T0 + 1_000, approval),
    )


@pytest.mark.parametrize("who", ["vera", "omar"])
def test_only_an_admin_can_decide_an_approval(db: sqlite3.Connection, who: str) -> None:
    approval = request_rotation(db)
    with pytest.raises(sqlite3.IntegrityError, match="admin"):
        db.execute(
            "UPDATE approvals SET status = 'approved', decided_by = ?, decided_ms = ? WHERE id = ?",
            (user_id(db, who), T0 + 1_000, approval),
        )


def test_a_decided_approval_records_who_and_when(db: sqlite3.Connection) -> None:
    approval = request_rotation(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE approvals SET status = 'approved' WHERE id = ?", (approval,))


def test_key_rotation_needs_an_approved_request(db: sqlite3.Connection) -> None:
    approval = request_rotation(db)
    rotate = (
        "INSERT INTO response_actions (site_id, device_id, ts_ms, action, reason, approval_id)"
        " VALUES ('cairo', 'main', ?, 'rotate_key', 'approved rotation', ?)"
    )
    with pytest.raises(sqlite3.IntegrityError, match="approved"):
        db.execute(rotate, (T0 + 2_000, None))
    with pytest.raises(sqlite3.IntegrityError, match="approved"):
        db.execute(rotate, (T0 + 2_000, approval))  # still pending
    db.execute(
        "UPDATE approvals SET status = 'approved', decided_by = ?, decided_ms = ? WHERE id = ?",
        (user_id(db, "ada"), T0 + 1_000, approval),
    )
    db.execute(rotate, (T0 + 2_000, approval))


def test_other_response_actions_need_no_approval(db: sqlite3.Connection) -> None:
    db.execute(
        "INSERT INTO response_actions (site_id, device_id, ts_ms, action, reason)"
        " VALUES ('cairo', 'main', ?, 'isolate', 'trust state isolated')",
        (T0,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO response_actions (site_id, device_id, ts_ms, action, reason)"
            " VALUES ('cairo', 'main', ?, 'reboot_everything', 'x')",
            (T0,),
        )
