"""P1.4's "done when": main and reference publish signed messages to a mocked broker.

The whole path is real except its two ends: fake sensors go in, and a fake broker takes the place
of Mosquitto. What the broker receives then goes through the real Verifier (P1.5), so a device
that drifts from what the gateway expects fails here.
"""

from __future__ import annotations

import pytest
from device_fakes import DAY, NIGHT, FakeBroker, FakeSensor
from verifier_fixtures import (
    CAIRO_MAIN,
    CAIRO_REFERENCE,
    VECTOR_TS,
    FakeKeyProvider,
    FixedClock,
    throwaway_provider,
)

from trusttwin.common import DeviceIdentity, MessageError, SensorSample, verify
from trusttwin.devices import PahoPublisher, VirtualDevice, build_devices, mqtt, reading_topic
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Accepted, Rejection, Verifier
from trusttwin.store import connect, create_schema

SITES = ("cairo", "aswan", "alexandria")


class Plant:
    """Six devices on one fake broker, and the gateway's Verifier on the other side."""

    def __init__(self, broker: FakeBroker, *samples: SensorSample) -> None:
        self.broker = broker
        self.clock = FixedClock(VECTOR_TS)
        self.providers: dict[DeviceIdentity, FakeKeyProvider] = {}
        self.devices: dict[DeviceIdentity, VirtualDevice] = build_devices(
            SITES,
            self.clock,
            provider_for=self._provider,
            sensor_for=lambda _identity: FakeSensor(*samples),
            publisher_for=self._publisher,
        )
        conn = connect(":memory:")
        create_schema(conn)
        config = VerifierConfig.from_experiment({"sites": list(SITES)})
        self.verifier = Verifier(conn, config, self.providers.values(), self.clock)

    def _provider(self, identity: DeviceIdentity) -> FakeKeyProvider:
        self.providers[identity] = throwaway_provider(identity)
        return self.providers[identity]

    def _publisher(self, identity: DeviceIdentity) -> PahoPublisher:
        publisher = PahoPublisher(identity)
        publisher.start()
        return publisher

    def step(self, seconds: int = 1) -> None:
        for device in self.devices.values():
            device.step()
        self.clock.now += seconds * 1000

    def verify_all(self) -> list[Accepted | Rejection]:
        received, self.broker.messages = self.broker.messages, []
        return [self.verifier.handle(m.topic, m.payload) for m in received]


@pytest.fixture
def broker(monkeypatch: pytest.MonkeyPatch) -> FakeBroker:
    fake = FakeBroker()
    monkeypatch.setattr(mqtt.paho, "Client", fake.client)
    return fake


def test_main_and_reference_publish_messages_only_their_own_key_verifies(
    broker: FakeBroker,
) -> None:
    plant = Plant(broker, DAY)
    plant.step()
    for mine, other in ((CAIRO_MAIN, CAIRO_REFERENCE), (CAIRO_REFERENCE, CAIRO_MAIN)):
        (payload,) = broker.on_topic(reading_topic(mine))
        assert verify(payload, plant.providers[mine]).identity == mine
        # The other panel's key, claiming to be this device: the signature itself must fail.
        wrong_key = plant.providers[other]
        with pytest.raises(MessageError, match="bad_signature"):
            verify(payload, _claiming(mine, wrong_key))


def _claiming(identity: DeviceIdentity, provider: FakeKeyProvider):
    """`provider`'s key under another identity, to test the signature and not the name check."""

    class Claiming:
        def __init__(self) -> None:
            self.identity = identity

        def mac(self, data: bytes) -> bytes:
            return provider.mac(data)

    return Claiming()


def test_the_verifier_accepts_every_message_from_all_six_devices(broker: FakeBroker) -> None:
    plant = Plant(broker, DAY, NIGHT, DAY)
    results = []
    for _ in range(3):
        plant.step()
        results += plant.verify_all()
    assert len(results) == 18
    assert all(isinstance(r, Accepted) and r.missed == 0 for r in results)
    assert {r.reading.identity for r in results} == set(plant.devices)


def test_a_short_link_drop_loses_nothing(broker: FakeBroker) -> None:
    plant = Plant(broker, DAY)
    plant.step()
    broker.up = False
    plant.step()
    plant.step()
    broker.up = True
    plant.step()
    results = plant.verify_all()
    assert len(results) == 24
    assert all(isinstance(r, Accepted) and r.missed == 0 for r in results)


def test_after_a_long_link_drop_the_old_readings_are_stored_as_late(broker: FakeBroker) -> None:
    """C1 "Late readings": the resent backlog is kept, marked so that no decision uses it."""
    plant = Plant(broker, DAY)
    plant.step()
    plant.verify_all()  # the gateway has a fresh reading, so it knows each device's current boot
    broker.up = False
    for _ in range(20):
        plant.step()
    broker.up = True
    plant.step()
    results = plant.verify_all()
    assert len(results) == 6 * 21
    assert all(isinstance(r, Accepted) and r.missed == 0 for r in results)
    # Now is 1 s after the last reading, so the last 5 of each device are inside the 5 s window.
    assert sum(r.reading.late for r in results) == 6 * 16


def test_a_device_that_boots_while_the_link_is_down_loses_its_old_readings(
    broker: FakeBroker,
) -> None:
    """C1: only a fresh reading opens a boot, so nothing sent before one can be late."""
    plant = Plant(broker, DAY)
    broker.up = False
    for _ in range(20):
        plant.step()
    broker.up = True
    plant.step()
    results = plant.verify_all()
    stale = [r for r in results if isinstance(r, Rejection)]
    assert {r.reason for r in stale} == {"stale"}
    # 21 readings per device; now is 1 s after the last, so ages 1 to 5 s are still fresh.
    assert len(stale) == 6 * 16
    assert len(results) - len(stale) == 6 * 5


def test_a_restart_is_accepted_by_the_verifier(broker: FakeBroker) -> None:
    plant = Plant(broker, DAY)
    plant.step()
    plant.devices[CAIRO_MAIN] = VirtualDevice(
        plant.providers[CAIRO_MAIN], FakeSensor(DAY), plant.clock, plant._publisher(CAIRO_MAIN)
    )
    plant.step()
    assert all(isinstance(r, Accepted) and r.missed == 0 for r in plant.verify_all())
