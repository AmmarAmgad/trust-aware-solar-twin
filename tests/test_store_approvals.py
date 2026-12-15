"""Approval rules the store enforces itself (threat model D-04, SR-58, FR-RSP-04).

The approvals table is the only channel from the API to the gateway for a key rotation, and the
gateway acts on what it reads there. Anyone who can write the database file, or a bug in the API,
must still not be able to turn a refusal into a rotation, so each rule is a schema trigger or
constraint, not only an API check. Every test here failed on schema version 3 (gate P0 review,
15 Dec 2026).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest

from trusttwin.store import connect, create_schema

T0 = 1_700_000_000_000
ADMIN, OTHER_ADMIN, OPERATOR = 1, 2, 3
ROTATE = (
    "INSERT INTO response_actions (site_id, device_id, ts_ms, action, reason, approval_id)"
    " VALUES ('cairo', ?, ?, 'rotate_key', 'approved rotation', ?)"
)


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    conn.executemany(
        "INSERT INTO devices (site_id, device_id) VALUES ('cairo', ?)", [("main",), ("reference",)]
    )
    conn.executemany(
        "INSERT INTO users (id, username, password_hash, role, created_ms)"
        " VALUES (?, ?, 'h', ?, ?)",
        [
            (ADMIN, "ada", "admin", T0),
            (OTHER_ADMIN, "amr", "admin", T0),
            (OPERATOR, "omar", "operator", T0),
        ],
    )
    yield conn
    conn.close()


def request(conn: sqlite3.Connection, device: str = "main") -> int:
    return conn.execute(
        "INSERT INTO approvals (kind, site_id, device_id, requested_ms, reason)"
        " VALUES ('key_rotation', 'cairo', ?, ?, 'forged messages with a valid MAC')",
        (device, T0),
    ).lastrowid


def decide(conn: sqlite3.Connection, approval: int, status: str, by: int = ADMIN) -> None:
    conn.execute(
        "UPDATE approvals SET status = ?, decided_by = ?, decided_ms = ? WHERE id = ?",
        (status, by, T0 + 1_000, approval),
    )


def status(conn: sqlite3.Connection, approval: int) -> str:
    return conn.execute("SELECT status FROM approvals WHERE id = ?", (approval,)).fetchone()[0]


def test_the_whole_path_still_works(db: sqlite3.Connection) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    db.execute(ROTATE, ("main", T0 + 2_000, approval))
    db.execute("UPDATE approvals SET status = 'executed' WHERE id = ?", (approval,))
    assert status(db, approval) == "executed"


def test_an_approval_is_born_pending(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="pending"):
        db.execute(
            "INSERT INTO approvals (kind, site_id, device_id, requested_ms, reason, status,"
            " decided_by, decided_ms) VALUES ('key_rotation', 'cairo', 'main', ?, 'r',"
            " 'approved', ?, ?)",
            (T0, ADMIN, T0 + 1),
        )


@pytest.mark.parametrize(
    ("first", "then"),
    [
        ("rejected", "approved"),  # D-04: a refusal never becomes a rotation
        ("rejected", "executed"),
        ("rejected", "pending"),
        ("approved", "rejected"),
        ("approved", "pending"),
    ],
)
def test_a_decision_is_final(db: sqlite3.Connection, first: str, then: str) -> None:
    approval = request(db)
    decide(db, approval, first)
    with pytest.raises(sqlite3.IntegrityError, match="final"):
        db.execute("UPDATE approvals SET status = ? WHERE id = ?", (then, approval))


def test_an_executed_approval_stays_executed(db: sqlite3.Connection) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    db.execute("UPDATE approvals SET status = 'executed' WHERE id = ?", (approval,))
    with pytest.raises(sqlite3.IntegrityError, match="final|fixed"):  # either rule refuses it
        db.execute(
            "UPDATE approvals SET status = 'pending', decided_by = NULL, decided_ms = NULL"
            " WHERE id = ?",
            (approval,),
        )


def test_a_pending_approval_cannot_skip_to_executed(db: sqlite3.Connection) -> None:
    approval = request(db)
    with pytest.raises(sqlite3.IntegrityError, match="final"):
        decide(db, approval, "executed")


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE approvals SET device_id = 'reference' WHERE id = ?",  # D-04: another device
        "UPDATE approvals SET site_id = 'aswan' WHERE id = ?",
        "UPDATE approvals SET kind = 'key_rotation_x' WHERE id = ?",
        "UPDATE approvals SET reason = 'something else' WHERE id = ?",
        "UPDATE approvals SET requested_ms = requested_ms + 5 WHERE id = ?",
    ],
)
def test_what_was_requested_is_fixed(db: sqlite3.Connection, change: str) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(change, (approval,))


def test_who_decided_and_when_cannot_be_rewritten(db: sqlite3.Connection) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    with pytest.raises(sqlite3.IntegrityError, match="fixed"):
        db.execute("UPDATE approvals SET decided_by = ? WHERE id = ?", (OTHER_ADMIN, approval))
    with pytest.raises(sqlite3.IntegrityError, match="fixed"):
        db.execute("UPDATE approvals SET decided_ms = ? WHERE id = ?", (T0 + 9, approval))


def test_a_disabled_admin_cannot_decide(db: sqlite3.Connection) -> None:
    db.execute("UPDATE users SET disabled = 1 WHERE id = ?", (OTHER_ADMIN,))
    approval = request(db)
    with pytest.raises(sqlite3.IntegrityError, match="active admin"):
        decide(db, approval, "approved", by=OTHER_ADMIN)
    with pytest.raises(sqlite3.IntegrityError, match="active admin"):
        decide(db, approval, "approved", by=OPERATOR)


def test_disabling_the_admin_later_does_not_block_the_rotation(db: sqlite3.Connection) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    db.execute("UPDATE users SET disabled = 1 WHERE id = ?", (ADMIN,))
    db.execute(ROTATE, ("main", T0 + 2_000, approval))
    db.execute("UPDATE approvals SET status = 'executed' WHERE id = ?", (approval,))


def test_a_decision_is_not_older_than_its_request(db: sqlite3.Connection) -> None:
    approval = request(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "UPDATE approvals SET status = 'approved', decided_by = ?, decided_ms = ? WHERE id = ?",
            (ADMIN, T0 - 1, approval),
        )


def test_an_approval_is_used_once(db: sqlite3.Connection) -> None:
    approval = request(db)
    decide(db, approval, "approved")
    db.execute(ROTATE, ("main", T0 + 2_000, approval))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(ROTATE, ("main", T0 + 3_000, approval))


def test_an_approval_is_for_its_own_device_only(db: sqlite3.Connection) -> None:
    approval = request(db, "main")
    decide(db, approval, "approved")
    with pytest.raises(sqlite3.IntegrityError, match="approved"):
        db.execute(ROTATE, ("reference", T0 + 2_000, approval))


def test_approvals_are_never_deleted(db: sqlite3.Connection) -> None:
    pending = request(db)
    decided = request(db)
    decide(db, decided, "rejected")
    for approval in (pending, decided):
        with pytest.raises(sqlite3.IntegrityError, match="audit"):
            db.execute("DELETE FROM approvals WHERE id = ?", (approval,))
