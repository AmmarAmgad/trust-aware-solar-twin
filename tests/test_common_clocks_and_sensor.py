"""SteppedClock, SystemClock and SimulatedSensor (contract C3, P1.2).

Every position a clock time can take relative to the step grid is swept: before the first step, on
each step, between steps, on the last step, inside and past the last step's span.
"""

import math
import time

import pytest
from contract_checks import check_clock, check_sensor

from trusttwin.common import (
    Clock,
    DeviceIdentity,
    Sensor,
    SensorSample,
    SimulatedSensor,
    SteppedClock,
    SystemClock,
)

MAIN = DeviceIdentity("cairo", "main")
REF = DeviceIdentity("cairo", "reference")
T0 = 1_687_046_400_000  # 2023-06-18 00:00 UTC
STEP = 600_000
TIMES = tuple(T0 + k * STEP for k in range(5))


class SettableClock:
    def __init__(self, now: int) -> None:
        self.now = now

    def now_ms(self) -> int:
        return self.now


def lookup(identity: DeviceIdentity, ts_ms: int) -> SensorSample:
    """A sample that encodes who asked and for which step, so tests see what was looked up."""
    k = TIMES.index(ts_ms)  # raises like PlantDay for a non-step time
    base = 1.0 if identity.device_id == "main" else 100.0
    return SensorSample(voltage_v=base + k, current_a=float(k), power_w=0.5 * k, temperature_c=20.0)


# --- SteppedClock ------------------------------------------------------------------------------


def test_stepped_clock_meets_c3() -> None:
    clock = SteppedClock(TIMES)
    check_clock(clock)
    assert isinstance(clock, Clock)


def test_stepped_clock_walks_every_step_then_stops() -> None:
    clock = SteppedClock(TIMES)
    seen = [clock.now_ms()]
    while not clock.finished:
        seen.append(clock.advance())
        assert clock.now_ms() == seen[-1]
    assert tuple(seen) == TIMES
    assert clock.index == len(TIMES) - 1
    with pytest.raises(StopIteration):
        clock.advance()
    assert clock.now_ms() == TIMES[-1]


def test_stepped_clock_never_moves_by_itself() -> None:
    clock = SteppedClock(TIMES)
    assert {clock.now_ms() for _ in range(100)} == {TIMES[0]}


def test_one_step_clock_is_finished_at_once() -> None:
    clock = SteppedClock([T0])
    assert clock.finished and clock.now_ms() == T0


@pytest.mark.parametrize(
    ("times", "error"),
    [
        ([], ValueError),
        ([T0, T0], ValueError),
        ([T0 + 1, T0], ValueError),
        ([T0, T0 + STEP, T0 + STEP], ValueError),
        ([-1], ValueError),
        ([float(T0)], TypeError),
        ([True], TypeError),
        (["1"], TypeError),
    ],
    ids=["empty", "repeat", "backwards", "repeat-later", "negative", "float", "bool", "text"],
)
def test_stepped_clock_refuses_bad_step_times(times: list[object], error: type) -> None:
    with pytest.raises(error):
        SteppedClock(times)  # type: ignore[arg-type]


def test_stepped_clock_takes_any_iterable_once() -> None:
    clock = SteppedClock(iter(TIMES))
    assert clock.times_ms == TIMES


def test_stepped_clock_repr_shows_where_it_is() -> None:
    clock = SteppedClock(TIMES)
    clock.advance()
    assert "step 2 of 5" in repr(clock)


# --- SystemClock -------------------------------------------------------------------------------


def test_system_clock_meets_c3_and_is_close_to_the_wall_clock() -> None:
    clock = SystemClock()
    check_clock(clock)
    before = time.time_ns() // 1_000_000
    now = clock.now_ms()
    after = time.time_ns() // 1_000_000
    assert before <= now <= after


def test_system_clock_does_not_go_backwards_in_a_short_run() -> None:
    clock = SystemClock()
    readings = [clock.now_ms() for _ in range(1000)]
    assert all(type(t) is int for t in readings)
    assert readings == sorted(readings)


