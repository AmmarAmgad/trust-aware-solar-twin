"""Contracts C2 (KeyProvider) and C3 (Sensor, Clock) in `trusttwin.common` (P0.7).

The interfaces are Protocols, so these tests use small fakes to show what a conforming
implementation looks like and run the reusable checks in `contract_checks.py` against them. P1.2
runs the same checks against the real implementations.
"""

import ast
import dataclasses
import hashlib
import hmac
import secrets
from pathlib import Path

import pytest
from contract_checks import check_clock, check_key_provider, check_key_provider_pair, check_sensor

from trusttwin.common import (
    DEVICE_IDS,
    Clock,
    DeviceIdentity,
    KeyProvider,
    Sensor,
    SensorSample,
)

INTERFACE_MODULES = ["identity", "keys", "message", "sensing", "trust"]
COMMON = Path(__file__).resolve().parents[1] / "src" / "trusttwin" / "common"


# Fakes: the smallest classes that satisfy each Protocol, with no inheritance.


class FakeKeyProvider:
    """HMAC-SHA256 with a key held privately; shows the identity, never the key."""

    def __init__(self, identity: DeviceIdentity, key: bytes) -> None:
        self._identity = identity
        self.__key = key

    @property
    def identity(self) -> DeviceIdentity:
        return self._identity

    def mac(self, data: bytes) -> bytes:
        return hmac.new(self.__key, data, hashlib.sha256).digest()

    def __repr__(self) -> str:
        return f"FakeKeyProvider({self._identity})"


class LeakyKeyProvider(FakeKeyProvider):
    """Breaks hard rule 2 on purpose: the key shows in repr."""

    def __init__(self, identity: DeviceIdentity, key: bytes) -> None:
        super().__init__(identity, key)
        self.key = key

    def __repr__(self) -> str:
        return f"LeakyKeyProvider({self.identity}, key={self.key.hex()})"


class FakeSensor:
    def read(self) -> SensorSample:
        return SensorSample(voltage_v=18.2, current_a=5.1, power_w=92.82, temperature_c=41.5)


class FakeClock:
    """Simulated time: starts where it is told and moves only when stepped."""

    def __init__(self, start_ms: int) -> None:
        self._now = start_ms

    def now_ms(self) -> int:
        return self._now

    def step(self, ms: int) -> None:
        self._now += ms


class FloatClock:
    def now_ms(self) -> float:
        return 1_765_500_000_000.0


@pytest.fixture
def cairo_keys() -> tuple[bytes, bytes]:
    # Throwaway keys built in the test, one per device (tests instructions, hard rule 3).
    return secrets.token_bytes(32), secrets.token_bytes(32)


# Device identity


def test_identity_has_a_site_and_a_device() -> None:
    identity = DeviceIdentity(site_id="cairo", device_id="main")
    assert (identity.site_id, identity.device_id) == ("cairo", "main")
    assert str(identity) == "cairo/main"


def test_identity_is_immutable_and_hashable() -> None:
    identity = DeviceIdentity("cairo", "main")
    with pytest.raises(dataclasses.FrozenInstanceError):
        identity.device_id = "reference"  # type: ignore[misc]
    assert {identity: 1}[DeviceIdentity("cairo", "main")] == 1


def test_main_and_reference_are_different_identities() -> None:
    assert DEVICE_IDS == ("main", "reference")
    assert DeviceIdentity("cairo", "main") != DeviceIdentity("cairo", "reference")
    assert DeviceIdentity("cairo", "main") != DeviceIdentity("aswan", "main")


@pytest.mark.parametrize(
    ("site_id", "device_id"),
    [("", "main"), ("cairo", ""), ("cairo", "both"), ("Cairo", "main"), ("cairo city", "main")],
)
def test_identity_rejects_bad_values(site_id: str, device_id: str) -> None:
    with pytest.raises(ValueError):
        DeviceIdentity(site_id, device_id)


# C2 KeyProvider


def test_fake_key_provider_meets_the_contract(cairo_keys: tuple[bytes, bytes]) -> None:
    main_key, reference_key = cairo_keys
    check_key_provider_pair(
        FakeKeyProvider(DeviceIdentity("cairo", "main"), main_key),
        main_key,
        FakeKeyProvider(DeviceIdentity("cairo", "reference"), reference_key),
        reference_key,
    )


