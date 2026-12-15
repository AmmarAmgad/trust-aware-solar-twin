"""Virtual ESP32 devices: read simulated sensors, sign, buffer and publish over MQTT (task P1.4).

Two identities per site from day one (main and reference), each with its own KeyProvider instance
and topic scope, so the split-key design is never an afterthought.

`build_devices` makes them, `VirtualDevice.step` takes and sends one reading, and `PahoPublisher`
is the connection to the broker. Messages are built and signed by `trusttwin.common` (P1.1).
"""

from trusttwin.devices.device import DEFAULT_OUTBOX_SIZE, VirtualDevice
from trusttwin.devices.factory import build_devices
from trusttwin.devices.mqtt import PahoPublisher, Publisher, reading_topic

__all__ = [
    "DEFAULT_OUTBOX_SIZE",
    "PahoPublisher",
    "Publisher",
    "VirtualDevice",
    "build_devices",
    "reading_topic",
]
