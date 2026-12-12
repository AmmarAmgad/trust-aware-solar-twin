"""Who a device is: a site and a device within it (used by contracts C2, C4 and C9).

Every key, reading, trust state and approval belongs to exactly one device identity. Keeping it a
small immutable value, rather than a free string like "cairo-main", means main and reference can
never be confused by a typo, and an identity can be a dict key or a database key without parsing.
"""

import re
from dataclasses import dataclass

# The two nodes of each site. Their names follow the message-spec draft (C1, P0.3); if P0.3 renames
# them, this tuple changes with it.
DEVICE_IDS: tuple[str, ...] = ("main", "reference")

# Lowercase names such as `cairo`, `aswan`, `alexandria` (the C14 config names). The pattern keeps
# site ids safe to use in MQTT topics, file names and SQL without quoting.
_SITE_ID = re.compile(r"[a-z][a-z0-9_-]*")


@dataclass(frozen=True, slots=True)
class DeviceIdentity:
    """One device: `site_id` (for example `cairo`) and `device_id` (`main` or `reference`)."""

    site_id: str
    device_id: str

    def __post_init__(self) -> None:
        if not _SITE_ID.fullmatch(self.site_id):
            raise ValueError(f"site_id must be a lowercase name like 'cairo', got {self.site_id!r}")
        if self.device_id not in DEVICE_IDS:
            raise ValueError(f"device_id must be one of {DEVICE_IDS}, got {self.device_id!r}")

    def __str__(self) -> str:
        return f"{self.site_id}/{self.device_id}"
