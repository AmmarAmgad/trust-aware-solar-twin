"""Sensor and Clock: readings and time without hardware (contract C3, owner P0.7, built in P1.2).

Devices and the gateway get their readings and their time through these two interfaces, never from
hardware or the wall clock directly (hard rule 4). The plant simulator, the Python devices, the
emulated ESP32 boards and the real boards in P6 each provide their own implementation, so swapping
one for another changes nothing that calls them.
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class SensorSample:
    """One panel reading: voltage, current, power and panel temperature, units in the names.

    `power_w` is the power the sensor itself reports (the INA226's power register), not V x I
    computed here. A real sensor fault happens before the INA226 multiplies, so V, I and P stay
    consistent; a forged or corrupted field does not. That consistency check (physics spec §8.4,
    §9.4, open question Q12) only works if the reported power travels with the reading.

    No range or consistency checks here on purpose: a broken or attacked sensor produces odd
    values, and those must reach the detectors to be diagnosed, not vanish at construction. The
    field names are aligned with the measurement fields of message format v1 (C1, P0.3).
    """

    voltage_v: float
    current_a: float
    power_w: float
    temperature_c: float


@runtime_checkable
class Sensor(Protocol):
    """A panel's sensors (INA226 voltage and current, DS18B20 temperature, or a simulation)."""

    def read(self) -> SensorSample:
        """Take one reading now."""
        ...


@runtime_checkable
class Clock(Protocol):
    """The time a device or the gateway believes it is.

    Milliseconds since the Unix epoch in UTC, as an `int`: exact (no float rounding in a signed
    timestamp), cheap on an ESP32, and stored as an SQLite INTEGER. A simulated clock can run
    faster than real time or be shifted by a clock attack; callers do not need to know which.
    """

    def now_ms(self) -> int:
        """Current time in integer milliseconds since 1970-01-01T00:00:00Z."""
        ...