def test_check_catches_a_key_in_repr(cairo_keys: tuple[bytes, bytes]) -> None:
    key = cairo_keys[0]
    with pytest.raises(AssertionError, match="key material"):
        check_key_provider(LeakyKeyProvider(DeviceIdentity("cairo", "main"), key), key)


def test_check_catches_a_shared_key(cairo_keys: tuple[bytes, bytes]) -> None:
    key = cairo_keys[0]
    with pytest.raises(AssertionError, match="share a key"):
        check_key_provider_pair(
            FakeKeyProvider(DeviceIdentity("cairo", "main"), key),
            key,
            FakeKeyProvider(DeviceIdentity("cairo", "reference"), key),
            key,
        )


def test_check_catches_a_shared_instance(cairo_keys: tuple[bytes, bytes]) -> None:
    key = cairo_keys[0]
    provider = FakeKeyProvider(DeviceIdentity("cairo", "main"), key)
    with pytest.raises(AssertionError, match="instance"):
        check_key_provider_pair(provider, key, provider, key)


def test_check_catches_the_wrong_key(cairo_keys: tuple[bytes, bytes]) -> None:
    main_key, other_key = cairo_keys
    with pytest.raises(AssertionError):
        check_key_provider(FakeKeyProvider(DeviceIdentity("cairo", "main"), main_key), other_key)


def test_key_provider_has_no_way_to_hand_out_the_key() -> None:
    # The contract offers mac(), never the key: a caller cannot leak what it never holds.
    members = {name for name in vars(KeyProvider) if not name.startswith("_")}
    assert members == {"identity", "mac"}


# C3 Sensor and Clock


def test_fake_sensor_meets_the_contract() -> None:
    check_sensor(FakeSensor())


def test_sensor_sample_needs_power() -> None:
    # Q12 (physics spec §8.4, §9.4): the INA226's own power reading travels with V and I, so the
    # V/I/P check can tell a sensor fault (still consistent) from a forged field (inconsistent).
    with pytest.raises(TypeError):
        SensorSample(voltage_v=18.2, current_a=5.1, temperature_c=41.5)  # type: ignore[call-arg]


def test_sensor_sample_does_not_recompute_power() -> None:
    # Power is what the sensor reported, not V x I: an inconsistent sample must survive so the
    # detectors can see it.
    sample = SensorSample(voltage_v=18.2, current_a=5.1, power_w=50.0, temperature_c=41.5)
    assert sample.power_w == 50.0


def test_sensor_sample_is_immutable_with_units_in_the_names() -> None:
    sample = SensorSample(voltage_v=18.2, current_a=5.1, power_w=92.82, temperature_c=41.5)
    assert [f.name for f in dataclasses.fields(sample)] == [
        "voltage_v",
        "current_a",
        "power_w",
        "temperature_c",
    ]
    with pytest.raises(dataclasses.FrozenInstanceError):
        sample.voltage_v = 0.0  # type: ignore[misc]


def test_fake_clock_meets_the_contract() -> None:
    clock = FakeClock(start_ms=1_765_500_000_000)
    check_clock(clock)
    clock.step(1_000)
    assert clock.now_ms() == 1_765_500_001_000


def test_check_catches_a_float_clock() -> None:
    with pytest.raises(AssertionError, match="int milliseconds"):
        check_clock(FloatClock())


def test_objects_without_the_methods_are_not_interfaces() -> None:
    assert not isinstance(object(), KeyProvider)
    assert not isinstance(object(), Sensor)
    assert not isinstance(object(), Clock)


# Hard rule 4: the interfaces read no wall clock, no key files and no hardware.


def called_names(module: str) -> set[str]:
    tree = ast.parse((COMMON / f"{module}.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            names.add(f"{node.value.id}.{node.attr}")
        elif isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("module", INTERFACE_MODULES)
def test_interface_reads_no_wall_clock_files_or_hardware(module: str) -> None:
    forbidden = {
        "time", "datetime", "os", "pathlib", "open", "machine", "serial", "smbus", "smbus2",
    }  # fmt: skip
    used = called_names(module)
    bad = {name for name in used if name.split(".")[0] in forbidden}
    assert not bad, f"common/{module}.py uses {sorted(bad)}"
