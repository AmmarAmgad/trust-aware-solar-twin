"""Records the store keeps for the audit trail, and the last admin (gate P0 review, 15 Dec 2026).

Response actions and decisions are what the system did and why (FR-RSP-02, hard rule 9): a bug or
an edit to the file must not rewrite them afterwards, so the schema refuses updates and deletes.
And someone must always be able to approve a key rotation (FR-RSP-04): the last active admin
cannot be disabled, demoted or deleted. Every test here failed on store schema version 3/4 before
these rules were added.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

import pytest

from trusttwin.store import connect, create_schema

T0 = 1_700_000_000_000


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    conn = connect(":memory:")
    create_schema(conn)
    conn.execute("INSERT INTO devices (site_id, device_id) VALUES ('cairo', 'main')")
    conn.execute(
        "INSERT INTO response_actions (id, site_id, device_id, ts_ms, action, reason)"
        " VALUES (1, 'cairo', 'main', ?, 'isolate', 'trust state isolated')",
        (T0,),
    )
    conn.execute(
        "INSERT INTO decisions (id, site_id, kind, ts_ms, action, inputs, gate_passed)"
        " VALUES (1, 'cairo', 'cleaning', ?, 'clean', '{}', 1)",
        (T0,),
    )
    conn.executemany(
        "INSERT INTO users (id, username, password_hash, role, created_ms)"
        " VALUES (?, ?, 'h', ?, ?)",
        [(1, "ada", "admin", T0), (2, "omar", "operator", T0)],
    )
    yield conn
    conn.close()


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE response_actions SET reason = 'something else' WHERE id = 1",
        "UPDATE response_actions SET action = 'recover' WHERE id = 1",
        "DELETE FROM response_actions WHERE id = 1",
        "UPDATE decisions SET action = 'wait' WHERE id = 1",
        'UPDATE decisions SET inputs = \'{"trust": "normal"}\' WHERE id = 1',
        "DELETE FROM decisions WHERE id = 1",
    ],
)
def test_actions_and_decisions_are_never_rewritten(db: sqlite3.Connection, change: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="audit"):
        db.execute(change)


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE users SET disabled = 1 WHERE id = 1",
        "UPDATE users SET role = 'operator' WHERE id = 1",
        "DELETE FROM users WHERE id = 1",
    ],
)
def test_the_last_active_admin_stays(db: sqlite3.Connection, change: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="last active admin"):
        db.execute(change)


def test_an_admin_can_go_once_another_is_active(db: sqlite3.Connection) -> None:
    db.execute("UPDATE users SET role = 'admin' WHERE id = 2")
    db.execute("UPDATE users SET disabled = 1 WHERE id = 1")
    with pytest.raises(sqlite3.IntegrityError, match="last active admin"):
        db.execute("UPDATE users SET disabled = 1 WHERE id = 2")
    db.execute("UPDATE users SET disabled = 0 WHERE id = 1")  # re-enabling is always allowed


def test_other_users_can_still_be_managed(db: sqlite3.Connection) -> None:
    db.execute("UPDATE users SET disabled = 1 WHERE id = 2")
    db.execute("UPDATE users SET role = 'viewer', disabled = 0 WHERE id = 2")
    db.execute("DELETE FROM users WHERE id = 2")


def test_the_first_admin_can_be_created(db: sqlite3.Connection) -> None:
    conn = connect(":memory:")
    create_schema(conn)
    conn.execute(
        "INSERT INTO users (username, password_hash, role, created_ms, disabled)"
        " VALUES ('first', 'h', 'operator', ?, 0)",
        (T0,),
    )
    conn.execute("UPDATE users SET role = 'admin' WHERE username = 'first'")  # no admin before
