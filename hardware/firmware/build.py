"""Build the ESP32-S3 node firmware for one emulated node (P0.8).

    uv run python hardware/firmware/build.py --target esp32sim --site cairo --device main
    uv run python hardware/firmware/build.py --all   # every target, site and node (what CI does)

One firmware, many builds: the target (esp32sim or Wokwi), the site and the node are build-time
settings (`node/src/config/node_config.h`), passed to the compiler as plain numbers so no shell
quoting can break them. Output goes to `hardware/firmware/build/<target>-<site>-<device>/`
(gitignored): `node.ino.bin`, `node.ino.merged.bin` (a whole flash image, what Wokwi loads) and the
bootloader and partition table esp32sim loads.

Real boards are not a target here: their keys come from provisioning (P6.4), never from these
builds.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

FIRMWARE = Path(__file__).resolve().parent
SKETCH = FIRMWARE / "node"
BUILD_ROOT = FIRMWARE / "build"

TARGETS = {"esp32sim": 1, "wokwi": 2}
SITES = {"cairo": 1, "aswan": 2, "alexandria": 3}
DEVICES = {"main": 1, "reference": 2}
WINDOWS_ARDUINO_CLI = Path("C:/Program Files/Arduino CLI/arduino-cli.exe")


def find_arduino_cli() -> str:
    """arduino-cli from PATH, or where the winget package installs it on Windows."""
    found = shutil.which("arduino-cli")
    if found:
        return found
    if sys.platform == "win32" and WINDOWS_ARDUINO_CLI.exists():
        return str(WINDOWS_ARDUINO_CLI)
    sys.exit("arduino-cli not found: install it as hardware/README.md says")


def output_dir(target: str, site: str, device: str) -> Path:
    return BUILD_ROOT / f"{target}-{site}-{device}"


def build(cli: str, target: str, site: str, device: str, period_ms: int | None) -> int:
    defines = f"-DTT_TARGET={TARGETS[target]} -DTT_SITE={SITES[site]} -DTT_DEVICE={DEVICES[device]}"
    if period_ms is not None:
        defines += f" -DTT_PERIOD_MS={period_ms}"
    out = output_dir(target, site, device)
    cmd = [cli, "compile", "--profile", "esp32s3", "--warnings", "all"]
    cmd += ["--build-property", f"compiler.cpp.extra_flags={defines}"]
    cmd += ["--output-dir", str(out), str(SKETCH)]
    print(f"== {target} {site} {device} -> {out.relative_to(FIRMWARE.parents[1])}", flush=True)
    # A fixed tool path and arguments built from the fixed tables above; no shell is involved.
    return subprocess.run(cmd, check=False).returncode  # noqa: S603


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--target", choices=sorted(TARGETS), default="esp32sim")
    parser.add_argument("--site", choices=sorted(SITES), default="cairo")
    parser.add_argument("--device", choices=sorted(DEVICES), default="main")
    parser.add_argument("--period-ms", type=int, help="time between readings (default 5000)")
    parser.add_argument("--all", action="store_true", help="build every target, site and node")
    args = parser.parse_args()

    cli = find_arduino_cli()
    if args.all:
        jobs = [(t, s, d) for t in TARGETS for s in SITES for d in DEVICES]
    else:
        jobs = [(args.target, args.site, args.device)]
    failed = [job for job in jobs if build(cli, *job, args.period_ms) != 0]
    for job in failed:
        print(f"FAILED: {' '.join(job)}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
