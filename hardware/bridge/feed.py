"""The hardware bridge feed (contract C17, docs/design/hardware-bridge.md, task P1.8).

Pure functions, no processes and no network: how a simulated day becomes the timed lines an emulated
board's sensors follow, and how a reading that came back is compared with what was fed.

The feed carries the simulator's *true* values (`PlantDay.truth`), not its sensor readings: the
emulated INA226 and DS18B20 quantise by themselves, and the simulator's calibration errors on top
would count the sensors twice. The one thing added here is the panel's thermal lag, which physics
§11.2 places between the panel's back and the DS18B20; it belongs to the panel, not to the chip.

Nothing here reads `labels/` (hard rule 1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from trusttwin.common import DeviceIdentity, SensorSample
from trusttwin.simulator.plant import PlantDay
from trusttwin.simulator.sensors import first_order_lag

INA226_AT = "0:0x40"  # I2C bus and address, as sim.py wires it
ONEWIRE_PIN = 4  # TT_ONEWIRE_PIN in the firmware
# A board whose reading falls this close to a step change (in its own seconds) may still report the
# neighbouring step: the INA226 averages for 35 ms and the clock comes over the network.
EDGE_S = 0.06


@dataclass(frozen=True, slots=True)
class TimeMap:
    """Simulated time against a board's time since power-on (C17): `epoch_ms + scale * t`."""

    epoch_ms: int
    scale: int = 1

    def __post_init__(self) -> None:
        if self.scale < 1 or self.epoch_ms <= 0:
            raise ValueError("the time map needs a positive epoch and a scale of 1 or more")

    def simulated_ms(self, board_s: float) -> int:
        return self.epoch_ms + round(board_s * 1000 * self.scale)

    def board_s(self, simulated_ms: int) -> float:
        return (simulated_ms - self.epoch_ms) / 1000 / self.scale


@dataclass(frozen=True, slots=True)
class Fed:
    """What one board's sensors are given during one simulated step."""

    voltage_v: float
    current_a: float
    temperature_c: float


@dataclass(frozen=True, slots=True)
class Feed:
    """One board's day: the value of every step, and the constants needed to send and check it."""

    times_ms: tuple[int, ...]
    values: tuple[Fed, ...]
    shunt_ohm: float
    current_lsb_a: float
    voltage_lsb_v: float
    temperature_lsb_c: float

    @property
    def step_ms(self) -> int:
        return self.times_ms[1] - self.times_ms[0]

    def step_at(self, simulated_ms: float) -> int | None:
        """The step that covers a simulated time, or None outside the day."""
        k = math.floor((simulated_ms - self.times_ms[0]) / self.step_ms)
        return k if 0 <= k < len(self.times_ms) else None


def feed_for(day: PlantDay, identity: DeviceIdentity) -> Feed:
    """The values one board's sensors see over the day, inside what the parts can measure."""
    if len(day.times_ms) < 2:
        raise ValueError("a feed needs a day of at least two steps")
    truth = [day.truth(identity, t) for t in day.times_ms]
    ina, ds = day.plant.sensors.ina226, day.plant.sensors.ds18b20
    shunt = day.plant.shunt_ohm(identity.device_id)
    full_scale = ina.shunt_full_scale_v / shunt
    back = np.array([s.back_temp_c for s in truth])
    lagged = first_order_lag(back, ds.time_constant_s, day.experiment.timestep_s)
    values = tuple(
        Fed(
            voltage_v=min(max(s.voltage_v, 0.0), ina.bus_full_scale_v),
            current_a=min(max(s.current_a, -full_scale), full_scale),
            temperature_c=float(t),
        )
        for s, t in zip(truth, lagged, strict=True)
    )
    return Feed(
        times_ms=day.times_ms,
        values=values,
        shunt_ohm=shunt,
        current_lsb_a=ina.shunt_lsb_v / shunt,
        voltage_lsb_v=ina.bus_lsb_v,
        temperature_lsb_c=ds.resolution_c,
    )


def script_lines(feed: Feed, time_map: TimeMap) -> list[str]:
    """esp32sim `--script` lines (patch 0004): both sensors, at power-on and at every step after it.

    A board that powers on before the day begins sees the first step's values until then; after the
    last step they stay.
    """
    start = max(feed.step_at(time_map.epoch_ms) or 0, 0)
    if time_map.epoch_ms >= feed.times_ms[-1] + feed.step_ms:
        raise ValueError("the board would power on after the simulated day has ended")
    lines = []
    for k in range(start, len(feed.times_ms)):
        at = 0.0 if k == start else time_map.board_s(feed.times_ms[k])
        fed = feed.values[k]
        shunt_mv = fed.current_a * feed.shunt_ohm * 1000
        lines.append(f"{at:.6f} ina226 {INA226_AT} {fed.voltage_v:.6f} {shunt_mv:.6f}")
        lines.append(f"{at:.6f} ds18b20 {ONEWIRE_PIN} {round(fed.temperature_c * 100)}")
    return lines


def differences(feed: Feed, k: int, sample: SensorSample) -> dict[str, str]:
    """What in `sample` is further from step `k` than the sensors and the message can explain.

    The allowance is half a step of the sensor plus half of the message's last digit (C1: 3
    decimals, 2 for temperature). Power is the INA226's own product of its rounded current and
    voltage, cut to 25 current steps, so its allowance follows from theirs. Empty means a match.
    """
    fed = feed.values[k]
    tol_v = feed.voltage_lsb_v / 2 + 0.0005
    tol_i = feed.current_lsb_a / 2 + 0.0005
    # + 0.005: the feed itself is in hundredths of a degree.
    tol_t = feed.temperature_lsb_c / 2 + 0.005 + 0.005
    power = abs(fed.voltage_v * fed.current_a)
    tol_p = (
        25 * feed.current_lsb_a
        + fed.voltage_v * feed.current_lsb_a / 2
        + abs(fed.current_a) * feed.voltage_lsb_v / 2
        + 0.0005
    )
    checks = {
        "voltage_v": (sample.voltage_v, fed.voltage_v, tol_v),
        "current_a": (sample.current_a, fed.current_a, tol_i),
        "power_w": (sample.power_w, power, tol_p),
        "temperature_c": (sample.temperature_c, fed.temperature_c, tol_t),
    }
    return {
        name: f"{got:g} instead of {want:.6g} (allowed {tol:.2g})"
        for name, (got, want, tol) in checks.items()
        if not abs(got - want) <= tol + 1e-9  # a missing value is NaN and never matches
    }


@dataclass(frozen=True, slots=True)
class Match:
    """How one stored reading compares with the feed."""

    step: int | None  # None: outside the simulated day, nothing to compare with
    problems: dict[str, str]
    at_edge: bool = False  # within EDGE_S of a step change, where either step is right


def match(feed: Feed, time_map: TimeMap, ts_ms: int, sample: SensorSample) -> Match:
    """Compare a reading with the step its `ts` falls in."""
    k = feed.step_at(ts_ms)
    if k is None:
        return Match(None, {})
    problems = differences(feed, k, sample)
    if problems:
        margin = EDGE_S * 1000 * time_map.scale
        for near in {feed.step_at(ts_ms - margin), feed.step_at(ts_ms + margin)} - {k, None}:
            # Value by value: the change can fall between reading one sensor and the next.
            other = differences(feed, near, sample)
            if not problems.keys() & other.keys():
                return Match(k, {}, at_edge=True)
    return Match(k, problems)
