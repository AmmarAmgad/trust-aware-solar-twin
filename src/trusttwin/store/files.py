"""Keep the store file writable by its owner only (SR-73, NFR-SEC-32; threat T-SUP-01).

Whoever can write the SQLite file can rewrite readings, trust states and decisions behind the
gateway's back. The schema's triggers (SR-58, SR-74) stop a buggy caller, not someone editing the
file, so the file itself must be closed to every account but the one that runs the system.
`trusttwin.store.connect` calls `restrict_to_owner` before SQLite opens the file, so the store is
never created with the folder's or the umask's looser defaults.

- **POSIX:** mode 0600 (read and write for the owner, nothing for group and others). A file that
  already exists is set to 0600 too; if it belongs to another account, `chmod` fails and so does
  `connect`. SQLite gives its journal and WAL files the database file's mode, so they follow.
- **Windows:** the mode bits only toggle "read-only", so the access list is set instead: a
  protected list (nothing inherited from the folder) whose one entry gives the file's owner full
  control, SDDL `D:P(A;;FA;;;OW)`. It replaces whatever list the file had, and is read back to
  check it took.

Limits, on both: an administrator (root) can always take the file over; that is the laptop's own
security, not the store's. On Windows the journal SQLite writes during a transaction gets the
folder's access list, not the file's, so keep the store in a folder only this account can write
(the default under the user's profile). A handle opened by another account in the moment between
creating the file and setting its list keeps its access until closed.
"""

import os
import sys
from pathlib import Path
from typing import Any

OWNER_ONLY_MODE = 0o600
OWNER_ONLY_SDDL = "D:P(A;;FA;;;OW)"  # protected DACL; one ACE: full access for OWNER RIGHTS


def restrict_to_owner(path: str | os.PathLike[str]) -> None:
    """Create `path` if missing and make it readable and writable by its owner only."""
    if sys.platform == "win32":
        Path(path).touch(exist_ok=True)
        _set_dacl(path, OWNER_ONLY_SDDL)
        found = file_dacl(path)
        if not is_owner_only(found):
            raise PermissionError(f"store file access list is {found}, not owner-only")
    else:
        # O_CREAT with 0600 creates it owner-only whatever the umask allows; fchmod tightens a
        # file that already existed (and fails for a file another account owns).
        fd = os.open(path, os.O_RDONLY | os.O_CREAT, OWNER_ONLY_MODE)
        try:
            os.fchmod(fd, OWNER_ONLY_MODE)
        finally:
            os.close(fd)


def is_owner_only(sddl: str) -> bool:
    """Whether an access list (SDDL) is protected and gives only the owner access.

    Windows adds the "auto-inherited" flag (`AI`) when it writes the list; it changes nothing about
    who has access, so `D:PAI(...)` and `D:P(...)` both pass. Any other entry fails.
    """
    return sddl in (OWNER_ONLY_SDDL, OWNER_ONLY_SDDL.replace("D:P", "D:PAI", 1))


def file_dacl(path: str | os.PathLike[str]) -> str:
    """The file's access list as SDDL (Windows only), for checking and for tests."""
    import ctypes
    from ctypes import wintypes

    advapi = _advapi32()
    dacl = ctypes.c_void_p()
    descriptor = ctypes.c_void_p()
    err = advapi.GetNamedSecurityInfoW(
        os.fspath(path),
        _SE_FILE_OBJECT,
        _DACL_SECURITY_INFORMATION,
        None,
        None,
        ctypes.byref(dacl),
        None,
        ctypes.byref(descriptor),
    )
    if err:
        raise ctypes.WinError(err)
    text = wintypes.LPWSTR()
    try:
        if not advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            descriptor, _SDDL_REVISION_1, _DACL_SECURITY_INFORMATION, ctypes.byref(text), None
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return text.value or ""
        finally:
            _local_free(text)
    finally:
        _local_free(descriptor)


_SE_FILE_OBJECT = 1
_DACL_SECURITY_INFORMATION = 0x00000004
_PROTECTED_DACL_SECURITY_INFORMATION = 0x80000000
_SDDL_REVISION_1 = 1


def _set_dacl(path: str | os.PathLike[str], sddl: str) -> None:
    """Replace the file's access list with the one in `sddl`, inheriting nothing."""
    import ctypes
    from ctypes import wintypes

    advapi = _advapi32()
    descriptor = ctypes.c_void_p()
    if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        sddl, _SDDL_REVISION_1, ctypes.byref(descriptor), None
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        present, defaulted = wintypes.BOOL(), wintypes.BOOL()
        dacl = ctypes.c_void_p()
        if not advapi.GetSecurityDescriptorDacl(
            descriptor, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        err = advapi.SetNamedSecurityInfoW(
            os.fspath(path),
            _SE_FILE_OBJECT,
            _DACL_SECURITY_INFORMATION | _PROTECTED_DACL_SECURITY_INFORMATION,
            None,
            None,
            dacl,
            None,
        )
        if err:
            raise ctypes.WinError(err)
    finally:
        _local_free(descriptor)


def _advapi32() -> Any:
    """advapi32 with the argument types set, so 64-bit pointers are passed whole (Windows only)."""
    import ctypes
    from ctypes import wintypes

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    ptr, out_ptr = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    advapi.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_int,
        wintypes.DWORD,
        out_ptr,
        out_ptr,
        out_ptr,
        out_ptr,
        out_ptr,
    ]
    advapi.GetNamedSecurityInfoW.restype = wintypes.DWORD
    advapi.SetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR,
        ctypes.c_int,
        wintypes.DWORD,
        ptr,
        ptr,
        ptr,
        ptr,
    ]
    advapi.SetNamedSecurityInfoW.restype = wintypes.DWORD
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        out_ptr,
        ctypes.POINTER(wintypes.ULONG),
    ]
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ptr,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(wintypes.ULONG),
    ]
    advapi.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype = wintypes.BOOL
    advapi.GetSecurityDescriptorDacl.argtypes = [
        ptr,
        ctypes.POINTER(wintypes.BOOL),
        out_ptr,
        ctypes.POINTER(wintypes.BOOL),
    ]
    advapi.GetSecurityDescriptorDacl.restype = wintypes.BOOL
    return advapi


def _local_free(handle: object) -> None:
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    kernel32.LocalFree(ctypes.cast(handle, ctypes.c_void_p))


__all__ = ["OWNER_ONLY_MODE", "OWNER_ONLY_SDDL", "file_dacl", "is_owner_only", "restrict_to_owner"]
