"""The environment-variable KeyProvider (contract C2, P1.2).

Swept for every identity, every way loading can fail, and every place a key could leak: repr,
str, exception messages, chained exceptions, log output and pickling. A failure must name the
variable and never the value (hard rule 2, SR-31); two identities with one key must refuse to load
(hard rule 3, SR-32).
"""

import copy
import hashlib
import hmac
import logging
import pickle

import pytest
from contract_checks import check_key_provider, check_key_provider_pair

from trusttwin.common import DEVICE_IDS, DeviceIdentity, KeyProvider
from trusttwin.common.env_keys import (
    MIN_KEY_BYTES,
    EnvKeyProvider,
    KeyLoadError,
    key_variable,
    load_key_providers,
)

SITES = ("cairo", "aswan", "alexandria")
IDENTITIES = [DeviceIdentity(s, d) for s in SITES for d in DEVICE_IDS]
# The emulated boards' placeholders (hardware/firmware/node/src/config/sim_keys.h), so the Python
# side and the firmware agree on the same text.
FIRMWARE_KEYS = {
    DeviceIdentity("cairo", "main"): "SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b",
    DeviceIdentity("cairo", "reference"): "SIM-ONLY-NOT-A-REAL-KEY-cairo-reference-a71e05c9b263",
    DeviceIdentity("aswan", "main"): "SIM-ONLY-NOT-A-REAL-KEY-aswan-main-5d82be194f07",
    DeviceIdentity("aswan", "reference"): "SIM-ONLY-NOT-A-REAL-KEY-aswan-reference-c4096f7a1e38",
    DeviceIdentity("alexandria", "main"): "SIM-ONLY-NOT-A-REAL-KEY-alexandria-main-8be2d3507c91",
    DeviceIdentity("alexandria", "reference"): (
        "SIM-ONLY-NOT-A-REAL-KEY-alexandria-reference-16f4a9ce28d5"
    ),
}


def env_for(keys: dict[DeviceIdentity, str]) -> dict[str, str]:
    return {key_variable(i): k for i, k in keys.items()}


def leaks(text: str, key: str) -> bool:
    raw = key.encode()
    return any(form in text for form in (key, repr(raw), raw.hex(), raw.hex().upper()))


# --- naming ------------------------------------------------------------------------------------


def test_variable_names_follow_site_and_device() -> None:
    assert key_variable(DeviceIdentity("cairo", "main")) == "TRUSTTWIN_DEV_KEY_CAIRO_MAIN"
    assert (
        key_variable(DeviceIdentity("alexandria", "reference"))
        == "TRUSTTWIN_DEV_KEY_ALEXANDRIA_REFERENCE"
    )


def test_every_identity_has_its_own_variable() -> None:
    names = [key_variable(i) for i in IDENTITIES]
    assert len(set(names)) == len(names)


def test_env_example_lists_every_variable() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / ".env.example").read_text(encoding="utf-8")
    for identity in IDENTITIES:
        assert f"{key_variable(identity)}=\n" in text, identity


# --- the contract ------------------------------------------------------------------------------


@pytest.mark.parametrize("site", SITES)
def test_each_site_meets_c2_with_the_firmware_placeholders(site: str) -> None:
    providers = load_key_providers(IDENTITIES, env_for(FIRMWARE_KEYS))
    main, ref = DeviceIdentity(site, "main"), DeviceIdentity(site, "reference")
    check_key_provider_pair(
        providers[main],
        FIRMWARE_KEYS[main].encode(),
        providers[ref],
        FIRMWARE_KEYS[ref].encode(),
    )


def test_all_six_providers_are_distinct_and_meet_c2() -> None:
    providers = load_key_providers(IDENTITIES, env_for(FIRMWARE_KEYS))
    assert list(providers) == IDENTITIES
    assert len({id(p) for p in providers.values()}) == len(IDENTITIES)
    for identity, provider in providers.items():
        assert isinstance(provider, KeyProvider)
        assert provider.identity == identity
        check_key_provider(provider, FIRMWARE_KEYS[identity].encode())
    probe = b"one text, six keys"
    assert len({p.mac(probe) for p in providers.values()}) == len(IDENTITIES)