# --- SimulatedSensor ---------------------------------------------------------------------------


def test_simulated_sensor_meets_c3() -> None:
    sensor = SimulatedSensor(lookup, MAIN, SteppedClock(TIMES), TIMES)
    check_sensor(sensor)
    assert isinstance(sensor, Sensor)


def test_sensor_follows_a_stepped_clock_through_every_step() -> None:
    clock = SteppedClock(TIMES)
    sensor = SimulatedSensor(lookup, MAIN, clock, TIMES)
    seen = [sensor.read()]
    while not clock.finished:
        clock.advance()
        seen.append(sensor.read())
    assert seen == [lookup(MAIN, t) for t in TIMES]


def test_main_and_reference_read_their_own_values() -> None:
    clock = SteppedClock(TIMES)
    main = SimulatedSensor(lookup, MAIN, clock, TIMES)
    ref = SimulatedSensor(lookup, REF, clock, TIMES)
    assert main.read() == lookup(MAIN, T0)
    assert ref.read() == lookup(REF, T0)
    assert main.read() != ref.read()


@pytest.mark.parametrize(
    ("now", "step"),
    [
        (T0, 0),
        (T0 + 1, 0),
        (T0 + STEP - 1, 0),
        (T0 + STEP, 1),
        (T0 + 2 * STEP + STEP // 2, 2),
        (TIMES[-1], 4),
        (TIMES[-1] + STEP - 1, 4),
    ],
    ids=["first", "just-after-first", "just-before-second", "second", "mid", "last", "end-of-last"],
)
def test_between_steps_the_last_step_is_held(now: int, step: int) -> None:
    sensor = SimulatedSensor(lookup, MAIN, SettableClock(now), TIMES)
    assert sensor.read() == lookup(MAIN, TIMES[step])


@pytest.mark.parametrize(
    "now",
    [0, T0 - 1, TIMES[-1] + STEP, TIMES[-1] + 10 * STEP],
    ids=["epoch", "just-before-first", "one-step-after-last", "long-after"],
)
def test_outside_the_run_there_is_no_reading(now: int) -> None:
    sensor = SimulatedSensor(lookup, MAIN, SettableClock(now), TIMES)
    with pytest.raises(LookupError):
        sensor.read()


def test_a_one_step_run_reads_only_at_that_step() -> None:
    clock = SettableClock(T0)
    sensor = SimulatedSensor(lambda i, t: lookup(i, TIMES[0]), MAIN, clock, [T0])
    assert sensor.read() == lookup(MAIN, T0)
    clock.now = T0 + 1
    with pytest.raises(LookupError):
        sensor.read()


def test_missing_values_pass_through_as_nan() -> None:
    # C3 has no "missing" field; P1.4's devices treat NaN as missing and skip the reading.
    nan = SensorSample(voltage_v=math.nan, current_a=1.0, power_w=1.0, temperature_c=20.0)
    sensor = SimulatedSensor(lambda i, t: nan, MAIN, SettableClock(T0), TIMES)
    assert math.isnan(sensor.read().voltage_v)


def test_a_lookup_that_returns_something_else_is_an_error() -> None:
    sensor = SimulatedSensor(lambda i, t: (1.0, 2.0), MAIN, SettableClock(T0), TIMES)  # type: ignore[arg-type,return-value]
    with pytest.raises(TypeError):
        sensor.read()


def test_lookup_errors_are_not_hidden() -> None:
    def broken(identity: DeviceIdentity, ts_ms: int) -> SensorSample:
        raise KeyError(ts_ms)

    sensor = SimulatedSensor(broken, MAIN, SettableClock(T0), TIMES)
    with pytest.raises(KeyError):
        sensor.read()


@pytest.mark.parametrize(
    "times", [[], [T0, T0], [T0 + 1, T0]], ids=["empty", "repeat", "backwards"]
)
def test_simulated_sensor_refuses_bad_step_times(times: list[int]) -> None:
    with pytest.raises(ValueError):
        SimulatedSensor(lookup, MAIN, SettableClock(T0), times)
