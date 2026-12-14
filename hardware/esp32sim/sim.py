"""The scripted simulation: emulated nodes in esp32sim, their signed readings checked (P0.8).

    uv run python hardware/esp32sim/sim.py setup   # once: esp32sim, pinned commit + patches
    uv run python hardware/esp32sim/sim.py run     # experiments/configs/p0.8-hil-smoke.yaml
    uv run python hardware/esp32sim/sim.py run --config experiments/configs/<other>.yaml

`run` reads a C14 config with `run_path: hil` (experiments/README.md): its `hil` section names the
nodes, the readings per node and the emulated clock. For each node it builds the firmware
(hardware/firmware/build.py, one reading every `timestep_s`), boots it in esp32sim on an ESP32-S3
with an emulated INA226 and DS18B20 (patch 0003), and waits until it has published that many
readings to the Mosquitto broker on this laptop (127.0.0.1:1883, which must be running). Each
reading's signature is then checked here, in Python, with the node's own placeholder key, as the
gateway's Verifier will, in message format v1 (docs/message-spec.md) through P0.3's reference,
scripts/message_vector.py. The exit status is 0 only if every reading verifies.
`--verify-with SITE/DEVICE` checks them all with one node's key instead: that run must fail, which
shows a wrong key is caught.

Every run writes a log to experiments/runs/hil/ (gitignored): the config and its SHA-256, the seed,
the git commit, and every message with its verdict. The clock is the config's `epoch_s`, served by
esp32sim's own SNTP server (patch 0002), so no internet is needed; timestamps can differ by a
millisecond or so between runs, because the network goes through real sockets. esp32sim has no
random input yet, so the config's seed is recorded but not used. esp32sim runs on Linux; on Windows
this script runs it inside WSL (hardware/README.md).
"""

import argparse
import hashlib
import hmac
import importlib.util
import json
import re
import socket
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BUILD_PY = REPO / "hardware" / "firmware" / "build.py"
BUILD_ROOT = REPO / "hardware" / "firmware" / "build"
SIM_KEYS_H = REPO / "hardware" / "firmware" / "node" / "src" / "config" / "sim_keys.h"
SITES = ("cairo", "aswan", "alexandria")
DEVICES = ("main", "reference")
DEFAULT_CONFIG = REPO / "experiments" / "configs" / "p0.8-hil-smoke.yaml"
DEFAULT_PERIOD_MS = 5000  # the firmware's TT_PERIOD_MS when build.py is not given --period-ms
RUNS = REPO / "experiments" / "runs" / "hil"  # gitignored: one JSON log per run
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
# The firmware logs each payload on one line, its LFs as spaces (v1 values hold no whitespace).
PUBLISHED = re.compile(r"publish: ok seq=(\d+) (v=\S+(?: \S+)*)")
ONEWIRE_PIN = 4  # TT_ONEWIRE_PIN in hardware/firmware/node/src/config/node_config.h
DEFAULT_TEMPERATURE_C = 25.0  # the emulated DS18B20 when the config gives no hil.temperature_c

# Runs esp32sim from its directory, which the Linux side knows (ESP32SIM_DIR or setup.sh's default).
LAUNCH = (
    'cd "${ESP32SIM_DIR:-$HOME/.cache/trusttwin/esp32sim}" && exec ./target/release/esp32sim "$@"'
)


def load_sim_keys(path: Path = SIM_KEYS_H) -> dict[tuple[str, str], bytes]:
    """The emulated boards' placeholder keys, read from the firmware's own header (one per node)."""
    text = path.read_text(encoding="utf-8")
    found = re.findall(r'\{"([a-z]+)", "([a-z]+)", "(SIM-ONLY-NOT-A-REAL-KEY[^"]*)"\}', text)
    return {(site, device): key.encode() for site, device, key in found}