def test_key_is_the_text_as_utf8_bytes() -> None:
    # The firmware and esp32sim/sim.py use the placeholder text itself as the HMAC key.
    identity = DeviceIdentity("cairo", "main")
    provider = EnvKeyProvider(identity, env_for(FIRMWARE_KEYS))
    expected = hmac.new(FIRMWARE_KEYS[identity].encode(), b"x", hashlib.sha256).digest()
    assert provider.mac(b"x") == expected


def test_non_ascii_key_is_encoded_as_utf8() -> None:
    identity = DeviceIdentity("cairo", "main")
    key = "مفتاح-تجريبي-للتطوير-فقط"
    provider = EnvKeyProvider(identity, {key_variable(identity): key})
    check_key_provider(provider, key.encode("utf-8"))


def test_key_is_read_once_when_the_provider_is_made() -> None:
    identity = DeviceIdentity("cairo", "main")
    env = env_for(FIRMWARE_KEYS)
    provider = EnvKeyProvider(identity, env)
    before = provider.mac(b"x")
    env[key_variable(identity)] = "SIM-ONLY-NOT-A-REAL-KEY-changed-afterwards"
    assert provider.mac(b"x") == before


def test_reads_the_process_environment_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    identity = DeviceIdentity("aswan", "reference")
    monkeypatch.setenv(key_variable(identity), FIRMWARE_KEYS[identity])
    check_key_provider(EnvKeyProvider(identity), FIRMWARE_KEYS[identity].encode())


def test_mac_rejects_text_instead_of_bytes() -> None:
    provider = EnvKeyProvider(DeviceIdentity("cairo", "main"), env_for(FIRMWARE_KEYS))
    with pytest.raises(TypeError):
        provider.mac("v=1")  # type: ignore[arg-type]


# --- failing closed, and naming the variable not the value -------------------------------------

BAD_VALUES = {  # value, and the words the error must use to say what is wrong
    "missing": (None, "is not set"),
    "empty": ("", "is empty"),
    "only spaces": ("   ", "is empty"),
    "too short": ("x" * (MIN_KEY_BYTES - 1), f"shorter than {MIN_KEY_BYTES} bytes"),
    "space before": (" SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b", "spaces"),
    "space after": ("SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b ", "spaces"),
    "newline after": ("SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b\n", "line break"),
    "quoted": ('"SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b"', "quotes"),
    "single quoted": ("'SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b'", "quotes"),
}


@pytest.mark.parametrize("identity", IDENTITIES, ids=str)
@pytest.mark.parametrize("case", BAD_VALUES)
def test_a_bad_value_is_refused_naming_only_the_variable(
    identity: DeviceIdentity, case: str, caplog: pytest.LogCaptureFixture
) -> None:
    env = env_for(FIRMWARE_KEYS)
    value, reason = BAD_VALUES[case]
    if value is None:
        del env[key_variable(identity)]
    else:
        env[key_variable(identity)] = value
    caplog.set_level(logging.DEBUG)

    with pytest.raises(KeyLoadError) as err:
        load_key_providers(IDENTITIES, env)

    message = str(err.value)
    assert key_variable(identity) in message
    assert reason in message and ".env.example" in message
    assert isinstance(err.value, ValueError)
    shown = message + repr(err.value) + caplog.text
    cause = err.value.__cause__ or err.value.__context__
    if cause is not None:
        shown += str(cause) + repr(cause)
    if value and len(value.strip()) >= 4:
        assert not leaks(shown, value.strip().strip("'\"")), case
    for key in FIRMWARE_KEYS.values():
        assert not leaks(shown, key)


def test_exactly_the_minimum_length_is_accepted() -> None:
    identity = DeviceIdentity("cairo", "main")
    key = "k" * MIN_KEY_BYTES
    check_key_provider(EnvKeyProvider(identity, {key_variable(identity): key}), key.encode())


