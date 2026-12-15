"""The link-drop buffer: signed messages waiting for the broker (P1.4).

Messages leave in the order they were signed and byte for byte as they were signed, so each keeps
its original `seq` and `ts`. Order matters to the gateway: the Verifier quarantines a message whose
`seq` is below the last one it accepted as `replay` (P1.5).

The buffer is bounded, as memory is on a real board. When it is full the oldest message goes: it is
the closest to falling outside the Verifier's time window anyway, and the gap in `seq` shows the
loss.
"""

from collections import deque
from collections.abc import Callable


class Outbox:
    """Signed payloads in the order they must leave; holds at most `size`."""

    def __init__(self, size: int) -> None:
        if size < 1:
            raise ValueError("an outbox must hold at least 1 message")
        self._size = size
        self._waiting: deque[bytes] = deque()
        self.dropped = 0  # messages lost because the buffer was full

    def __len__(self) -> int:
        return len(self._waiting)

    def add(self, payload: bytes) -> None:
        """Queue `payload` behind the others, dropping the oldest if there is no room."""
        if len(self._waiting) == self._size:
            self._waiting.popleft()
            self.dropped += 1
        self._waiting.append(payload)

    def send_with(self, send: Callable[[bytes], bool]) -> int:
        """Send from the oldest until empty or `send` returns False; returns how many left.

        A message is removed only after `send` accepted it, so a failure, or an exception, leaves it
        first in line and nothing overtakes it.
        """
        sent = 0
        while self._waiting and send(self._waiting[0]):
            self._waiting.popleft()
            sent += 1
        return sent
