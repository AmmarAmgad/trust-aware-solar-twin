"""SR-73 / NFR-SEC-32: only the account that runs the system can write the store file.

`trusttwin.store.connect` creates the database file itself, owner-only, before SQLite opens it,
and tightens a file that already exists. POSIX: mode 0600. Windows: a protected access list whose
only entry gives the file's owner full control (SDDL `D:P(A;;FA;;;OW)`), so no permission is
inherited from the folder. Each platform's tests run on that platform (CI runs the POSIX ones).
"""

import os
import stat
import sys

import pytest

from trusttwin.store import connect, create_schema
from trusttwin.store.files import OWNER_ONLY_MODE, OWNER_ONLY_SDDL, file_dacl, is_owner_only

posix_only = pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows access lists")


@pytest.fixture
def open_umask():
    """A umask that takes nothing away, so only the store's own choice limits the mode."""
    old = os.umask(0)
    yield
    os.umask(old)


def _mode(path) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


@posix_only
def test_a_new_store_file_is_owner_only(tmp_path, open_umask) -> None:
    path = tmp_path / "store.sqlite"
    connect(path).close()
    assert _mode(path) == OWNER_ONLY_MODE == 0o600


@posix_only
def test_an_existing_store_file_is_tightened(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    path.touch()
    path.chmod(0o666)  # group and others can write
    connect(path).close()
    assert _mode(path) == 0o600


@posix_only
def test_the_journal_gets_the_store_files_mode(tmp_path, open_umask) -> None:
    # SQLite gives its journal the database file's mode, so the journal is owner-only too.
    path = tmp_path / "store.sqlite"
    conn = connect(path)
    create_schema(conn)
    conn.execute("BEGIN")
    conn.execute("INSERT INTO devices (site_id, device_id) VALUES ('cairo', 'main')")
    journal = tmp_path / "store.sqlite-journal"
    assert journal.exists()
    assert _mode(journal) == 0o600
    conn.rollback()
    conn.close()


@windows_only
def test_a_new_store_file_has_an_owner_only_access_list(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    connect(path).close()
    assert OWNER_ONLY_SDDL == "D:P(A;;FA;;;OW)"
    assert is_owner_only(file_dacl(path))


@windows_only
def test_an_existing_store_file_loses_its_inherited_access(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    path.touch()
    before = file_dacl(path)
    assert not is_owner_only(before)  # inherits the folder's entries (SYSTEM, Administrators, ...)
    connect(path).close()
    assert is_owner_only(file_dacl(path))


@pytest.mark.parametrize(
    ("sddl", "owner_only"),
    [
        ("D:P(A;;FA;;;OW)", True),
        ("D:PAI(A;;FA;;;OW)", True),  # Windows adds "auto-inherited" when it writes the list
        ("D:AI(A;;FA;;;OW)", False),  # not protected: the folder's entries flow in
        ("D:PAI(A;;FA;;;OW)(A;;FA;;;SY)", False),  # SYSTEM too
        ("D:PAI(A;;FA;;;OW)(A;;0x1301bf;;;AU)", False),  # any signed-in user can modify
        ("D:PAI(A;;FR;;;OW)", False),  # the owner can only read
        ("D:PAI", False),  # nobody, not even the owner
    ],
)
def test_only_a_protected_owner_only_list_passes(sddl: str, owner_only: bool) -> None:
    assert is_owner_only(sddl) is owner_only


def test_the_owner_still_writes_and_reads_the_store(tmp_path) -> None:
    path = tmp_path / "store.sqlite"
    with connect(path) as conn:
        create_schema(conn)
        conn.execute("INSERT INTO devices (site_id, device_id) VALUES ('cairo', 'main')")
    conn.close()
    with connect(path) as conn:  # a second open keeps it owner-only and readable
        assert conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 1
    conn.close()


def test_an_in_memory_store_creates_no_file(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    connect(":memory:").close()
    assert list(tmp_path.iterdir()) == []
