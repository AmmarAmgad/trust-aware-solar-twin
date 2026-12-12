"""The scripted simulation's checks, without the emulator (P0.8 step 6).

hardware/esp32sim/sim.py decides pass or fail from the console text esp32sim prints, so the parsing
and verification are tested here on real messages recorded from the emulated boards. The end-to-end
run needs esp32sim and a broker; CI runs it as its own job.
"""

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sim", REPO / "hardware" / "esp32sim" / "sim.py")
sim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sim)

# Published by the cairo/main firmware in Wokwi on 2026-12-12 (step 5); the second one after
# the sliders moved.
RECORDED = [
    '{"v":"tt1","site_id":"cairo","device_id":"main","boot_id":2475462388,"seq":1,'
    '"ts":1797102471477,"voltage_v":18.000,"current_a":5.0000,"power_w":90.000,'
    '"temperature_c":41.50,'
    '"sig":"f749a3c10fe9332ea88eefab013cd91eaacc0c66ab8994e4053a04a9faba893a"}',
    '{"v":"tt1","site_id":"cairo","device_id":"main","boot_id":2475462388,"seq":9,'
    '"ts":1797102511418,"voltage_v":31.990,"current_a":8.1680,"power_w":261.294,'
    '"temperature_c":125.00,'
    '"sig":"95f84335401bf7622ebf304ca7152bb35d865cff3c679ab75a6b824ac627035f"}',
]
# Published by the cairo/main firmware in esp32sim (step 4): no DS18B20 there, so no temperature.
RECORDED_NO_TEMP = (
    '{"v":"tt1","site_id":"cairo","device_id":"main","boot_id":3203958926,"seq":1,'
    '"ts":1797100266923,"voltage_v":5.000,"current_a":1.0000,"power_w":5.000,"temperature_c":null,'
    '"sig":"2c52e82821cf3e0818e7f407184810f46699795f16afe85492ba3099ed89c3cd"}'
)


@pytest.fixture(scope="module")
def keys() -> dict[tuple[str, str], bytes]:
    return sim.load_sim_keys()


def test_one_placeholder_key_per_node(keys):
    assert len(keys) == 6
    assert len(set(keys.values())) == 6
    assert all(k.startswith(b"SIM-ONLY-NOT-A-REAL-KEY") for k in keys.values())


@pytest.mark.parametrize("payload", [*RECORDED, RECORDED_NO_TEMP])
def test_recorded_messages_verify_only_with_their_own_key(keys, payload):
    assert sim.verifies(payload, keys[("cairo", "main")])
    assert not sim.verifies(payload, keys[("cairo", "reference")])
    assert not sim.verifies(payload, keys[("aswan", "main")])


def test_canonical_keeps_the_firmware_text_and_empties_null():
    canonical, _ = sim.canonical_from_message(RECORDED_NO_TEMP)
    assert canonical == "tt1|cairo|main|3203958926|1|1797100266923|5.000|1.0000|5.000|"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('"voltage_v":18.000', '"voltage_v":18.001'),
        ('"seq":1,', '"seq":2,'),
        ('"ts":1797', '"ts":1798'),
    ],
)
def test_a_changed_value_is_rejected(keys, old, new):
    tampered = RECORDED[0].replace(old, new)
    assert tampered != RECORDED[0]
    assert not sim.verifies(tampered, keys[("cairo", "main")])


def test_published_messages_are_found_in_noisy_console_output():
    console = "\n".join(
        [
            "[emu] virtual AP 'esp32sim' bssid 02:53:49:4d:00:01 channel 1 (WPA2-PSK)",
            "publish: waiting for the clock (NTP)",
            f"publish: ok seq=1 {RECORDED[0]}",
            "mqtt: connected to 10.0.2.2:1883",
            f"publish: ok seq=9 {RECORDED[1]}",
            '[emu] --exit-on "publish: ok seq=9" matched on uart0 at t=12.0s',
        ]
    )
    assert sim.published_messages(console) == RECORDED


def test_identity_argument_accepts_only_known_nodes():
    assert sim._identity("aswan/reference") == ("aswan", "reference")
    for bad in ("cairo", "cairo/", "giza/main", "cairo/main/x", "../main"):
        with pytest.raises(sim.argparse.ArgumentTypeError):
            sim._identity(bad)


def test_windows_paths_become_wsl_paths():
    assert sim._wsl_path("C:\\3abood\\Graduation project\\repo\\x.bin") == (
        "/mnt/c/3abood/Graduation project/repo/x.bin"
    )


def _write_config(tmp_path: Path, **changes) -> Path:
    cfg = sim.yaml.safe_load(sim.DEFAULT_CONFIG.read_text(encoding="utf-8"))
    for key, value in changes.items():
        section, _, field = key.partition("__")
        if field:
            cfg[section][field] = value
        else:
            cfg[section] = value
    path = tmp_path / "hil.yaml"
    path.write_text(sim.yaml.safe_dump(cfg), encoding="utf-8")
    return path


def test_the_smoke_config_loads():
    cfg = sim.load_config(sim.DEFAULT_CONFIG)
    assert cfg["hil"]["nodes"] == ["cairo/main", "aswan/reference"]
    assert cfg["timestep_s"] * 1000 == sim.DEFAULT_PERIOD_MS


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"broker__host": "test.mosquitto.org"}, "local broker"),
        ({"broker__port": 8883}, "local broker"),
        ({"hil__nodes": ["cairo/inverter"]}, "expected SITE/DEVICE"),
        ({"hil__nodes": []}, "hil.nodes is empty"),
        ({"hil__readings": 0}, "hil.readings"),
        ({"duration_days": 0.0001}, "too short"),
        ({"run_path": "python"}, "run_path: hil"),
    ],
)
def test_a_config_the_emulated_boards_cannot_follow_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        sim.load_config(_write_config(tmp_path, **change))
