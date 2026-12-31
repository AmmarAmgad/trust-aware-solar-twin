# 0010 — Public repo, MIT license, and the hardware-simulation tools

- **Date:** 2026-12-08
- **Status:** Accepted; decisions 2, 4 and 6, the test findings and the method in decision 3 superseded by
  [0011](0011-hardware-approach-left-to-the-task-owners.md). Supersedes the `firmware/` location in
  [0002](0002-python-uv-monorepo.md).
- **Deciders:** Ammar (repo owner), for the team

## Context

Before re-planning, the team tested tools for simulating the ESP32-S3 nodes (main and reference) with our own
firmware. These were tool-selection tests only, kept outside the repo; **none of their code counts as done work**.
Every hardware task builds its part fresh in `hardware/`, using the tests' notes as a reference.

What the tests found:

- **Wokwi for VS Code** runs our firmware with a wiring diagram, a custom INA226 chip with live sliders
  (irradiance, dust, shading), a DS18B20, Wi-Fi, and MQTT to a broker on the laptop through its local gateway. Its
  free Community license covers open-source projects only and lasts 30 days, renewable, per person. It cannot be
  driven from scripts for custom chips, and its CI service is cloud-based with a monthly quota.
- **esp32sim** (MIT, Rust) runs the same firmware headless. With two small patches it accepts INA226 values over a
  local TCP feed and lets the emulated board reach a broker on the laptop, which lets scripts drive seeded scenarios
  and CI. The patches exist only as patch files from the test (no fork on GitHub). esp32sim does not emulate the
  DS18B20 (it reads -127 °C); Wokwi does.
- Firmware findings:
  - Arduino-ESP32 4.x removed the mbedTLS HMAC call we use, so the core is pinned to 3.3.x.
  - PubSubClient needs a 512-byte buffer for our messages.
  - The sequence number restarts at every reboot, so a reboot looks like a replay. The message needs a `boot_id`.
  - Emulation runs slower than real time, so device timestamps drift; the timestamp rules must allow for it.
- Hardware findings:
  - The 100 W INA226 needs an R010 shunt.
  - A charge controller is needed.
  - Each chain needs a fuse.
  - The DS18B20 needs a 4.7 kΩ pull-up.
- Other tools were looked at and not chosen. Velxio needs paid features for a local broker. SimulIDE, Tinkercad,
  Proteus and Fritzing don't support the parts or the workflow. KiCad stays for the final schematic (P5.8).

## Decision

1. **The repo becomes public under the MIT license** (`LICENSE`). This is what qualifies each member for Wokwi's
   free license. Before the switch: run the secret scan of the full history again, and remember that commit author
   emails become public.
2. **Wokwi for VS Code** is the tool for wiring and live, visual work. **esp32sim** is the tool for scripted, seeded
   runs, the HIL test set and CI. Both run the **same firmware**. P0.8 sets esp32sim up so nobody repeats the test
   setup by hand:
   - our two patches live in `hardware/` as patch files;
   - a script fetches upstream esp32sim at a pinned commit, applies them and builds it;
   - CI publishes the built simulator, so teammates download it and need no Rust;
   - one setup script installs arduino-cli with Arduino-ESP32 3.3.x.
   If the patches grow, we move to a fork on GitHub or offer them upstream. Until someone writes a OneWire model for
   esp32sim, its runs report no temperature, and HIL runs take the panel temperature from the simulator's output.
3. Hardware lives in **`hardware/`**: firmware, Wokwi project, custom chip and its build script, esp32sim setup,
   bridge (C17), parts lists and schematics. This replaces `firmware/` from decision 0002.
4. **Arduino-ESP32 is pinned to 3.3.x.** Moving to 4.x needs a new record.
5. **Keys in simulation:**
   - Firmware for the simulators may contain only placeholder keys whose value starts with
     `SIM-ONLY-NOT-A-REAL-KEY`, one per device identity (main and reference never share).
   - Real boards never use them. Their keys are provisioned per board in P6.4.
6. The message format gains `boot_id` and drift-aware timestamp rules. P0.3 writes them into the draft spec.

## Consequences

- Every member renews the Wokwi license every 30 days while using it. esp32sim needs no license.
- CI builds the firmware (P0.8) and boots the emulated nodes briefly (P1.8) on every PR.
  *Note, 31 Dec 2026 (P1.8, Ammar):* on every PR that changes something the boot check runs: the hardware folder, the
  shared code, the simulator, the devices, the Verifier or the store. A docs or dashboard PR does not wait for it.
- Wokwi's simulation shows the board side only. The battery, charge controller and load are sized in the plant
  simulator and energy manager (P4.8).
- If Wokwi's terms change, esp32sim alone still covers scripted runs and CI, and the live view (P4.8) covers the
  visual demo.
