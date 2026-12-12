"""Reusable checks for the shared interfaces in `trusttwin.common` (contracts C2 and C3, P0.7).

These are not tests on their own (the file name does not start with `test_`). P0.7 runs them
against small fakes; P1.2 runs the same checks against its real KeyProvider, Sensor and Clock, so
the implementations are held to the contract instead of to a copy of it.

    from contract_checks import check_key_provider_pair
    check_key_provider_pair(main_provider, main_key, reference_provider, reference_key)
"""

import hashlib
import hmac

from trusttwin.common import Clock, KeyProvider, Sensor, SensorSample

MAC_SIZE = hashlib.sha256().digest_size


def check_key_provider(provider: object, key: bytes) -> None:
    """One provider meets C2: it is a KeyProvider, MACs are HMAC-SHA256, the key never shows."""
    assert isinstance(provider, KeyProvider), f"{type(provider).__name__} is not a KeyProvider"

    data = b"P0.7 contract check"
    mac = provider.mac(data)
    assert isinstance(mac, bytes)
    assert len(mac) == MAC_SIZE
    assert hmac.compare_digest(mac, hmac.new(key, data, hashlib.sha256).digest())
    assert provider.mac(data) == mac, "same data must give the same MAC"
    assert provider.mac(data + b"!") != mac, "a changed message must change the MAC"

    # Hard rule 2: no key material in repr or str, as bytes, hex or base64-ish text.
    shown = repr(provider) + str(provider)
    for form in (repr(key), key.hex(), key.hex().upper()):
        assert form not in shown, f"key material visible in repr/str of {type(provider).__name__}"


def check_key_provider_pair(
    main: object, main_key: bytes, reference: object, reference_key: bytes
) -> None:
    """Main and reference providers of one site meet C2 and are split (hard rule 3)."""
    check_key_provider(main, main_key)
    check_key_provider(reference, reference_key)
    assert isinstance(main, KeyProvider) and isinstance(reference, KeyProvider)

    assert main is not reference, "main and reference must not share a KeyProvider instance"
    assert main.identity.site_id == reference.identity.site_id
    assert main.identity.device_id == "main"
    assert reference.identity.device_id == "reference"
    data = b"same message, two devices"
    assert main.mac(data) != reference.mac(data), "main and reference must not share a key"


def check_sensor(sensor: object) -> None:
    """A sensor meets C3: it is a Sensor and `read()` returns a SensorSample."""
    assert isinstance(sensor, Sensor), f"{type(sensor).__name__} is not a Sensor"
    assert isinstance(sensor.read(), SensorSample)


def check_clock(clock: object) -> None:
    """A clock meets C3: it is a Clock and `now_ms()` returns int milliseconds, never a float."""
    assert isinstance(clock, Clock), f"{type(clock).__name__} is not a Clock"
    now = clock.now_ms()
    assert type(now) is int, f"now_ms() returned {type(now).__name__}, expected int milliseconds"
    assert now >= 0
