"""Publishing a device's signed messages over MQTT (P1.4; topics are contract C16).

A publisher belongs to one device and can only reach that device's own topic: the topic is fixed
when it is built, so no caller can send a reading to the other panel's. Each device has its own
connection, which is what lets P2.1 give each one its own certificate.

Messages go out at QoS 0 and are never retained. QoS 1 may deliver a message twice, and the Verifier
quarantines the second copy as `duplicate`; paho would also keep its own queue next to the
device's outbox. QoS 0 is what the ESP32 firmware uses too (P0.8). A message lost on the way is a
gap in `seq`, which the message format allows.
"""

from typing import Protocol, runtime_checkable

import paho.mqtt.client as paho

from trusttwin.common import DeviceIdentity

# Seconds between reconnect attempts. paho's default grows to 120 s, far longer than the few
# seconds a buffered reading stays fresh for the Verifier.
_RECONNECT_MIN_S = 1
_RECONNECT_MAX_S = 5

# How often an idle connection is checked. A link that dies without a word is only noticed this way,
# and messages sent until then are lost instead of buffered, so paho's default of 60 s is too long.
_KEEPALIVE_S = 15


def reading_topic(identity: DeviceIdentity) -> str:
    """The one topic this device may publish on (`broker/acl-policy.md`)."""
    return f"twin/v1/{identity.site_id}/{identity.device_id}/reading"


@runtime_checkable
class Publisher(Protocol):
    """Sends one device's payloads to its own topic."""

    @property
    def identity(self) -> DeviceIdentity:
        """The device whose topic this publisher sends to."""
        ...

    def publish(self, payload: bytes) -> bool:
        """Send `payload` now. False means it was not sent and the caller still owns it."""
        ...


class PahoPublisher:
    """A `Publisher` over its own paho connection. Call `start` first and `stop` at the end."""

    def __init__(self, identity: DeviceIdentity, host: str = "127.0.0.1", port: int = 1883) -> None:
        self._identity = identity
        self._address = (host, port)
        self._topic = reading_topic(identity)
        self._client = paho.Client(
            paho.CallbackAPIVersion.VERSION2,
            client_id=f"trusttwin-{identity.site_id}-{identity.device_id}",
        )
        self._client.reconnect_delay_set(_RECONNECT_MIN_S, _RECONNECT_MAX_S)

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def start(self) -> None:
        """Connect in the background, and keep reconnecting; the broker need not be up yet."""
        host, port = self._address
        self._client.connect_async(host, port, keepalive=_KEEPALIVE_S)
        self._client.loop_start()

    def stop(self) -> None:
        """Disconnect and end the background thread."""
        self._client.disconnect()
        self._client.loop_stop()

    def publish(self, payload: bytes) -> bool:
        # Ask first: paho also takes messages between opening the socket and the broker's answer,
        # and those are lost if the broker refuses the connection.
        if not self._client.is_connected():
            return False
        info = self._client.publish(self._topic, payload, qos=0, retain=False)
        return info.rc == paho.MQTT_ERR_SUCCESS
