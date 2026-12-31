"""hardware/firmware/build.py without the compiler (P1.8): settings, output folders and reuse.

A build that silently kept another node's settings would sign with the wrong identity, and a stale
one would test old firmware, so what decides both is tested here with a stand-in compiler.
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fw", REPO / "hardware/firmware/build.py")
fw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fw)

FAST = {"TT_PERIOD_MS": 1000, "TT_TIME_SCALE": 300, "TT_TIME_EPOCH_S": 1687216200}


@pytest.fixture
def compiler(tmp_path, monkeypatch):
    """A small sketch and a compiler that records its calls; `calls.status` is its exit status."""
    sketch = tmp_path / "hardware" / "firmware" / "node"
    (sketch / "src" / "config").mkdir(parents=True)
    (sketch / "node.ino").write_text("void loop() {}\n", encoding="utf-8")
    (sketch / "src" / "config" / "node_config.h").write_text("// config\n", encoding="utf-8")
    monkeypatch.setattr(fw, "FIRMWARE", sketch.parent)
    monkeypatch.setattr(fw, "SKETCH", sketch)
    monkeypatch.setattr(fw, "BUILD_ROOT", sketch.parent / "build")
    monkeypatch.setattr(fw, "STAGE", sketch.parent / "build" / "_stage" / "node")

    class Calls(list):
        status = 0

    calls = Calls()

    def run(cmd, **_):
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        calls.append((out.name, (fw.STAGE / fw.SETTINGS_H).read_text(encoding="utf-8")))
        return subprocess.CompletedProcess(cmd, calls.status)

    monkeypatch.setattr(fw.subprocess, "run", run)
    return calls


def test_settings_header_names_the_node_and_only_changed_settings():
    lines = fw.settings_header("esp32sim", "cairo", "reference", FAST | {"TT_BROKER_PORT": 1883})
    defines = dict(line.split()[1:] for line in lines.splitlines() if line.startswith("#define"))
    assert defines.pop("TT_TARGET") == str(fw.TARGETS["esp32sim"])
    assert defines.pop("TT_SITE") == str(fw.SITES["cairo"])
    assert defines.pop("TT_DEVICE") == str(fw.DEVICES["reference"])
    assert defines == {name: str(value) for name, value in FAST.items()}


def test_defaults_match_the_firmware():
    header = (fw.SKETCH / "src" / "config" / "node_config.h").read_text(encoding="utf-8")
    for name, (default, _) in fw.DEFAULTS.items():
        assert f"#define {name} {default}\n" in header or f"#define {name} {default} " in header


def test_each_build_gets_its_own_node_settings(compiler):
    fw.build("cli", "esp32sim", "cairo", "main", {})
    fw.build("cli", "esp32sim", "cairo", "reference", FAST)
    (plain, first), (fast, second) = compiler
    assert plain == "esp32sim-cairo-main" and fast != "esp32sim-cairo-reference"
    assert first == fw.settings_header("esp32sim", "cairo", "main", {})
    assert second == fw.settings_header("esp32sim", "cairo", "reference", FAST)


def test_reuse_skips_only_an_unchanged_build(compiler):
    args = ("cli", "esp32sim", "cairo", "main", {})
    fw.build(*args, reuse=True)
    fw.build(*args, reuse=True)
    assert len(compiler) == 1
    (fw.SKETCH / "node.ino").write_text("void loop() { /* new */ }\n", encoding="utf-8")
    fw.build(*args, reuse=True)
    assert len(compiler) == 2
    fw.build(*args)  # a plain build always compiles
    assert len(compiler) == 3


def test_a_failed_build_is_never_reused(compiler):
    args = ("cli", "esp32sim", "cairo", "main", {})
    fw.build(*args)
    compiler.status = 1
    assert fw.build(*args) == 1
    compiler.status = 0
    fw.build(*args, reuse=True)
    assert len(compiler) == 3


def test_the_compiled_copy_follows_the_sketch(compiler):
    extra = fw.SKETCH / "old.cpp"
    extra.write_text("int old;\n", encoding="utf-8")
    fw.build("cli", "esp32sim", "cairo", "main", {})
    kept = (fw.STAGE / "node.ino").stat().st_mtime_ns
    extra.unlink()
    fw.build("cli", "esp32sim", "cairo", "reference", {})
    assert not (fw.STAGE / "old.cpp").exists()
    assert (fw.STAGE / "node.ino").stat().st_mtime_ns == kept  # untouched, so not recompiled


def test_the_firmware_does_not_wait_for_the_ds18b20_without_a_pause():
    """The library's own wait slowed Wokwi until every reading was stale (P1.8)."""
    code = (REPO / "hardware/firmware/node/node.ino").read_text(encoding="utf-8")
    assert "g_ds18b20.setWaitForConversion(false);" in code
    assert "delay(kDs18b20PollMs)" in code
