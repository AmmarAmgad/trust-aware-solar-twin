"""Publishing over MQTT: own topic, QoS 0, never retained, link state reported (P1.4)."""

import re
from pathlib import Path

import pytest
from device_fakes import FakeBroker
from verifier_fixtures import CAIRO_MAIN, CAIRO_REFERENCE

from trusttwin.common import DEVICE_IDS, DeviceIdentity
from trusttwin.devices import mqtt
from trusttwin.devices.mqtt import PahoPublisher, Publisher, reading_topic

ACL = (Path(__file__).resolve().parents[1] / "broker" / "acl-policy.md").read_text(encoding="utf-8")


@pytest.fixture
def broker(monkeypatch: pytest.MonkeyPatch) -> FakeBroker:
    fake = FakeBroker()
    monkeypatch.setattr(mqtt.paho, "Client", fake.client)
    return fake


@pytest.mark.parametrize("site", ["cairo", "aswan", "alexandria"])
@pytest.mark.parametrize("device", DEVICE_IDS)
def test_topic_is_the_one_the_acl_policy_grants(site: str, device: str) -> None:
    granted = re.search(rf"^\| `{site}-{device}` \| `([^`]+)` \|", ACL, re.M)
    assert granted, "identity missing from broker/acl-policy.md"
    assert reading_topic(DeviceIdentity(site, device)) == granted.group(1)


def test_publishes_the_bytes_as_they_are_at_qos_0_and_not_retained(broker: FakeBroker) -> None:
    publisher = PahoPublisher(CAIRO_MAIN)
    publisher.start()

    assert publisher.publish(b"payload") is True
    (message,) = broker.messages
    assert message.topic == "twin/v1/cairo/main/reading"
    assert message.payload == b"payload"
    # QoS 1 may deliver twice, and the Verifier quarantines the second copy as `duplicate`.
    assert message.qos == 0
    assert message.retain is False  # C16: none on the reading topics


def test_link_down_is_reported_not_hidden(broker: FakeBroker) -> None:
    publisher = PahoPublisher(CAIRO_MAIN)
    assert publisher.publish(b"before start") is False
    publisher.start()
    broker.up = False
    assert publisher.publish(b"broker gone") is False
    broker.up = True
    assert publisher.publish(b"back") is True
    publisher.stop()
    assert publisher.publish(b"after stop") is False
    assert [m.payload for m in broker.messages] == [b"back"]


def test_a_failure_inside_paho_is_reported(broker: FakeBroker) -> None:
    """The link can drop between the connected check and the send."""
    publisher = PahoPublisher(CAIRO_MAIN)
    publisher.start()
    states = iter([True, False])  # connected when asked, gone when sending
    broker.clients[0].is_connected = lambda: next(states)
    assert publisher.publish(b"lost race") is False


def test_defaults_to_the_local_broker_only(broker: FakeBroker) -> None:
    PahoPublisher(CAIRO_MAIN).start()
    assert broker.clients[0].address == ("127.0.0.1", 1883)


def test_a_silent_link_drop_is_noticed_in_seconds(broker: FakeBroker) -> None:
    """Until paho notices, messages are lost instead of buffered; its default takes a minute."""
    PahoPublisher(CAIRO_MAIN).start()
    assert broker.clients[0].keepalive <= 15


def test_each_device_has_its_own_connection_and_client_id(broker: FakeBroker) -> None:
    PahoPublisher(CAIRO_MAIN)
    PahoPublisher(CAIRO_REFERENCE)
    # Same ids as the ESP32 firmware (P0.8): the broker drops the older of two equal ids.
    assert [c.client_id for c in broker.clients] == [
        "trusttwin-cairo-main",
        "trusttwin-cairo-reference",
    ]


def test_is_a_publisher(broker: FakeBroker) -> None:
    assert isinstance(PahoPublisher(CAIRO_MAIN), Publisher)
