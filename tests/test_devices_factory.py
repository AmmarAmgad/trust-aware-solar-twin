"""Six devices, nothing shared between them (P1.4, hard rule 3, FR-DEV-01)."""

from collections.abc import Callable
from typing import Any

import pytest
from device_fakes import FakePublisher, FakeSensor
from verifier_fixtures import (
    CAIRO_MAIN,
    VECTOR_TS,
    FakeKeyProvider,
    FixedClock,
    throwaway_provider,
)

from trusttwin.common import DeviceIdentity
from trusttwin.devices import VirtualDevice, build_devices

SITES = ("cairo", "aswan", "alexandria")


def build(sites: tuple[str, ...] = SITES, **overrides: Callable[[DeviceIdentity], Any]):
    parts: dict[str, Any] = {
        "provider_for": throwaway_provider,
        "sensor_for": lambda _identity: FakeSensor(),
        "publisher_for": FakePublisher,
    }
    return build_devices(sites, FixedClock(VECTOR_TS), **(parts | overrides))


def test_builds_main_and_reference_for_every_site() -> None:
    devices = build()
    assert set(devices) == {DeviceIdentity(s, d) for s in SITES for d in ("main", "reference")}
    assert all(isinstance(d, VirtualDevice) and d.identity == i for i, d in devices.items())


def test_main_and_reference_are_built_with_different_keys() -> None:
    providers: dict[DeviceIdentity, FakeKeyProvider] = {}

    def provider_for(identity: DeviceIdentity) -> FakeKeyProvider:
        providers[identity] = throwaway_provider(identity)
        return providers[identity]

    build(provider_for=provider_for)
    assert len({id(p) for p in providers.values()}) == 6
    assert len({p.mac(b"probe") for p in providers.values()}) == 6


def test_one_key_behind_two_providers_is_refused() -> None:
    """The easy mistake: two instances, but both loaded from the same variable."""
    with pytest.raises(ValueError, match="share a key") as err:
        build(provider_for=lambda identity: FakeKeyProvider(identity, b"same-throwaway"))
    assert "same-throwaway" not in str(err.value)


def test_another_devices_provider_is_refused() -> None:
    main_only = throwaway_provider(CAIRO_MAIN)
    with pytest.raises(ValueError, match="provider"):
        build(provider_for=lambda _identity: main_only)


def test_a_shared_sensor_is_refused() -> None:
    sensor = FakeSensor()
    with pytest.raises(ValueError, match="share a sensor"):
        build(sensor_for=lambda _identity: sensor)


def test_a_shared_publisher_is_refused() -> None:
    publisher = FakePublisher(CAIRO_MAIN)
    with pytest.raises(ValueError, match="another device"):
        build(publisher_for=lambda _identity: publisher)


def test_a_site_listed_twice_is_refused() -> None:
    with pytest.raises(ValueError, match="twice"):
        build(sites=("cairo", "cairo"))
