"""A simulated Sensor over the plant simulator's readings (contract C3, P1.2).

`SimulatedSensor(day.sample, identity, clock, day.times_ms)` reads what the plant simulator (P1.3)
says this device's sensors show at the clock's current time. It takes the lookup as a function, so
`trusttwin.common` does not import the simulator (the import rules in `docs/architecture.md`), and a
fault-injecting simulator (P2.4) or a recorded run can be plugged in the same way.

Between two steps it holds the last step's reading, as a real sensor would still show the last
value it measured; P1.3 left that choice to P1.2. Before the first step, and more than one step
after the last, there is no reading: that is an error rather than an invented value.

Missing values: C3 has no field for "missing", so a sensor that did not answer reports NaN (the
convention P1.4 chose; P1.4's devices then skip the reading). The simulator's values pass through
unchanged, NaN included, so the devices see exactly what the simulator produced.
"""

from bisect import bisect_right
from collections.abc import Callable, Iterable

from trusttwin.common.identity import DeviceIdentity
from trusttwin.common.sensing import Clock, SensorSample

SampleLookup = Callable[[DeviceIdentity, int], SensorSample]


class SimulatedSensor:
    """A C3 Sensor for one device: the lookup's sample at the latest step not after the clock."""

    __slots__ = ("_clock", "_end", "_identity", "_lookup", "_times")

    def __init__(
        self,
        lookup: SampleLookup,
        identity: DeviceIdentity,
        clock: Clock,
        times_ms: Iterable[int],
    ) -> None:
        times = tuple(times_ms)
        if not times:
            raise ValueError("a SimulatedSensor needs at least one step time")
        if any(b <= a for a, b in zip(times, times[1:], strict=False)):
            raise ValueError("step times must be strictly increasing")
        self._lookup = lookup
        self._identity = identity
        self._clock = clock
        self._times = times
        # The last step's reading stands for one step, like every other step.
        last_step = times[-1] - times[-2] if len(times) > 1 else 1
        self._end = times[-1] + last_step

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def read(self) -> SensorSample:
        """The reading at the clock's time, holding the last step until the next one."""
        now = self._clock.now_ms()
        k = bisect_right(self._times, now) - 1
        if k < 0:
            raise LookupError(
                f"{self._identity}: no reading before the first step ({now} < {self._times[0]})"
            )
        if now >= self._end:
            raise LookupError(f"{self._identity}: no reading after the run ends ({now})")
        sample = self._lookup(self._identity, self._times[k])
        if not isinstance(sample, SensorSample):
            raise TypeError(f"the lookup returned {type(sample).__name__}, not a SensorSample")
        return sample

    def __repr__(self) -> str:
        return f"SimulatedSensor(identity={self._identity}, steps={len(self._times)})"
