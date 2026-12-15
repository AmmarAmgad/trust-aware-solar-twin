"""The Verifier's settings: the timestamp window, the late limit and the devices it knows (P1.5).

Both come from the experiment config (contract C14), never from constants in the Verifier:

- `timestamp_window_s` (optional, default 5 s, message spec "Timestamp rule"): experiment 12 and
  the clock-shift runs (P3.6, P5.2) compare 5 s with 30 s on the same seeded data.
- `late_max_s` (optional, default 900 s = 15 min, message spec "Late readings"): how old a reading
  resent after a link loss may be and still be stored, marked late. Older ones are `stale`.
- `sites`: every site in the experiment has a main and a reference device. A message from any
  other identity is rejected as `unknown_device`, so a site left out of the config is not trusted.

The config arrives already loaded as a mapping. The gateway does not open files or parse YAML; the
experiment runner (P4.7) does, which keeps file access and its errors in one place. Only these two
keys are read: the rest of a C14 config belongs to other components and is left alone.

Settings are checked when built and frozen after, so a bad value fails at start-up instead of
quietly accepting or rejecting every message, and nothing can widen the window mid-run.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from trusttwin.common import DEVICE_IDS, DeviceIdentity

DEFAULT_WINDOW_S = 5
DEFAULT_WINDOW_MS = DEFAULT_WINDOW_S * 1_000
DEFAULT_LATE_MAX_S = 15 * 60
DEFAULT_LATE_MAX_MS = DEFAULT_LATE_MAX_S * 1_000


@dataclass(frozen=True, slots=True)
class VerifierConfig:
    """What the Verifier accepts: devices it knows, and how far `ts` may be from its Clock.

    A message is fresh when `now_ms - window_ms <= ts <= now_ms + window_ms`. An older one from the
    device's current boot may still be stored as late while `now_ms - ts <= late_max_ms`.
    """

    known_devices: frozenset[DeviceIdentity]
    window_ms: int = DEFAULT_WINDOW_MS
    late_max_ms: int = DEFAULT_LATE_MAX_MS

    def __post_init__(self) -> None:
        if not self.known_devices:
            raise ValueError("known_devices is empty: the Verifier would reject every message")
        if not all(isinstance(d, DeviceIdentity) for d in self.known_devices):
            raise ValueError("known_devices must hold DeviceIdentity values")
        if isinstance(self.window_ms, bool) or not isinstance(self.window_ms, int):
            raise ValueError(f"window_ms must be an int, got {self.window_ms!r}")
        if self.window_ms <= 0:
            raise ValueError(f"window_ms must be positive, got {self.window_ms}")
        if isinstance(self.late_max_ms, bool) or not isinstance(self.late_max_ms, int):
            raise ValueError(f"late_max_ms must be an int, got {self.late_max_ms!r}")
        if self.late_max_ms < self.window_ms:
            raise ValueError(
                f"late_max_ms ({self.late_max_ms}) must be at least window_ms ({self.window_ms})"
            )

    @classmethod
    def from_experiment(cls, config: Mapping[str, Any]) -> "VerifierConfig":
        """Build from a loaded C14 config: `sites`, `timestamp_window_s` and `late_max_s`."""
        sites = _sites(config.get("sites"))
        known = frozenset(DeviceIdentity(site, device) for site in sites for device in DEVICE_IDS)
        window_s = config.get("timestamp_window_s", DEFAULT_WINDOW_S)
        late_max_s = config.get("late_max_s", DEFAULT_LATE_MAX_S)
        return cls(
            known_devices=known,
            window_ms=_seconds_ms("timestamp_window_s", window_s),
            late_max_ms=_seconds_ms("late_max_s", late_max_s),
        )

    def knows(self, identity: DeviceIdentity) -> bool:
        """True when `identity` is one of this experiment's devices."""
        return identity in self.known_devices


def _sites(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"sites must be a non-empty list of site names, got {value!r}")
    for site in value:
        if not isinstance(site, str):
            raise ValueError(f"sites must hold site names, got {site!r}")
        try:
            DeviceIdentity(site, DEVICE_IDS[0])  # the same name rule as every identity
        except ValueError as err:
            raise ValueError(f"sites has an invalid site name {site!r}: {err}") from err
    if len(set(value)) != len(value):
        raise ValueError(f"sites lists a site twice: {value!r}")
    return tuple(value)


def _seconds_ms(key: str, seconds: object) -> int:
    # bool is an int in Python; `timestamp_window_s: true` is a typo, not one second.
    if isinstance(seconds, bool) or not isinstance(seconds, int | float):
        raise ValueError(f"{key} must be a number of seconds, got {seconds!r}")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"{key} must be positive and finite, got {seconds!r}")
    milliseconds = round(seconds * 1_000)
    if milliseconds <= 0:
        raise ValueError(f"{key} {seconds!r} is under a millisecond")
    return milliseconds


__all__ = [
    "DEFAULT_LATE_MAX_MS",
    "DEFAULT_LATE_MAX_S",
    "DEFAULT_WINDOW_MS",
    "DEFAULT_WINDOW_S",
    "VerifierConfig",
]
