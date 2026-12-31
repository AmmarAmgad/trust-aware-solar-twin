# Hardware: firmware and the simulated boards

One ESP32-S3 firmware for both nodes of a site (main panel and reference panel). It reads an INA226 (voltage,
current, power) and a DS18B20 (panel temperature), signs every reading with HMAC-SHA256 and publishes it over MQTT.
Until real boards arrive in P6 it runs on two simulators, both against the Mosquitto broker on your laptop:

- **Wokwi for VS Code**, the live view: a wired board with sliders for the panel's voltage and current.
- **esp32sim**, the scripted run: one command boots the emulated nodes, collects their readings and checks every
  signature. CI runs it too.

Set up in P0.8 ([decision 0010](../docs/decisions/0010-public-repo-and-hardware-simulation-tools.md)). The rules
for this folder are in [`.github/instructions/hardware.instructions.md`](../.github/instructions/hardware.instructions.md).

**Message format:** v1 from P0.3 ([`docs/message-spec.md`](../docs/message-spec.md), contract C1, still a draft):
ten `name=value` lines joined by LF, then `sig=<hex>`, on topic `twin/v1/<site>/<device>/reading`. The firmware
reproduces the spec's two test vectors byte for byte (a pytest checks it, and the board itself checks vector 1 at
boot). The format lives in `firmware/node/src/trusttwin/canonical.*` and `message.*`; `esp32sim/sim.py` checks it
through P0.3's `scripts/message_vector.py` until P1.1's library exists. Two rules P0.8 had to decide, both now in the
spec:

- **A missing sensor:** the reading is still sent, with the missing values empty (`voltage_v=`) and signed, and the
  serial log says `publish: sensor missing: …`. Never a made-up number. (P0.8 first skipped such a reading; the gate
  P0 review put the empty value into C1 so the gateway sees the failed sensor.)
- **Rounding:** values are rounded half away from zero to the spec's decimals (4.2105 A → `4.211`).

## Contents

| Path | What |
|---|---|
| `firmware/node/` | The sketch: `node.ino` (Wi-Fi, sensors, clock, MQTT), `src/trusttwin/` (SHA-256, HMAC, v1 canonical string and payload, INA226 maths: no hardware calls), `src/config/` (target, site, node; the SIM-ONLY keys), `sketch.yaml` (pinned versions) |
| `firmware/build.py` | Builds one node, or all 12 variants (`--all`) |
| `firmware/test/` | C++ tests of the signing and node logic and the link-drop buffer, run on the PC by `tests/test_firmware_signing.py` |
| `wokwi/` | Wokwi project (`wokwi.toml`, `diagram.json`) and the INA226 custom chip (`chips/`, rebuilt by `build_chip.py`) |
| `esp32sim/` | `setup.sh` (esp32sim at a pinned commit + our four `patches/`), `sim.py` (the scripted run) |
| `parts/` | [Parts list v0](parts/parts-list-v0.md) |
| `bridge/` | The simulated plant drives the emulated boards (P1.8): `feed.py` (contract [C17](../docs/design/hardware-bridge.md)), `bridge.py` (the runner) |

## Versions

| Tool | Version | Pinned in |
|---|---|---|
| arduino-cli | 1.6.0 | CI (`.github/workflows/hardware.yml`); install this one |
| Arduino-ESP32 core | 3.3.13 (not 4.x: it removed the mbedTLS HMAC call, decision 0010) | `firmware/node/sketch.yaml` |
| PubSubClient / OneWire / DallasTemperature | 2.8 / 2.3.8 / 4.1.0 | `sketch.yaml` |
| Board | ESP32-S3 (`esp32:esp32:esp32s3`), 1.3 MB app partition; the firmware uses 72 % | `sketch.yaml` |
| Mosquitto | 2.x (tested 2.1.4 on Windows, the Ubuntu package in CI) | listens on localhost only |
| esp32sim | commit `120c5dd` (main, 2026-12-11, after v0.4.0) + 4 patches | `esp32sim/setup.sh`, `esp32sim/patches/` |
| Rust (to build esp32sim) | stable (tested 1.100.1) | not pinned |
| WSL (Windows only) | WSL 2, Ubuntu (tested 26.04 LTS), mirrored networking | `%USERPROFILE%\.wslconfig` |
| Wokwi for VS Code | extension `wokwi.wokwi-vscode`, free Community license (renew every 30 days) | |
| clang (only to rebuild the Wokwi chip) | 21, target wasm32-wasi; `wokwi-api.h` pinned by SHA-256 | `wokwi/build_chip.py` |

