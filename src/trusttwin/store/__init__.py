"""The reading store: one SQLite database shared by the gateway, the API and federated learning.

Contract C4 (owner P0.7). P0.7 defines the schema (`schema.sql`, documented in
`docs/design/store.md`); P1.5 adds the code that writes and reads it. It is its own package, not
part of the gateway, so the API and federated clients can read it without importing gateway code;
it imports only `trusttwin.common` (tested in `tests/test_architecture.py`).

Always open the database with `connect`, which turns on foreign keys: SQLite leaves them off for
every new connection, and without them a reading could point at a device that does not exist.
"""

import sqlite3
from importlib import resources
from os import PathLike

SCHEMA_VERSION = 1

# API roles (C12), lowest to highest; each includes the rights of the ones before it.
ROLES: tuple[str, ...] = ("viewer", "operator", "admin")

# Why a message was quarantined: the Verifier's reject reasons from the message spec (C1), in the
# spec's check order. One name per reject from the Verifier through the store to the API, so P2.2
# and the experiments can tell a replay from a gap. `schema.sql` allows exactly these (tested).
QUARANTINE_CAUSES: tuple[str, ...] = (
    "malformed",
    "wrong_topic",
    "unknown_device",
    "bad_signature",
    "stale",
    "future",
    "replay",
    "duplicate",
    "sequence_gap",
)


def connect(database: str | PathLike[str]) -> sqlite3.Connection:
    """Open the store (a file path, or ":memory:" in tests) with foreign keys enforced."""
    conn = sqlite3.connect(database)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Create every table, index and trigger if missing. Safe to run on an existing store.

    Refuses a database written by a newer schema, rather than running old code against tables it
    does not understand.
    """
    found = conn.execute("PRAGMA user_version").fetchone()[0]
    if found > SCHEMA_VERSION:
        raise RuntimeError(
            f"store has schema version {found}, newer than this code's {SCHEMA_VERSION}"
        )
    sql = resources.files(__package__).joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


__all__ = ["QUARANTINE_CAUSES", "ROLES", "SCHEMA_VERSION", "connect", "create_schema"]
