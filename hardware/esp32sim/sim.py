"""The scripted simulation: one emulated node in esp32sim, its signed readings checked (P0.8).

    uv run python hardware/esp32sim/sim.py setup     # once: esp32sim, pinned commit + patches
    uv run python hardware/esp32sim/sim.py run --site cairo --device main --readings 3

`run` builds the node's firmware (hardware/firmware/build.py), boots it in esp32sim on an ESP32-S3
with an emulated INA226, and waits until it has published N readings to the Mosquitto broker on
this laptop (127.0.0.1:1883, which must be running). Each reading's signature is then checked
here, in Python, with the node's own placeholder key, the way the gateway's Verifier will check
it. The exit status is 0 only if all N verify. `--verify-with SITE/DEVICE` checks them with
another node's key instead: that run must fail, which shows a wrong key is caught.

The emulated network's clock is fixed (`--epoch`, served by esp32sim's own SNTP server, patch
0002), so no internet is needed and timestamps start from the same point in every run (they can
differ by a millisecond or so: the network goes through real sockets). esp32sim runs on Linux; on
Windows this script runs it inside WSL (hardware/README.md).
"""

import argparse
import hashlib
import hmac
import json
import re
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BUILD_PY = REPO / "hardware" / "firmware" / "build.py"
BUILD_ROOT = REPO / "hardware" / "firmware" / "build"
SIM_KEYS_H = REPO / "hardware" / "firmware" / "node" / "src" / "config" / "sim_keys.h"
SITES = ("cairo", "aswan", "alexandria")
DEVICES = ("main", "reference")
DEFAULT_EPOCH = 1782864000  # 2026-07-01 00:00:00 UTC
BROKER = ("127.0.0.1", 1883)
PUBLISHED = re.compile(r"publish: ok seq=(\d+) (\{.*\})")
MESSAGE_FIELDS = ("site_id", "device_id", "boot_id", "seq", "ts")
MESSAGE_FIELDS += ("voltage_v", "current_a", "power_w", "temperature_c")

# Runs esp32sim from its directory, which the Linux side knows (ESP32SIM_DIR or setup.sh's default).
LAUNCH = (
    'cd "${ESP32SIM_DIR:-$HOME/.cache/trusttwin/esp32sim}" && exec ./target/release/esp32sim "$@"'
)


def load_sim_keys(path: Path = SIM_KEYS_H) -> dict[tuple[str, str], bytes]:
    """The emulated boards' placeholder keys, read from the firmware's own header (one per node)."""
    text = path.read_text(encoding="utf-8")
    found = re.findall(r'\{"([a-z]+)", "([a-z]+)", "(SIM-ONLY-NOT-A-REAL-KEY[^"]*)"\}', text)
    return {(site, device): key.encode() for site, device, key in found}


def canonical_from_message(payload: str) -> tuple[str, str]:
    """Rebuilds the provisional canonical string from a message's own text, as the Verifier would.

    Numbers stay the text the firmware wrote (`parse_float=str`), never floats, so no rounding can
    make the rebuilt string differ from the signed one. `null` becomes an empty field.
    """
    msg = json.loads(payload, parse_float=str, parse_int=str)
    parts = [msg["v"]] + ["" if msg[f] is None else msg[f] for f in MESSAGE_FIELDS]
    return "|".join(parts), msg["sig"]


