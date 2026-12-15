"""Shared contracts used by every component.

- Message format v1 and signing (contract C1): drafted in P0.3, built in P1.1. `message.py`.
- KeyProvider (C2): one key per device identity, main and reference never share; defined in P0.7
  (`keys.py`). P1.2's development implementation reads environment variables (`env_keys.py`).
- Sensor and Clock (C3): defined in P0.7 (`sensing.py`). P1.2's implementations: `clocks.py`
  (`SteppedClock`, `SystemClock`) and `sim_sensor.py` (`SimulatedSensor`).
- Trust state and gate (C9): defined in P0.7, score built in P3.4. `trust.py`.
- Device identity (site and device), used by all of the above. `identity.py`.

Real hardware replaces the simulated implementations in P6 without changing these interfaces.
"""

from trusttwin.common.clocks import SteppedClock, SystemClock
from trusttwin.common.env_keys import EnvKeyProvider, KeyLoadError, key_variable, load_key_providers
from trusttwin.common.identity import DEVICE_IDS, DeviceIdentity
from trusttwin.common.keys import KeyProvider
from trusttwin.common.message import Message, MessageError, new_boot_id, parse, sign, verify
from trusttwin.common.sensing import Clock, Sensor, SensorSample
from trusttwin.common.sim_sensor import SimulatedSensor
from trusttwin.common.trust import (
    TrustAssessment,
    TrustState,
    TrustThresholds,
    classify_trust,
    trust_gate,
)

__all__ = [
    "DEVICE_IDS",
    "Clock",
    "DeviceIdentity",
    "EnvKeyProvider",
    "KeyLoadError",
    "KeyProvider",
    "Message",
    "MessageError",
    "Sensor",
    "SensorSample",
    "SimulatedSensor",
    "SteppedClock",
    "SystemClock",
    "TrustAssessment",
    "TrustState",
    "TrustThresholds",
    "classify_trust",
    "key_variable",
    "load_key_providers",
    "new_boot_id",
    "parse",
    "sign",
    "trust_gate",
    "verify",
]
