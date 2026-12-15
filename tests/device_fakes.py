"""Shared test doubles for the virtual device tests (P1.4).

The KeyProvider and Clock fakes are P1.5's (`verifier_fixtures.py`), so device and Verifier tests
agree on them; this file adds the sensor and the broker side.

`FakeBroker` and `FakePahoClient` replace paho at its own boundary, so the tests exercise the real
`PahoPublisher` and see exactly what it would put on the network: topic, bytes, QoS and retain.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from types import SimpleNamespace

import paho.mqtt.client as paho

from trusttwin.common import DeviceIdentity, SensorSample

# Readings in the shape of the plant simulator's `readings.csv` (P1.3): a day and a night one. At
# night the INA226 offset gives a tiny negative current.
DAY = SensorSample(voltage_v=13.5, current_a=4.2105, power_w=56.835, temperature_c=41.1875)
NIGHT = SensorSample(voltage_v=0.0, current_a=-0.00025, power_w=0.0, temperature_c=18.0625)


class FakeSensor:
    """A C3 Sensor that returns the given samples in turn, then repeats the last one."""

    def __init__(self, *samples: SensorSample) -> None:
        self._samples = list(samples or (DAY,))

    def read(self) -> SensorSample:
        return self._samples.pop(0) if len(self._samples) > 1 else self._samples[0]


class FakePublisher:
    """A `Publisher` whose link the test switches on and off."""

    def __init__(self, identity: DeviceIdentity) -> None:
        self.identity = identity
        self.up = True
        self.sent: list[bytes] = []

    def publish(self, payload: bytes) -> bool:
        if self.up:
            self.sent.append(payload)
        return self.up


@dataclass(frozen=True)
class Published:
    client_id: str
    topic: str
    payload: bytes
    qos: int
    retain: bool


class FakeBroker:
    """Stands in for Mosquitto: hands out fake paho clients and records what reaches it."""

    def __init__(self) -> None:
        self.up = True
        self.clients: list[FakePahoClient] = []
        self.messages: list[Published] = []

    def client(self, _api_version: object, client_id: str) -> FakePahoClient:
        """Same call as `paho.Client(CallbackAPIVersion.VERSION2, client_id=...)`."""
        self.clients.append(FakePahoClient(self, client_id))
        return self.clients[-1]

    def on_topic(self, topic: str) -> list[bytes]:
        return [m.payload for m in self.messages if m.topic == topic]


class FakePahoClient:
    """The part of `paho.mqtt.client.Client` that `PahoPublisher` uses."""

    def __init__(self, broker: FakeBroker, client_id: str) -> None:
        self._broker = broker
        self.client_id = client_id
        self.address: tuple[str, int] | None = None
        self.running = False

    def reconnect_delay_set(self, min_delay: int, max_delay: int) -> None:
        self.reconnect_delay = (min_delay, max_delay)

    def connect_async(self, host: str, port: int, keepalive: int) -> None:
        self.address = (host, port)
        self.keepalive = keepalive

    def loop_start(self) -> None:
        self.running = True

    def loop_stop(self) -> None:
        self.running = False

    def disconnect(self) -> None:
        self.address = None

    def is_connected(self) -> bool:
        return self._broker.up and self.running and self.address is not None

    def publish(self, topic: str, payload: bytes, qos: int, retain: bool) -> SimpleNamespace:
        if not self.is_connected():
            return SimpleNamespace(rc=paho.MQTT_ERR_NO_CONN)
        self._broker.messages.append(Published(self.client_id, topic, payload, qos, retain))
        return SimpleNamespace(rc=paho.MQTT_ERR_SUCCESS)


def counted(prefix: str, numbers: Iterable[int]) -> Iterator[bytes]:
    """Distinct stand-in payloads for buffer tests: b'm1', b'm2', …"""
    return (f"{prefix}{n}".encode() for n in numbers)
