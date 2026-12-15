"""KeyProvider over development keys in environment variables (contract C2, P1.2).

Each device identity has its own variable, `TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>`, for example
`TRUSTTWIN_DEV_KEY_CAIRO_MAIN`. The key is the variable's text as UTF-8 bytes: the emulated boards'
`SIM-ONLY-NOT-A-REAL-KEY-...` placeholders (P0.8, `sim_keys.h`) are used the same way by the
firmware, so the Python side and the boards sign with the same bytes without any conversion.

Why it is built this way:

- **The key is never stored.** The provider keeps a keyed HMAC object and copies it for each MAC, so
  there is no attribute holding the key to print, log or pickle (hard rule 2). Pickling and copying
  are refused, so the key cannot leave the process through them either.
- **It fails closed at start-up.** A missing, empty, padded, quoted or short value is an error that
  names the variable and never shows the value. There is no default or shared key (hard rule 3).
- **Two identities with one key refuse to load** (threat model SR-32). The check compares the MAC of
  one fixed text, so even the check never holds two keys side by side.

Real boards get their keys by provisioning in P6.4; this module is for development and simulation.
"""

import hashlib
import hmac
import os
from collections.abc import Iterable, Mapping
from typing import NoReturn

from trusttwin.common.identity import DeviceIdentity

VARIABLE_PREFIX = "TRUSTTWIN_DEV_KEY_"
# 16 bytes is the shortest key we accept: HMAC-SHA256 takes any length, but a shorter value is
# almost certainly a typo or a stand-in, not a key. The firmware placeholders are 45+ bytes.
MIN_KEY_BYTES = 16

# Signed by every provider to compare keys without holding two of them. It can never pass for a
# reading: the signed part of a message v1 always starts with `v=1`.
_KEY_PROBE = b"trusttwin.common.env_keys: are two keys the same?"


class KeyLoadError(ValueError):
    """A development key could not be loaded. The message names the variable, never the value."""


def key_variable(identity: DeviceIdentity) -> str:
    """The environment variable that holds `identity`'s development key."""
    site = identity.site_id.upper().replace("-", "_")
    return f"{VARIABLE_PREFIX}{site}_{identity.device_id.upper()}"


class EnvKeyProvider:
    """Signs for one device identity with the key in its environment variable (C2)."""

    __slots__ = ("_hmac", "_identity", "_variable")

    def __init__(self, identity: DeviceIdentity, environ: Mapping[str, str] | None = None) -> None:
        variable = key_variable(identity)
        key = _read_key(variable, os.environ if environ is None else environ)
        object.__setattr__(self, "_identity", identity)
        object.__setattr__(self, "_variable", variable)
        object.__setattr__(self, "_hmac", hmac.new(key, digestmod=hashlib.sha256))
        del key

    @property
    def identity(self) -> DeviceIdentity:
        """The one device this provider's key belongs to."""
        return self._identity

    @property
    def variable(self) -> str:
        """The name of the variable the key came from (never its value)."""
        return self._variable

    def mac(self, data: bytes) -> bytes:
        """HMAC-SHA256 of `data` under this device's key (32 bytes)."""
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError(f"mac() takes bytes, not {type(data).__name__}")
        h = self._hmac.copy()
        h.update(data)
        return h.digest()

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is read-only")

    def __repr__(self) -> str:
        return f"EnvKeyProvider(identity={self._identity}, variable={self._variable})"

    def __reduce_ex__(self, protocol: object) -> NoReturn:
        raise TypeError("an EnvKeyProvider cannot be pickled or copied: it would carry a key")

    def __copy__(self) -> NoReturn:
        raise TypeError("an EnvKeyProvider cannot be copied: make a new one for the identity")

    def __deepcopy__(self, memo: object) -> NoReturn:
        raise TypeError("an EnvKeyProvider cannot be copied: make a new one for the identity")


def load_key_providers(
    identities: Iterable[DeviceIdentity], environ: Mapping[str, str] | None = None
) -> dict[DeviceIdentity, EnvKeyProvider]:
    """One provider per identity, in the order given, or `KeyLoadError` before anything starts.

    Refuses an identity listed twice, two identities whose variables have the same name, any value
    `EnvKeyProvider` refuses, and two identities that hold the same key (SR-32, hard rule 3).
    """
    env = os.environ if environ is None else environ
    providers: dict[DeviceIdentity, EnvKeyProvider] = {}
    by_variable: dict[str, DeviceIdentity] = {}
    by_key: dict[bytes, EnvKeyProvider] = {}
    for identity in identities:
        if identity in providers:
            raise KeyLoadError(f"{identity} is listed twice")
        variable = key_variable(identity)
        other = by_variable.setdefault(variable, identity)
        if other != identity:
            raise KeyLoadError(f"{other} and {identity} would read the same variable {variable}")
        provider = EnvKeyProvider(identity, env)
        twin = by_key.setdefault(provider.mac(_KEY_PROBE), provider)
        if twin is not provider:
            raise KeyLoadError(
                f"{twin.variable} and {variable} hold the same key; "
                "every device needs its own (main and reference never share one)"
            )
        providers[identity] = provider
    return providers


def _read_key(variable: str, environ: Mapping[str, str]) -> bytes:
    value = environ.get(variable)
    if value is None:
        _refuse(variable, "is not set")
    if not value.strip():
        _refuse(variable, "is empty")
    if value != value.strip():
        _refuse(variable, "has spaces or a line break around the key; remove them")
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        _refuse(variable, "is wrapped in quotes; set the key without them")
    key = value.encode("utf-8")
    if len(key) < MIN_KEY_BYTES:
        _refuse(variable, f"is shorter than {MIN_KEY_BYTES} bytes")
    return key


def _refuse(variable: str, problem: str) -> NoReturn:
    # `from None`: no chained exception that could carry the value along.
    raise KeyLoadError(f"development key {variable} {problem} (see .env.example)") from None