def _load_message_vector():
    """P0.3's reference for message format v1 (scripts/message_vector.py), loaded by path.

    One Python copy of the format until P1.1's library exists; then this script should use that.
    """
    path = REPO / "scripts" / "message_vector.py"
    spec = importlib.util.spec_from_file_location("message_vector", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


message_vector = _load_message_vector()


def parse_payload(payload: str) -> dict[str, str]:
    """The fields of a v1 payload, as text. Raises ValueError unless it is exactly the ten
    canonical lines in order and a final `sig` line, each `name=value`."""
    names = [*message_vector.FIELDS, "sig"]
    lines = payload.split("\n")
    if len(lines) != len(names):
        raise ValueError(f"{len(lines)} lines, v1 has {len(names)}")
    fields = {}
    for name, line in zip(names, lines, strict=True):
        key, sep, value = line.partition("=")
        if key != name or not sep or not value:
            raise ValueError(f"expected {name}=..., got {line!r}")
        fields[name] = value
    return fields


def verifies(payload: str, key: bytes) -> bool:
    """True when `payload` is a well-formed v1 payload whose signature is right under `key`."""
    try:
        fields = parse_payload(payload)
    except ValueError:
        return False
    return hmac.compare_digest(message_vector.sign(fields, key), fields["sig"])


def published_messages(console: str) -> list[str]:
    """The payload of every reading the firmware reports as published, in order, with its LFs."""
    return [m.group(2).replace(" ", "\n") for m in PUBLISHED.finditer(console)]


def _linux_command(script: list[str]) -> list[str]:
    """The command as is on Linux; on Windows the same inside WSL, with repo paths translated."""
    if sys.platform != "win32":
        return script
    return ["wsl", "-e", *[_wsl_path(a) if a.startswith(str(REPO)) else a for a in script]]


def _wsl_path(arg: str) -> str:
    """A Windows path as WSL sees it (C:\\x -> /mnt/c/x). PureWindowsPath, so it means the same
    on any OS: the tests run it on Linux in CI."""
    p = PureWindowsPath(arg)
    return f"/mnt/{p.drive.rstrip(':').lower()}{p.as_posix()[len(p.drive) :]}"


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    # Fixed tools (wsl, bash, python, esp32sim) and arguments built in this file; no shell string
    # is built from user input: site and device are checked against fixed lists by argparse.
    return subprocess.run(cmd, check=False, **kwargs)  # noqa: S603


def setup() -> int:
    return _run(_linux_command(["bash", str(HERE / "setup.sh")])).returncode


def _broker_is_up(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


def load_config(path: Path) -> dict:
    """Reads a C14 config for a scripted run and checks the parts this script relies on.

    The emulated firmware knows one broker, the laptop's own (esp32sim maps its gateway to
    127.0.0.1:1883), so a config naming any other broker is refused rather than silently ignored.
    """
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    problems = []
    if not isinstance(cfg, dict) or cfg.get("run_path") != "hil" or "hil" not in cfg:
        raise ValueError(f"{path}: needs run_path: hil and a hil section (experiments/README.md)")
    hil = cfg["hil"]
    broker = cfg.get("broker") or {}
    if broker.get("host", "127.0.0.1") not in LOCAL_HOSTS or broker.get("port", 1883) != 1883:
        problems.append("the emulated boards publish only to the local broker on port 1883")
    for node in hil.get("nodes") or []:
        try:
            _identity(str(node))
        except argparse.ArgumentTypeError as err:
            problems.append(str(err))
    if not hil.get("nodes"):
        problems.append("hil.nodes is empty")
    temp = hil.get("temperature_c", DEFAULT_TEMPERATURE_C)
    if isinstance(temp, bool) or not isinstance(temp, int | float) or not -55 <= temp <= 125:
        problems.append("hil.temperature_c must be a number from -55 to 125 (the DS18B20's range)")
    for key in ("readings", "epoch_s"):
        if not isinstance(hil.get(key), int) or isinstance(hil.get(key), bool) or hil[key] < 1:
            problems.append(f"hil.{key} must be a positive integer")
    if not isinstance(cfg.get("timestep_s"), int) or cfg["timestep_s"] < 1:
        problems.append("timestep_s must be a whole number of seconds for the firmware")
    if not problems and cfg["duration_days"] * 86400 < 15 + cfg["timestep_s"] * hil["readings"]:
        problems.append("duration_days is too short for hil.readings at timestep_s")
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    return cfg


def run_node(site: str, device: str, cfg: dict, verify_with: tuple[str, str], keys: dict) -> dict:
    """Boots one node in esp32sim and verifies the readings it published. Returns the log entry."""
    readings, epoch = cfg["hil"]["readings"], cfg["hil"]["epoch_s"]
    fw = BUILD_ROOT / f"esp32sim-{site}-{device}"
    temp_centi = round(cfg["hil"].get("temperature_c", DEFAULT_TEMPERATURE_C) * 100)
    args = ["--chip", "s3", "--board", "custom", "--device", "0:0x40:ina226"]
    args += ["--device", f"{ONEWIRE_PIN}:{temp_centi}:ds18b20"]
    args += ["--boot", "rom", "--rom", "roms/esp32s3_rev0_rom.elf"]
    args += ["--bootloader", str(fw / "node.ino.bootloader.bin")]
    args += ["--ptable", str(fw / "node.ino.partitions.bin"), "--app", str(fw / "node.ino.bin")]
    args += ["--console", "both", "--no-dump", "--wifi", "ssid=esp32sim,psk=esp32sim-pass"]
    args += ["--net", f"nat,epoch={epoch}", "--max-seconds", str(int(cfg["duration_days"] * 86400))]
    args += ["--exit-on", f"publish: ok seq={readings}", "--timeout", "300s"]
    print(
        f"== {site}/{device}: {readings} readings, clock {epoch}, checked with the "
        f"{verify_with[0]}/{verify_with[1]} key"
    )
    sim = _run(
        _linux_command(["bash", "-c", LAUNCH, "esp32sim", *args]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    console = sim.stdout + sim.stderr
    entry = {"node": f"{site}/{device}", "verify_with": "/".join(verify_with)}
    entry |= {"esp32sim_exit": sim.returncode, "readings": []}
    messages = published_messages(console)[:readings]
    for payload in messages:
        try:
            msg = parse_payload(payload)
        except ValueError as err:
            entry["readings"].append({"message": payload, "verified": False, "malformed": str(err)})
            print(f"   malformed payload ({err}): REJECTED")
            continue
        good = verifies(payload, keys[verify_with]) and (msg["site_id"], msg["device_id"]) == (
            site,
            device,
        )
        entry["readings"].append({"message": payload, "verified": good})
        print(
            f"   seq {msg['seq']}: {msg['voltage_v']} V {msg['current_a']} A {msg['power_w']} W "
            f"{msg['temperature_c']} C  boot {msg['boot_id']}  ts {msg['ts']}  "
            f"{'OK' if good else 'REJECTED'}"
        )
    entry["verified"] = sum(r["verified"] for r in entry["readings"])
    entry["passed"] = len(messages) == readings and entry["verified"] == readings
    if len(messages) < readings:
        print(f"   only {len(messages)} of {readings} published (esp32sim exit {sim.returncode}):")
        print("\n".join("   " + line for line in console.splitlines()[-15:]))
        entry["console_tail"] = console.splitlines()[-40:]
    return entry


def run(
    config: Path, verify_with: tuple[str, str] | None = None, build_firmware: bool = True
) -> int:
    try:
        cfg = load_config(config)
    except (OSError, ValueError, yaml.YAMLError) as err:
        print(err)
        return 2
    broker = cfg.get("broker") or {}
    host, port = broker.get("host", "127.0.0.1"), broker.get("port", 1883)
    if not _broker_is_up(host, port):
        print(f"no MQTT broker on {host}:{port}: start Mosquitto (hardware/README.md)")
        return 2
    nodes = [_identity(str(n)) for n in cfg["hil"]["nodes"]]
    period_ms = cfg["timestep_s"] * 1000
    for site, device in nodes:
        fw = BUILD_ROOT / f"esp32sim-{site}-{device}"
        if build_firmware:
            build = [sys.executable, str(BUILD_PY), "--target", "esp32sim", "--site", site]
            build += ["--device", device, "--period-ms", str(period_ms)]
            if _run(build, capture_output=True, text=True).returncode != 0:
                print(f"firmware build failed for {site}/{device}: run build.py to see why")
                return 2
        elif not (fw / "node.ino.bin").is_file():
            print(f"--no-build, but {fw.relative_to(REPO)} has no firmware: build it first")
            return 2
        elif period_ms != DEFAULT_PERIOD_MS:
            print(f"--no-build uses firmware built with the default {DEFAULT_PERIOD_MS} ms period,")
            print(f"but the config asks for timestep_s {cfg['timestep_s']}: drop --no-build")
            return 2

    keys = load_sim_keys()
    started = datetime.now(UTC)
    log = {
        "experiment": cfg["experiment"],
        "config": config.resolve().relative_to(REPO).as_posix(),
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "seed": cfg["seed"],
        "git_commit": _git_commit(),
        "started_utc": started.isoformat(timespec="seconds"),
        "nodes": [run_node(s, d, cfg, verify_with or (s, d), keys) for s, d in nodes],
    }
    log["passed"] = all(n["passed"] for n in log["nodes"])
    RUNS.mkdir(parents=True, exist_ok=True)
    out = RUNS / f"{cfg['experiment']}-{started:%Y%m%dT%H%M%SZ}.json"
    out.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    total = sum(n["verified"] for n in log["nodes"])
    wanted = len(nodes) * cfg["hil"]["readings"]
    print(f"{total} of {wanted} readings verified; run log {out.relative_to(REPO).as_posix()}")
    return 0 if log["passed"] else 1


def _git_commit() -> str:
    head = _run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True)
    dirty = _run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True)
    commit = head.stdout.strip() or "unknown"
    return commit + ("-dirty" if dirty.stdout.strip() else "")


def _identity(text: str) -> tuple[str, str]:
    site, _, device = text.partition("/")
    if site not in SITES or device not in DEVICES:
        raise argparse.ArgumentTypeError(f"expected SITE/DEVICE, e.g. cairo/main, got {text!r}")
    return site, device


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup", help="esp32sim at the pinned commit with our patches")
    r = sub.add_parser("run", help="run the nodes of a hil config and check their readings")
    r.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="C14 config, run_path hil")
    r.add_argument("--verify-with", type=_identity, help="check every node with this node's key")
    r.add_argument("--no-build", action="store_true", help="use the firmware already built (CI)")
    args = parser.parse_args()
    if args.command == "setup":
        return setup()
    return run(args.config, args.verify_with, not args.no_build)


if __name__ == "__main__":
    sys.exit(main())