Changing a version: change it here and where it is pinned, rebuild, run the checks below, and say so in your
task's handoff. Switching a tool needs a decision record (0011).

## Setup on Windows

About an hour the first time, most of it downloads and the esp32sim build. Use **PowerShell** for the commands
below (Git Bash rewrites `/mnt/...` paths it passes to `wsl`).

1. **arduino-cli and Mosquitto:**
   ```powershell
   winget install --id ArduinoSA.CLI --exact
   winget install --id EclipseFoundation.Mosquitto --exact
   ```
   Open a new terminal afterwards. Mosquitto installs as a Windows service that starts with Windows and, with no
   config of its own, listens only on `127.0.0.1` and `::1` port 1883. Check: `Get-Service mosquitto` shows
   *Running*.
2. **ESP32 support for arduino-cli:**
   ```powershell
   arduino-cli config init
   arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
   arduino-cli core update-index
   arduino-cli lib update-index
   arduino-cli core install esp32:esp32@3.3.13
   ```
   About 2.5 GB. The libraries come with the first build (the `sketch.yaml` profile); `lib update-index` matters
   if the Arduino IDE was installed before, because its old library index does not know the pinned versions and
   the build then stops with "Library 'DallasTemperature' not found". If you also use the Arduino
   IDE, it shares this folder: its `esp32:esp32` core becomes 3.3.13 too.
3. **WSL 2 with Ubuntu** (only for esp32sim; Wokwi does not need it). In PowerShell **as administrator**:
   ```powershell
   wsl --install
   ```
   Restart. If `wsl --status` then says *virtualization is not enabled* or the Virtual Machine Platform is still
   pending, a Windows Update is waiting in front of it: **Settings → Windows Update → Restart now** (a plain
   restart is not enough), then `wsl --install -d Ubuntu`. Create your Linux user and password when Ubuntu opens.
   Then make Ubuntu the **default** distribution, because `sim.py` runs `wsl` without naming one, and Docker
   Desktop, if you have it, makes its own distribution the default: `wsl --set-default Ubuntu`. Check with
   `wsl -l -v`: Ubuntu has the `*`.
