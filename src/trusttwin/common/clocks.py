"""Clock implementations (contract C3, P1.2).

- `SteppedClock`: simulated time that moves only when told, through a fixed list of step times (for
  a simulated day, the plant simulator's `PlantDay.times_ms`). Runs are reproducible because nothing
  here reads the wall clock.
- `SystemClock`: the computer's clock, for live runs. It is the one place in the product that reads
  the wall clock (hard rule 4); devices and the gateway get it through the `Clock` interface.

How simulated time maps to an emulated board's own clock (contract C17) is P1.8's, not this
module's.
"""

import time
from collections.abc import Iterable


class SteppedClock:
    """A C3 Clock over strictly increasing integer step times; `advance()` moves to the next one.

    Devices and the gateway can share one: they all live in the same time, and a reading signed at a
    step is checked against the same step.
    """

    __slots__ = ("_index", "_times")

    def __init__(self, times_ms: Iterable[int]) -> None:
        times = tuple(times_ms)
        if not times:
            raise ValueError("a SteppedClock needs at least one step time")
        for t in times:
            if type(t) is not int:
                raise TypeError(f"step times are int milliseconds, got {type(t).__name__}")
            if t < 0:
                raise ValueError(f"step times are milliseconds since 1970, got {t}")
        if any(b <= a for a, b in zip(times, times[1:], strict=False)):
            raise ValueError("step times must be strictly increasing")
        self._times = times
        self._index = 0

    @property
    def times_ms(self) -> tuple[int, ...]:
        return self._times

    @property
    def index(self) -> int:
        """Which step the clock is on (0 for the first)."""
        return self._index

    @property
    def finished(self) -> bool:
        """True on the last step: `advance()` would fail."""
        return self._index == len(self._times) - 1

    def now_ms(self) -> int:
        """The current step time, int milliseconds since 1970-01-01T00:00:00Z."""
        return self._times[self._index]

    def advance(self) -> int:
        """Move to the next step and return its time; `StopIteration` after the last one."""
        if self.finished:
            raise StopIteration("the clock is on its last step")
        self._index += 1
        return self._times[self._index]

    def __repr__(self) -> str:
        return f"SteppedClock(step {self._index + 1} of {len(self._times)}, now_ms={self.now_ms()})"


class SystemClock:
    """A C3 Clock that reads the computer's clock (UTC, int milliseconds, never a float)."""

    __slots__ = ()

    def now_ms(self) -> int:
        return time.time_ns() // 1_000_000

    def __repr__(self) -> str:
        return "SystemClock()"