def verifies(payload: str, key: bytes) -> bool:
    canonical, sig = canonical_from_message(payload)
    expected = hmac.new(key, canonical.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def published_messages(console: str) -> list[str]:
    """The JSON of every reading the firmware reports as published, in order."""
    return [m.group(2) for m in PUBLISHED.finditer(console)]


def _linux_command(script: list[str]) -> list[str]:
    """The command as is on Linux; on Windows the same inside WSL, with repo paths translated."""
    if sys.platform != "win32":
        return script
    return ["wsl", "-e", *[_wsl_path(a) if a.startswith(str(REPO)) else a for a in script]]


def _wsl_path(arg: str) -> str:
    p = Path(arg)
    return f"/mnt/{p.drive.rstrip(':').lower()}{p.as_posix()[len(p.drive) :]}"


def _run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    # Fixed tools (wsl, bash, python, esp32sim) and arguments built in this file; no shell string
    # is built from user input: site and device are checked against fixed lists by argparse.
    return subprocess.run(cmd, check=False, **kwargs)  # noqa: S603


def setup() -> int:
    return _run(_linux_command(["bash", str(HERE / "setup.sh")])).returncode


def _broker_is_up() -> bool:
    try:
        with socket.create_connection(BROKER, timeout=2):
            return True
    except OSError:
        return False


def run(
    site: str,
    device: str,
    readings: int,
    epoch: int,
    verify_with: tuple[str, str],
    build_firmware: bool = True,
) -> int:
    if not _broker_is_up():
        print(f"no MQTT broker on {BROKER[0]}:{BROKER[1]}: start Mosquitto (hardware/README.md)")
        return 2
    fw = BUILD_ROOT / f"esp32sim-{site}-{device}"
    if build_firmware:
        build = [sys.executable, str(BUILD_PY), "--target", "esp32sim", "--site", site]
        if _run([*build, "--device", device], capture_output=True, text=True).returncode != 0:
            print("firmware build failed: run hardware/firmware/build.py on its own to see why")
            return 2
    elif not (fw / "node.ino.bin").is_file():
        print(f"--no-build, but {fw.relative_to(REPO)} has no firmware: build it first")
        return 2
    args = ["--chip", "s3", "--board", "custom", "--device", "0:0x40:ina226"]
    args += ["--boot", "rom", "--rom", "roms/esp32s3_rev0_rom.elf"]
    args += ["--bootloader", str(fw / "node.ino.bootloader.bin")]
    args += ["--ptable", str(fw / "node.ino.partitions.bin"), "--app", str(fw / "node.ino.bin")]
    args += ["--console", "both", "--no-dump", "--wifi", "ssid=esp32sim,psk=esp32sim-pass"]
    args += ["--net", f"nat,epoch={epoch}", "--max-seconds", str(30 + 6 * readings)]
    args += ["--exit-on", f"publish: ok seq={readings}", "--timeout", "300s"]
    print(f"== esp32sim: {site}/{device}, {readings} readings, clock {epoch}")
    sim = _run(
        _linux_command(["bash", "-c", LAUNCH, "esp32sim", *args]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    messages = published_messages(sim.stdout + sim.stderr)
    if len(messages) < readings:
        tail = "\n".join((sim.stdout + sim.stderr).splitlines()[-15:])
        print(f"only {len(messages)} of {readings} readings published (esp32sim {sim.returncode}):")
        print(tail)
        return 1

    key = load_sim_keys()[verify_with]
    ok = 0
    for payload in messages[:readings]:
        msg = json.loads(payload, parse_float=str)  # the numbers as the firmware wrote them
        good = verifies(payload, key) and (msg["site_id"], msg["device_id"]) == (site, device)
        ok += good
        print(
            f"seq {msg['seq']}: {msg['voltage_v']} V {msg['current_a']} A {msg['power_w']} W "
            f"temp {msg['temperature_c'] or 'none'}  ts {msg['ts']}  "
            f"signature {'OK' if good else 'REJECTED'} ({verify_with[0]}/{verify_with[1]} key)"
        )
    print(f"{ok} of {readings} readings verified")
    return 0 if ok == readings else 1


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
    r = sub.add_parser("run", help="boot one node and check its signed readings")
    r.add_argument("--site", choices=SITES, default="cairo")
    r.add_argument("--device", choices=DEVICES, default="main")
    r.add_argument("--readings", type=int, default=3)
    r.add_argument("--epoch", type=int, default=DEFAULT_EPOCH, help="emulated clock, Unix seconds")
    r.add_argument("--verify-with", type=_identity, help="check with this node's key instead")
    r.add_argument("--no-build", action="store_true", help="use the firmware already built (CI)")
    args = parser.parse_args()
    if args.command == "setup":
        return setup()
    if args.readings < 1:
        parser.error("--readings must be at least 1")
    verify_with = args.verify_with or (args.site, args.device)
    return run(args.site, args.device, args.readings, args.epoch, verify_with, not args.no_build)


if __name__ == "__main__":
    sys.exit(main())
