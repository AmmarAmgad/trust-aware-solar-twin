"""Builds the main and reference devices of each site with nothing shared (P1.4, hard rule 3).

The caller says how to make each device's parts; this module makes one set per device and refuses
to continue if two devices would share one. The check that matters most is on the keys: two
providers can be separate objects and still hold the same key, for example when both were loaded
from the same variable.
"""

from collections.abc import Callable, Iterable

from trusttwin.common import DEVICE_IDS, Clock, DeviceIdentity, KeyProvider, Sensor
from trusttwin.devices.device import DEFAULT_OUTBOX_SIZE, VirtualDevice
from trusttwin.devices.mqtt import Publisher

# Signed by every provider to compare keys without seeing them. It can never pass for a reading:
# the signed part of a message always starts with `v=1`.
_KEY_PROBE = b"trusttwin.devices: are two keys the same?"


def build_devices(
    sites: Iterable[str],
    clock: Clock,
    *,
    provider_for: Callable[[DeviceIdentity], KeyProvider],
    sensor_for: Callable[[DeviceIdentity], Sensor],
    publisher_for: Callable[[DeviceIdentity], Publisher],
    outbox_size: int = DEFAULT_OUTBOX_SIZE,
) -> dict[DeviceIdentity, VirtualDevice]:
    """A main and a reference device for every site, each with its own key, sensor and publisher.

    Only the clock is shared: all devices live in the same time. Raises `ValueError` if a part
    belongs to another device or is used twice; the message never contains key material.
    """
    devices: dict[DeviceIdentity, VirtualDevice] = {}
    key_owner: dict[bytes, DeviceIdentity] = {}
    sensors: list[tuple[Sensor, DeviceIdentity]] = []

    for identity in (DeviceIdentity(site, device_id) for site in sites for device_id in DEVICE_IDS):
        if identity in devices:
            raise ValueError(f"{identity} is listed twice")

        provider = provider_for(identity)
        if provider.identity != identity:
            raise ValueError(f"{identity} was given the key provider of {provider.identity}")
        owner = key_owner.setdefault(provider.mac(_KEY_PROBE), identity)
        if owner != identity:
            raise ValueError(f"{owner} and {identity} share a key")

        sensor = sensor_for(identity)
        for other, other_identity in sensors:
            if other is sensor:
                raise ValueError(f"{other_identity} and {identity} share a sensor")
        sensors.append((sensor, identity))

        # VirtualDevice refuses another device's publisher, so a shared one cannot get through.
        devices[identity] = VirtualDevice(
            provider, sensor, clock, publisher_for(identity), outbox_size=outbox_size
        )
    return devices
