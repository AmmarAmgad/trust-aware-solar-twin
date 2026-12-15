"""One virtual ESP32 device: read the sensor, sign the reading, publish it (P1.4).

It behaves as the firmware does (P0.8), so the gateway cannot tell which one sent a message: a
value the sensor could not give is sent empty, never filled in (C1 "Missing measurements"), and
`seq` is never used twice. The difference
is the outbox, which keeps messages while the link is down.

The device has no timer: whoever runs it calls `step` once per reading. That lets a simulated day
run in seconds. Its sensor, clock and key come from outside through the shared interfaces, so it
never touches hardware, the wall clock or a key (hard rules 2 and 4).
"""

import logging

from trusttwin.common import (
    Clock,
    DeviceIdentity,
    KeyProvider,
    Message,
    Sensor,
    new_boot_id,
    sign,
)
from trusttwin.devices.mqtt import Publisher
from trusttwin.devices.outbox import Outbox

# Waiting messages are small (about 220 bytes), so this is a limit on age, not memory.
DEFAULT_OUTBOX_SIZE = 60

_log = logging.getLogger(__name__)


class VirtualDevice:
    """One boot of one device. A restart is a new object: new `boot_id`, `seq` from 1 and nothing
    waiting, as on a board that loses its memory."""

    def __init__(
        self,
        provider: KeyProvider,
        sensor: Sensor,
        clock: Clock,
        publisher: Publisher,
        *,
        outbox_size: int = DEFAULT_OUTBOX_SIZE,
    ) -> None:
        if publisher.identity != provider.identity:
            raise ValueError("the publisher belongs to another device than the key provider")
        self._provider = provider
        self._sensor = sensor
        self._clock = clock
        self._publisher = publisher
        self._outbox = Outbox(outbox_size)
        self._boot_id = new_boot_id()
        self._seq = 0
        self._link_up = True
        self.incomplete = 0  # readings sent with a missing value (sent empty, never filled in)

    @property
    def identity(self) -> DeviceIdentity:
        return self._provider.identity

    @property
    def buffered(self) -> int:
        """Messages waiting for the link."""
        return len(self._outbox)

    @property
    def dropped(self) -> int:
        """Messages lost because the link was down for too long."""
        return self._outbox.dropped

    def step(self) -> None:
        """Take one reading now, sign it and send it after anything still waiting."""
        ts = self._clock.now_ms()
        sample = self._sensor.read()
        message = Message.from_sample(self.identity, self._boot_id, self._seq + 1, ts, sample)
        if message.missing:
            # Sent anyway, the value empty: the gateway must see a sensor that stopped answering.
            self.incomplete += 1
            _log.warning("%s: sensor missing %s", self.identity, ", ".join(message.missing))
        self._outbox.add(sign(message, self._provider))
        self._seq = message.seq  # only a signed message uses up its number
        self.flush()

    def flush(self) -> None:
        """Send what is waiting, oldest first, as far as the link allows."""
        sent = self._outbox.send_with(self._publisher.publish)
        link_up = not self._outbox
        if link_up and not self._link_up:
            _log.info(
                "%s: link back, sent %d waiting, %d lost so far", self.identity, sent, self.dropped
            )
        elif self._link_up and not link_up:
            _log.warning("%s: link down, keeping messages", self.identity)
        self._link_up = link_up
