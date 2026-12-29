"""The devices against a real MQTT broker on this machine (P1.4).

Skipped when nothing listens on 127.0.0.1:1883; start Mosquitto with
`mosquitto -c broker/mosquitto.conf` to run it. CI starts one and sets `TRUSTTWIN_REQUIRE_BROKER`,
so there a missing broker fails the run instead of being skipped unnoticed. The other device tests
use a fake broker.
"""

import os
import queue
import secrets
import socket

import paho.mqtt.client as paho
import pytest
from device_fakes import FakeSensor
from verifier_fixtures import VECTOR_TS, FixedClock, throwaway_provider

from trusttwin.common import DEVICE_IDS, verify
from trusttwin.devices import PahoPublisher, build_devices, reading_topic

HOST, PORT = "127.0.0.1", 1883
WAIT_S = 10

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module", autouse=True)
def local_broker() -> None:
    try:
        socket.create_connection((HOST, PORT), timeout=1).close()
    except OSError:
        reason = f"no MQTT broker on {HOST}:{PORT}"
        if os.environ.get("TRUSTTWIN_REQUIRE_BROKER"):
            pytest.fail(f"{reason}, and TRUSTTWIN_REQUIRE_BROKER is set")
        pytest.skip(reason)


def test_main_and_reference_reach_a_real_broker() -> None:
    received: queue.Queue[paho.MQTTMessage] = queue.Queue()
    subscribed: queue.Queue[bool] = queue.Queue()
    # A site of its own, so readings from anything else on this broker are not mixed in.
    site = f"test-{secrets.token_hex(4)}"
    listener = paho.Client(paho.CallbackAPIVersion.VERSION2)
    listener.on_message = lambda _client, _userdata, message: received.put(message)
    listener.on_subscribe = lambda *_args: subscribed.put(True)
    listener.connect(HOST, PORT)
    listener.subscribe([(f"twin/v1/{site}/{device}/reading", 0) for device in DEVICE_IDS])
    listener.loop_start()

    providers, publishers = {}, []

    def provider_for(identity):
        providers[identity] = throwaway_provider(identity)
        return providers[identity]

    def publisher_for(identity):
        publishers.append(PahoPublisher(identity, HOST, PORT))
        return publishers[-1]

    try:
        subscribed.get(timeout=WAIT_S)
        devices = build_devices(
            [site],
            FixedClock(VECTOR_TS),
            provider_for=provider_for,
            sensor_for=lambda _identity: FakeSensor(),
            publisher_for=publisher_for,
        )
        # Not connected yet, so both readings wait in the outbox and leave once the link is up.
        for device in devices.values():
            device.step()
        for publisher in publishers:
            publisher.start()
        messages = {}
        for _attempt in range(WAIT_S * 10):
            for device in devices.values():
                device.flush()
            try:
                message = received.get(timeout=0.1)
            except queue.Empty:
                continue
            messages[message.topic] = message
            if len(messages) == len(devices):
                break
    finally:
        for publisher in publishers:
            publisher.stop()
        listener.disconnect()
        listener.loop_stop()

    for identity, provider in providers.items():
        message = messages[reading_topic(identity)]
        assert verify(message.payload, provider).seq == 1
        assert not message.retain
