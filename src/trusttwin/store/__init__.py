"""The reading store: one SQLite database shared by the gateway, the API and federated learning.

Contract C4 (owner P0.7). P0.7 defines the schema (`schema.sql`, documented in
`docs/design/store.md`); P1.5 adds the code that writes and reads it. It is its own package, not
part of the gateway, so the API and federated clients can read it without importing gateway code;
it imports only `trusttwin.common` (tested in `tests/test_architecture.py`).

Always open the database with `connect`, which turns on foreign keys: SQLite leaves them off for
every new connection, and without them a reading could point at a device that does not exist. It
also creates the file owner-only, or tightens one that exists, so only the account that runs the
system can write it (SR-73, `trusttwin.store.files`).
"""

import sqlite3
from importlib import resources
from os import PathLike, fspath

from trusttwin.common.message import REJECT_REASONS
from trusttwin.store.files import restrict_to_owner

SCHEMA_VERSION = 4

# API roles (C12), lowest to highest; each includes the rights of the ones before it.
ROLES: tuple[str, ...] = ("viewer", "operator", "admin")

# Why a message was quarantined: the Verifier's reject reasons from the message spec (C1), in the
# spec's check order, taken from P1.1's message library so there is one list. One name per reject
# from the Verifier through the store to the API, so P2.2 and the experiments can tell a replay
# from a gap. `schema.sql` allows exactly these, and they match the spec's table (both tested).
QUARANTINE_CAUSES: tuple[str, ...] = REJECT_REASONS


def connect(database: str | PathLike[str]) -> sqlite3.Connection:
    """Open the store (a file path, or ":memory:" in tests) with foreign keys enforced.

    A file is created, or tightened, to owner-only before SQLite opens it (SR-73); `connect` fails
    with `PermissionError` rather than open a file it cannot make owner-only.
    """
    if fspath(database) not in (":memory:", ""):  # "" is SQLite's private temporary database
        restrict_to_owner(database)
    conn = sqlite3.connect(database)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Create every table, index and trigger if missing. Safe to run on an existing store.

    Refuses a database written by a newer schema, rather than running old code against tables it
    does not understand, and one from an older schema: `CREATE TABLE IF NOT EXISTS` would leave its
    old tables in place under the new version number. There is no migration while the schema is a
    draft; an old development store is deleted and created again.
    """
    found = conn.execute("PRAGMA user_version").fetchone()[0]
    if found > SCHEMA_VERSION:
        raise RuntimeError(
            f"store has schema version {found}, newer than this code's {SCHEMA_VERSION}"
        )
    if 0 < found < SCHEMA_VERSION:
        raise RuntimeError(
            f"store has schema version {found}, older than this code's {SCHEMA_VERSION};"
            " delete it and create it again"
        )
    sql = resources.files(__package__).joinpath("schema.sql").read_text(encoding="utf-8")
    conn.executescript(sql)


__all__ = ["QUARANTINE_CAUSES", "ROLES", "SCHEMA_VERSION", "connect", "create_schema"]
