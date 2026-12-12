"""The Wokwi live-simulation project stays consistent with the firmware (P0.8 step 5).

Wokwi reports a wrong pin name or a missing chip only when someone starts the simulator, so these
checks catch drift at test time instead: the chip's sliders exist in its C code, the wiring uses the
firmware's pins, and wokwi.toml points at what hardware/firmware/build.py produces.
"""

import json
import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WOKWI = REPO / "hardware" / "wokwi"
NODE_CONFIG = REPO / "hardware" / "firmware" / "node" / "src" / "config" / "node_config.h"


def _toml() -> dict:
    return tomllib.loads((WOKWI / "wokwi.toml").read_text(encoding="utf-8"))


def _diagram() -> dict:
    return json.loads((WOKWI / "diagram.json").read_text(encoding="utf-8"))


def _define(name: str) -> str:
    match = re.search(rf"^#define {name} (\S+)", NODE_CONFIG.read_text(encoding="utf-8"), re.M)
    assert match, f"{name} not defined in node_config.h"
    return match.group(1)


def _connected(diagram: dict, a: str, b: str) -> bool:
    return any({c[0], c[1]} == {a, b} for c in diagram["connections"])


def test_every_chip_has_its_wasm_and_json_beside_it():
    for chip in _toml()["chip"]:
        wasm = WOKWI / chip["binary"]
        assert wasm.is_file(), f"{wasm} missing: run hardware/wokwi/build_chip.py"
        assert wasm.read_bytes()[:4] == b"\0asm", f"{wasm} is not WebAssembly"
        assert wasm.with_suffix(".json").is_file()
        assert wasm.with_suffix(".c").is_file(), "the chip's source must be in the repo"


def test_chip_sliders_and_attributes_are_read_by_the_c_code():
    chip_json = json.loads((WOKWI / "chips" / "ina226.chip.json").read_text(encoding="utf-8"))
    source = (WOKWI / "chips" / "ina226.chip.c").read_text(encoding="utf-8")
    names = {c["id"] for c in chip_json["controls"]}
    diagram_attrs = next(p for p in _diagram()["parts"] if p["type"] == "chip-ina226")["attrs"]
    names |= set(diagram_attrs)
    for name in names:
        assert f'attr_init_float("{name}"' in source, f"{name} is not read by ina226.chip.c"
    for pin in ("SCL", "SDA"):
        assert pin in chip_json["pins"]


def test_wiring_uses_the_firmware_pins():
    diagram = _diagram()
    assert _connected(diagram, "ina:SDA", f"esp:{_define('TT_I2C_SDA')}")
    assert _connected(diagram, "ina:SCL", f"esp:{_define('TT_I2C_SCL')}")
    assert _connected(diagram, "temp:DQ", f"esp:{_define('TT_ONEWIRE_PIN')}")


def test_main_node_has_the_main_shunt():
    """The diagram runs the Cairo main node, so the chip uses the main panel's 0.01 ohm shunt."""
    assert "wokwi-cairo-main" in _toml()["wokwi"]["firmware"]
    ina = next(p for p in _diagram()["parts"] if p["type"] == "chip-ina226")
    assert float(ina["attrs"]["shuntOhms"]) == 0.01


def test_firmware_path_is_what_build_py_produces():
    firmware = (WOKWI / _toml()["wokwi"]["firmware"]).resolve()
    expected = REPO / "hardware" / "firmware" / "build" / "wokwi-cairo-main" / "node.ino.merged.bin"
    assert firmware == expected
