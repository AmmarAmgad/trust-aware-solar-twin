"""KeyProvider: signing keys per device identity (contract C2, owner P0.7, built in P1.2).

The provider computes the MAC itself instead of handing out the key. A device signs with
`provider.mac(canonical_bytes)`; the Verifier computes the same MAC with that device's provider and
compares it with `hmac.compare_digest`. Code that never holds the key cannot log it, print it or
put it in an exception (hard rule 2), so the rule is enforced by the shape of the interface rather
than by every caller remembering it.

Rules every implementation follows (checked by `tests/contract_checks.py`):

- MACs are HMAC-SHA256 (32 bytes) over the bytes given; what those bytes are is the canonical
  string of message format v1 (C1, P0.3).
- One instance per device identity. Main and reference never share a key or an instance, and there
  is no shared or default key (hard rule 3).
- The key never appears in `repr`, `str`, exceptions or logs.
- Where the key comes from is the implementation's business: environment variables in development
  (P1.2), per-board provisioning on real hardware (P6.4). Callers never pass a key or a key path.
"""

from typing import Protocol, runtime_checkable

from trusttwin.common.identity import DeviceIdentity


@runtime_checkable
class KeyProvider(Protocol):
    """Signs bytes for one device identity without ever revealing its key."""

    @property
    def identity(self) -> DeviceIdentity:
        """The one device this provider's key belongs to."""
        ...

    def mac(self, data: bytes) -> bytes:
        """HMAC-SHA256 of `data` under this device's key (32 bytes)."""
        ...