4. **Mirrored networking**, so Ubuntu reaches the broker on Windows' `127.0.0.1`. Create
   `%USERPROFILE%\.wslconfig` with:
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```
   then `wsl --shutdown`.
5. **Build tools and Rust inside Ubuntu** (open the *Ubuntu* app):
   ```bash
   sudo apt update && sudo apt install -y build-essential pkg-config libssl-dev git curl
   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
   ```
6. **esp32sim**, back in PowerShell in the repo: `uv run python hardware/esp32sim/sim.py setup`. It fetches the
   pinned commit (27 MB), applies our patches and builds with 2 jobs (about 7 minutes; more jobs ran out of
   memory in WSL's default 4 GB), then downloads the boot ROMs. It lives in `~/.cache/trusttwin/esp32sim` inside
   Ubuntu; running setup again does nothing unless a patch changed.
7. **Wokwi** (for the live view): install the *Wokwi Simulator* extension in VS Code, then **F1 → Wokwi: Request a
   New License** and pick the free Community license in the browser.

## Setup on Linux

Steps 1, 2, 5, 6 and 7 above with your package manager: Mosquitto from it (`sudo apt install mosquitto`,
localhost-only by default), arduino-cli 1.6.0 from [its releases](https://github.com/arduino/arduino-cli/releases),
then the same `arduino-cli` and `sim.py setup` commands. No WSL, no `.wslconfig`.

## Build the firmware

```powershell
uv run python hardware/firmware/build.py --target wokwi --site cairo --device main
uv run python hardware/firmware/build.py --all        # 6 nodes x 2 targets, what CI builds
```

Targets: `esp32sim` and `wokwi` (they differ only in Wi-Fi name, broker host and time server). Sites: `cairo`,
`aswan`, `alexandria`. Devices: `main`, `reference`. Output: `hardware/firmware/build/<target>-<site>-<device>/`
(gitignored), with a suffix when a setting differs from its default (`--period-ms`, `--time-scale`,
`--time-epoch-s`, `--broker-port`). `build.py` compiles a copy in `build/_stage/` and keeps the object files, so only
the first build compiles the ESP32 core. A plain `arduino-cli compile` stops with an error on purpose: the target, site and node are set by
`build.py`. There is no real-board target before P6.4.

## Live simulation (Wokwi)

1. Mosquitto running; build the Wokwi firmware for Cairo main (above).
2. Open the `hardware/wokwi` folder in VS Code. If a blue **Restricted Mode** bar appears, click *Manage → Trust*:
   Wokwi does not run in an untrusted folder.
3. **F1 → Wokwi: Start Simulator.** The board boots, joins `Wokwi-GUEST` and publishes every 5 s to your broker
   through `host.wokwi.internal` (Wokwi's built-in gateway; nothing else to install). The INA226 panel has sliders
   for voltage and current; click the DS18B20 to change the temperature.
4. Watch the messages: `mosquitto_sub -h 127.0.0.1 -t "twin/v1/+/+/reading" -v` (on Windows the tool is in
   `C:\Program Files\mosquitto\`).

Wokwi runs a little slower than real time, so the board's clock slowly falls behind and the Verifier's 5 s window marks
readings `late` after a minute or two. Restart the simulation to set the clock again; for timing use esp32sim.

Another node: change the two paths in `wokwi/wokwi.toml` to that node's build, and for a reference node set the
INA226's `shuntOhms` in `diagram.json` to `0.1` (and update `tests/test_wokwi_project.py`, which checks they match).
The chip's source is `wokwi/chips/ina226.chip.c`; after changing it run `uv run python hardware/wokwi/build_chip.py`
(needs `clang lld wasi-libc libclang-rt-21-dev-wasm32`, inside WSL on Windows) and commit the new `.wasm`.

## Scripted simulation (esp32sim)

```powershell
uv run python hardware/esp32sim/sim.py run                                   # the smoke config
uv run python hardware/esp32sim/sim.py run --config experiments/configs/<name>.yaml
uv run python hardware/esp32sim/sim.py run --verify-with cairo/reference     # must fail: wrong key
```

A run reads a C14 config with `run_path: hil` (default
[`experiments/configs/p0.8-hil-smoke.yaml`](../experiments/configs/p0.8-hil-smoke.yaml): Cairo main and Aswan
reference, 3 readings each). For every node it builds the firmware, boots it on an emulated ESP32-S3 with
esp32sim's INA226 model and our DS18B20 model (patch 0003), waits for the readings to reach your broker and verifies each signature in Python with that
node's key. Exit status 0 only if all verify. Every run writes a log to `experiments/runs/hil/` (gitignored): the
config and its hash, the seed, the git commit and every message with its verdict. One node takes about a minute,
plus a firmware build when something changed.

In esp32sim the INA226 reads its fixed defaults (5.000 V across 10 mV of shunt: 1.000 A on main, 0.100 A on the
reference), and the DS18B20 reads the config's `hil.temperature_c` (default 25.0; the smoke config uses 31.5).
For real values use the bridge (next section). Because the emulator's clock and random generator start the same way,
two runs of the same config give the same `boot_id`; within one run every boot still gets its own. That is what
makes a run reproducible, and it is why **every run writes to its own new reading store**
([`experiments/README.md`](../experiments/README.md)): a second run into the first run's store is the same messages
again, and the Verifier rejects them as replays, correctly. Real boards draw a truly random `boot_id`.

How it reaches your laptop: esp32sim's NAT sends the board's traffic out through ordinary sockets. Patch 0001 makes
its gateway `10.0.2.2` mean your laptop's `127.0.0.1`, which is the broker address the firmware uses there; so the
emulated firmware can reach any service on your laptop, not only the broker (fine for our own firmware). Patch 0002
lets esp32sim's own time server answer on the gateway, so the clock is the config's `epoch_s` and no internet is
needed; timestamps can still differ by a millisecond between runs. Patch 0003 adds a DS18B20 model to esp32sim
(`--device PIN[:CENTI_C]:ds18b20`): it follows the firmware's bit-banged 1-Wire on GPIO 4 by timing (reset and
presence, read and write slots, ROM search, scratchpad with CRC), with Rust unit tests in the patch.

## Simulated plant to emulated boards (the bridge)

```powershell
uv run python scripts/download_data.py pvgis      # once: the simulator's weather
uv run python hardware/bridge/bridge.py           # a whole simulated day, about 5 minutes
uv run python hardware/bridge/bridge.py --config experiments/configs/p1.8-hil-link-drop.yaml    # about 1 minute
```

The plant simulator's voltage, current and panel temperature go into the emulated INA226 and DS18B20 of two boards
running at the same time. Our firmware reads, signs and publishes; the bridge passes every message to the real
Verifier (P1.5) with a new store, and compares what was stored with the simulator. Exit status 0 only if every
reading arrived, none was rejected and all match. Each run gets a folder in `experiments/runs/hil/` with `run.json`
(the result), `store.sqlite`, the feeds and the consoles. What is fed, how simulated time passes 300 times faster
and what "match" means is contract [C17](../docs/design/hardware-bridge.md).

The boards run at real time, so close heavy programs first: a board that cannot keep up falls behind the gateway's
clock and its readings become `stale`.

When the broker is out of reach the firmware keeps up to 60 signed readings and resends them, oldest first, with
their original `seq` and `ts` (FR-DEV-03). They are in memory only, so a restart loses them. A message sent in the
moment the link dies can still be lost, because MQTT QoS 0 does not confirm delivery; the gap in `seq` shows it.

## Keys

- The firmware holds only placeholder keys, `SIM-ONLY-NOT-A-REAL-KEY-<site>-<device>-…`, one per node in
  `firmware/node/src/config/sim_keys.h`. Main and reference never share one; a test checks the prefix and that all
  six differ.
- They exist only for the simulators. Real boards get their own keys by provisioning in P6.4 (tried on a spare board
  first); a real key never goes into Git, a log or a serial print. The firmware never prints its key.
- The firmware refuses to publish if a self-test fails at boot (RFC 4231 HMAC, and the spec's test vector 1, whose
  key is the spec's public test key and is used for nothing else) or it has no key.

## Checks

```powershell
uv run pytest                      # includes the firmware's C++ tests (g++ natively or inside WSL; skipped if neither)
uv run ruff check . ; uv run ruff format --check .
uv run python hardware/firmware/build.py --all
uv run python hardware/esp32sim/sim.py run
uv run python hardware/bridge/bridge.py --config experiments/configs/p1.8-hil-link-drop.yaml
```

CI runs pytest in the `check` job; `.github/workflows/hardware.yml` builds all 12 variants and runs the smoke
config with the right key (must pass) and the wrong key (must fail), then the bridge's link-drop run, whenever
`hardware/` or the code the bridge uses (shared code, simulator, devices, Verifier, store) changes.

## Problems we met

| Problem | Fix |
|---|---|
| `wsl --install` then *virtualization is not enabled*, though it is | A pending Windows Update blocks the Virtual Machine Platform; Settings → Windows Update → Restart now |
| esp32sim build very slow or killed | Out of memory in WSL: build with 2 jobs (`setup.sh` does; `ESP32SIM_JOBS` changes it) |
| `cargo: command not found` from `wsl -e` | rustup puts cargo in `~/.cargo/bin`, which non-login shells miss; `setup.sh` looks there |
| Firmware in esp32sim cannot reach the broker | Patch 0001 (gateway → laptop's localhost); check `.wslconfig` has mirrored networking |
| Firmware waits for the clock in esp32sim | It used `pool.ntp.org` over the internet; now patch 0002 and the config's `epoch_s` |
| Every emulated boot had the same `boot_id` | The emulator's random generator starts the same; `boot_id` now mixes in the boot time |
| esp32sim had no DS18B20, so every v1 reading was skipped | Patch 0003: our own DS18B20 model in esp32sim |
| Every firmware build took 5 minutes | Settings passed as compiler flags recompiled the ESP32 core each time; `build.py` now writes them to a header |
| Wokwi does nothing on *Start Simulator* | VS Code's Restricted Mode: trust the folder |
| Wokwi ran at about 60 % speed and every reading was `stale` | The firmware asked the DS18B20 without a pause while it converted; it now asks every 10 ms |
| Wokwi's terminal freezes and *Start Simulator* does nothing | VS Code's extension host hung (seen once, after a program at the other end of the connection was killed): **F1 → Developer: Restart Extension Host** |
| `build_chip.py`: HTTP 403 for `wokwi-api.h` | The server refuses Python's default User-Agent; the script sends a generic one |
| Git Bash: `wsl … /mnt/c/...` says *No such file* | Git Bash rewrites the path; run `wsl` from PowerShell |
| Arduino IDE projects build with a newer ESP32 core | arduino-cli and the IDE share their data folder; switch back in the IDE's Boards Manager if needed |