def test_length_is_counted_in_bytes_not_characters() -> None:
    identity = DeviceIdentity("cairo", "main")
    key = "é" * (MIN_KEY_BYTES // 2)  # 2 bytes each in UTF-8: exactly the minimum
    check_key_provider(EnvKeyProvider(identity, {key_variable(identity): key}), key.encode())


def test_only_the_requested_identities_need_a_key() -> None:
    cairo = [i for i in IDENTITIES if i.site_id == "cairo"]
    env = {key_variable(i): FIRMWARE_KEYS[i] for i in cairo}
    assert list(load_key_providers(cairo, env)) == cairo


# --- split keys (hard rule 3, SR-32) -----------------------------------------------------------


@pytest.mark.parametrize("a", IDENTITIES, ids=str)
@pytest.mark.parametrize("b", IDENTITIES, ids=str)
def test_any_two_identities_with_one_key_refuse_to_load(
    a: DeviceIdentity, b: DeviceIdentity
) -> None:
    if a == b:
        return
    keys = dict(FIRMWARE_KEYS)
    keys[b] = keys[a]
    with pytest.raises(KeyLoadError) as err:
        load_key_providers(IDENTITIES, env_for(keys))
    message = str(err.value)
    assert key_variable(a) in message and key_variable(b) in message
    assert not leaks(message + repr(err.value), keys[a])


def test_an_identity_listed_twice_is_refused() -> None:
    identity = DeviceIdentity("cairo", "main")
    with pytest.raises(KeyLoadError, match="twice"):
        load_key_providers([identity, identity], env_for(FIRMWARE_KEYS))


def test_two_sites_that_map_to_one_variable_are_refused() -> None:
    # `a-b` and `a_b` are both valid site ids and both become `A_B` in a variable name.
    one, two = DeviceIdentity("a-b", "main"), DeviceIdentity("a_b", "main")
    assert key_variable(one) == key_variable(two)
    env = {key_variable(one): "SIM-ONLY-NOT-A-REAL-KEY-a-b-main-0001"}
    with pytest.raises(KeyLoadError, match="same variable"):
        load_key_providers([one, two], env)


# --- nowhere to leak ---------------------------------------------------------------------------


@pytest.mark.parametrize("identity", IDENTITIES, ids=str)
def test_repr_and_str_show_the_identity_and_variable_only(identity: DeviceIdentity) -> None:
    provider = EnvKeyProvider(identity, env_for(FIRMWARE_KEYS))
    shown = repr(provider) + str(provider) + format(provider)
    assert str(identity) in shown and key_variable(identity) in shown
    assert not leaks(shown, FIRMWARE_KEYS[identity])


@pytest.mark.parametrize("identity", IDENTITIES, ids=str)
def test_the_key_is_not_kept_on_the_object(identity: DeviceIdentity) -> None:
    provider = EnvKeyProvider(identity, env_for(FIRMWARE_KEYS))
    raw = FIRMWARE_KEYS[identity].encode()
    for name in dir(provider):
        value = getattr(provider, name, None)
        if isinstance(value, str):
            value = value.encode()
        if isinstance(value, (bytes, bytearray)):
            assert raw not in value, name


@pytest.mark.parametrize(
    "action",
    [pickle.dumps, copy.copy, copy.deepcopy],
    ids=["pickle", "copy", "deepcopy"],
)
def test_a_provider_cannot_be_pickled_or_copied(action: object) -> None:
    # Refused by the provider itself, with a reason, not by luck of what it happens to hold.
    provider = EnvKeyProvider(DeviceIdentity("cairo", "main"), env_for(FIRMWARE_KEYS))
    with pytest.raises(TypeError, match="EnvKeyProvider cannot be"):
        action(provider)  # type: ignore[operator]


def test_identity_cannot_be_swapped_after_creation() -> None:
    provider = EnvKeyProvider(DeviceIdentity("cairo", "main"), env_for(FIRMWARE_KEYS))
    with pytest.raises(AttributeError):
        provider.identity = DeviceIdentity("cairo", "reference")  # type: ignore[misc]


def test_loading_logs_names_and_never_values(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    load_key_providers(IDENTITIES, env_for(FIRMWARE_KEYS))
    for key in FIRMWARE_KEYS.values():
        assert not leaks(caplog.text, key)
