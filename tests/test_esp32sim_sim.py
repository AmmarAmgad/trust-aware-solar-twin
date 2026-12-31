"""The scripted simulation's checks, without the emulator (P0.8).

hardware/esp32sim/sim.py decides pass or fail from the console text esp32sim prints, so the parsing
and verification are tested here on real messages recorded from the emulated boards. The end-to-end
run needs esp32sim and a broker; CI runs it as its own job.
"""

import importlib.util
from pathlib import Path

import pytest

from trusttwin.common.message import FIELDS

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sim", REPO / "hardware" / "esp32sim" / "sim.py")
sim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sim)

# Published in esp32sim on 2026-12-14 by the smoke config (message format v1, emulated DS18B20 at
# 31.5 C): cairo/main and aswan/reference, each signed with its own placeholder key.
CAIRO_MAIN = (
    "v=1\nsite_id=cairo\ndevice_id=main\nboot_id=1d874c26d53ea561\nseq=1\nts=1782864007007\n"
    "voltage_v=5.000\ncurrent_a=1.000\npower_w=5.000\ntemperature_c=31.50\n"
    "sig=05e67a3f58cf2823523bcf5ff42b105e9e5e305c146785a3c676174a136907e5"
)
ASWAN_REFERENCE = (
    "v=1\nsite_id=aswan\ndevice_id=reference\nboot_id=7c72ca49bbaa6e85\nseq=1\nts=1782864006984\n"
    "voltage_v=5.000\ncurrent_a=0.100\npower_w=0.500\ntemperature_c=31.50\n"
    "sig=60d87e656f8e22e954d10d416f4f6ce506acf8170dfae1c62adcd9d537ad09e1"
)
# Published live by cairo/main in Wokwi on 2026-12-14 (DS18B20 41.5 C, sliders at 18 V / 5 A).
WOKWI_CAIRO_MAIN = (
    "v=1\nsite_id=cairo\ndevice_id=main\nboot_id=35e6677686b2b65d\nseq=1\nts=1797282686951\n"
    "voltage_v=18.000\ncurrent_a=5.000\npower_w=90.000\ntemperature_c=41.50\n"
    "sig=243a1877396c352f989a9a352bdc877b28cc0ad0cabab09961d79359cb23ea63"
)
RECORDED = {
    "esp32sim cairo/main": (("cairo", "main"), CAIRO_MAIN),
    "esp32sim aswan/reference": (("aswan", "reference"), ASWAN_REFERENCE),
    "wokwi cairo/main": (("cairo", "main"), WOKWI_CAIRO_MAIN),
}


@pytest.fixture(scope="module")
def keys() -> dict[tuple[str, str], bytes]:
    return sim.load_sim_keys()


def test_one_placeholder_key_per_node(keys):
    assert len(keys) == 6
    assert len(set(keys.values())) == 6
    assert all(k.startswith(b"SIM-ONLY-NOT-A-REAL-KEY") for k in keys.values())


@pytest.mark.parametrize("name", list(RECORDED))
def test_recorded_messages_verify_only_with_their_own_key(keys, name):
    node, payload = RECORDED[name]
    assert sim.verifies(payload, node, keys)
    others = [k for k in keys if k != node]
    assert not any(sim.verifies(payload, other, keys) for other in others)


def test_payload_fields_are_the_v1_lines_in_order():
    fields = sim.parse_payload(CAIRO_MAIN)
    assert list(fields) == [*FIELDS, "sig"]
    assert fields["boot_id"] == "1d874c26d53ea561"
    assert fields["temperature_c"] == "31.50"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("voltage_v=5.000", "voltage_v=5.001"),
        ("seq=1\n", "seq=2\n"),
        ("ts=1782", "ts=1783"),
        ("boot_id=1d87", "boot_id=1d88"),
        ("temperature_c=31.50", "temperature_c=31.5"),  # same number, other text: still rejected
    ],
)
def test_a_changed_value_is_rejected(keys, old, new):
    tampered = CAIRO_MAIN.replace(old, new)
    assert tampered != CAIRO_MAIN
    assert not sim.verifies(tampered, ("cairo", "main"), keys)


@pytest.mark.parametrize(
    "payload",
    [
        CAIRO_MAIN.replace("\n", "\r\n"),  # CRLF is never a v1 separator
        "\n".join(reversed(CAIRO_MAIN.split("\n"))),  # fields out of order
        CAIRO_MAIN.replace("temperature_c=31.50\n", ""),  # a missing field
        CAIRO_MAIN + "\nextra=1",
        "",
    ],
)
def test_a_malformed_payload_never_verifies(keys, payload):
    assert not sim.verifies(payload, ("cairo", "main"), keys)


def test_published_messages_are_found_in_noisy_console_output():
    one_line = CAIRO_MAIN.replace("\n", " ")
    console = "\n".join(
        [
            "[emu] virtual AP 'esp32sim' bssid 02:53:49:4d:00:01 channel 1 (WPA2-PSK)",
            "publish: waiting for the clock (NTP)",
            "publish: sensor missing: temperature_c",
            f"publish: ok seq=1 {one_line}",
            "mqtt: connected to 10.0.2.2:1883",
            f"publish: FAILED seq=2 {one_line}",
            '[emu] --exit-on "publish: ok seq=1" matched on uart0 at t=12.0s',
        ]
    )
    assert sim.published_messages(console) == [CAIRO_MAIN]


def test_onewire_pin_matches_the_firmware():
    config_h = REPO / "hardware" / "firmware" / "node" / "src" / "config" / "node_config.h"
    assert f"#define TT_ONEWIRE_PIN {sim.ONEWIRE_PIN}" in config_h.read_text(encoding="utf-8")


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
        ({"hil__temperature_c": 130}, "temperature_c"),
        ({"hil__feed": "simulator"}, "hardware/bridge/bridge.py"),
    ],
)
def test_a_config_the_emulated_boards_cannot_follow_is_refused(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        sim.load_config(_write_config(tmp_path, **change))


def test_a_reading_with_a_missing_sensor_is_found_and_parsed():
    """Empty values survive the firmware's one-line serial log (LF written as a space)."""
    payload = CAIRO_MAIN.replace("temperature_c=31.50", "temperature_c=")
    one_line = payload.replace("\n", " ")
    console = f"publish: sensor missing: temperature_c\npublish: ok seq=1 {one_line}"
    assert sim.published_messages(console) == [payload]
    assert sim.parse_payload(payload)["temperature_c"] == ""
