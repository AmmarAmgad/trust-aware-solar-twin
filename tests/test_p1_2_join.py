"""The P1 join for P1.2: the real KeyProvider, Clock and Sensor with the parts already built.

P1.4 (devices) and P1.5 (Verifier) were tested with fakes; their handoffs ask P1.2 to run them with
the real implementations. Here a simulated clean day (P1.3, on synthetic PVGIS files) feeds
`SimulatedSensor`s, one shared `SteppedClock` drives devices and gateway, the devices sign with
`EnvKeyProvider`s loaded from the emulated boards' placeholder keys, and every message goes through
the real Verifier into the store.
"""

from pathlib import Path

import pytest
from device_fakes import FakePublisher
from simulator_fixtures import config, write_pvgis
from verifier_fixtures import mv, topic

from trusttwin.common import (
    DEVICE_IDS,
    DeviceIdentity,
    EnvKeyProvider,
    MessageError,
    SimulatedSensor,
    SteppedClock,
    key_variable,
    load_key_providers,
    verify,
)
from trusttwin.devices import build_devices
from trusttwin.gateway.config import VerifierConfig
from trusttwin.gateway.verifier import Accepted, Rejection, Verifier
from trusttwin.simulator.config import experiment_from_mapping
from trusttwin.simulator.params import load_plant
from trusttwin.simulator.plant import PlantDay, simulate
from trusttwin.store import connect, create_schema
from trusttwin.store.records import read_quarantine, read_readings

ROOT = Path(__file__).resolve().parent.parent
SITES = ("cairo", "aswan", "alexandria")
IDENTITIES = [DeviceIdentity(s, d) for s in SITES for d in DEVICE_IDS]


def firmware_env() -> dict[str, str]:
    """The emulated boards' placeholders, read from the firmware header like esp32sim/sim.py."""
    import re

    header = ROOT / "hardware/firmware/node/src/config/sim_keys.h"
    found = re.findall(
        r'\{"([a-z]+)", "([a-z]+)", "(SIM-ONLY-NOT-A-REAL-KEY[^"]*)"\}',
        header.read_text(encoding="utf-8"),
    )
    assert len(found) == len(IDENTITIES)
    return {key_variable(DeviceIdentity(s, d)): k for s, d, k in found}


@pytest.fixture(scope="module")
def day(tmp_path_factory: pytest.TempPathFactory) -> PlantDay:
    plant = load_plant()
    weather = write_pvgis(tmp_path_factory.mktemp("pvgis"), plant)
    # A 30-minute step keeps the day short (48 steps) and the test fast.
    return simulate(experiment_from_mapping(config(timestep_s=1800)), plant, weather)


def run_day(day: PlantDay, gateway_env: dict[str, str]) -> tuple[list[object], object]:
    clock = SteppedClock(day.times_ms)
    publishers: dict[DeviceIdentity, FakePublisher] = {}

    def publisher_for(identity: DeviceIdentity) -> FakePublisher:
        publishers[identity] = FakePublisher(identity)
        return publishers[identity]

    device_keys = load_key_providers(IDENTITIES, firmware_env())
    devices = build_devices(
        SITES,
        clock,
        provider_for=device_keys.__getitem__,
        sensor_for=lambda i: SimulatedSensor(day.sample, i, clock, day.times_ms),
        publisher_for=publisher_for,
    )
    conn = connect(":memory:")
    create_schema(conn)
    # The gateway loads its own providers, as a separate process would.
    gateway_keys = load_key_providers(IDENTITIES, gateway_env)
    verifier = Verifier(
        conn,
        VerifierConfig.from_experiment({"sites": list(SITES)}),
        gateway_keys.values(),
        clock,
    )

    results: list[object] = []
    while True:
        for identity, device in devices.items():
            device.step()
            for payload in publishers[identity].sent:
                results.append(verifier.handle(topic(identity), payload))
            publishers[identity].sent.clear()
        if clock.finished:
            break
        clock.advance()
    return results, conn


def test_a_clean_day_from_all_six_devices_is_accepted_and_stored(day: PlantDay) -> None:
    results, conn = run_day(day, firmware_env())
    steps = len(day.times_ms)
    assert len(results) == steps * len(IDENTITIES)
    assert all(isinstance(r, Accepted) and r.missed == 0 for r in results), [
        r for r in results if not isinstance(r, Accepted)
    ][:3]
    for identity in IDENTITIES:
        stored = read_readings(conn, identity)
        assert [r.ts_ms for r in stored] == list(day.times_ms)
        for reading in stored[:: len(stored) // 6]:
            sent = day.sample(identity, reading.ts_ms)
            for field in ("voltage_v", "current_a", "power_w", "temperature_c"):
                assert getattr(reading.sample, field) == pytest.approx(
                    getattr(sent, field), abs=0.01
                ), (identity, reading.ts_ms, field)
    assert read_quarantine(conn) == []


def test_main_and_reference_keys_swapped_at_the_gateway_are_all_rejected(day: PlantDay) -> None:
    env = firmware_env()
    for site in SITES:
        main = key_variable(DeviceIdentity(site, "main"))
        ref = key_variable(DeviceIdentity(site, "reference"))
        env[main], env[ref] = env[ref], env[main]
    results, conn = run_day(day, env)
    assert results and all(
        isinstance(r, Rejection) and r.reason == "bad_signature" for r in results
    )
    for identity in IDENTITIES:
        assert read_readings(conn, identity) == []


def test_the_p0_3_vectors_verify_with_env_providers_and_not_with_the_other_panels_key() -> None:
    keys, payloads = {}, {}
    for v in mv.VECTORS:
        identity = DeviceIdentity(v["fields"]["site_id"], v["fields"]["device_id"])
        keys[identity] = v["key"].decode()
        payloads[identity] = mv.payload(v["fields"], v["key"]).encode()
    providers = load_key_providers(payloads, {key_variable(i): k for i, k in keys.items()})
    assert len(providers) == 2
    for identity, payload in payloads.items():
        assert verify(payload, providers[identity]).identity == identity
        for other, key in keys.items():
            if other != identity:
                wrong = EnvKeyProvider(identity, {key_variable(identity): key})
                with pytest.raises(MessageError) as err:
                    verify(payload, wrong)
                assert err.value.reason == "bad_signature"
