---
applyTo: "hardware/**"
---

# Hardware (firmware, simulators, bridge, parts): path-specific rules

Narrows `AGENTS.md` hard rules 2, 3, 4 and 6. Tools and findings: decision 0010. Task 8 of P0–P5 and P6 work here.

## One firmware

- The same firmware runs in Wokwi, in esp32sim and on the real boards. No simulator-only branches in the signing,
  message or sensor code; simulator settings (Wi-Fi name, broker host) are build-time config.
- Arduino-ESP32 stays on 3.3.x (4.x removed the HMAC call we use). A change needs a decision record.
- Messages follow `docs/message-spec.md` (C1) exactly, including `boot_id`; the firmware's HMAC routine is tested
  against the spec's test vector in CI.
- The INA226 custom chip and its build script live here; the built `.wasm` is reproducible from the script.

## Keys

- Firmware source may contain only placeholder keys whose value starts with `SIM-ONLY-NOT-A-REAL-KEY`, one per
  device identity. Main and reference never share one, even in simulation.
- Real boards get keys by provisioning (P6.4), tried on a spare board first. A real key never enters Git, a log
  or a serial print.

## Bridge and runs

- The bridge (C17) feeds simulator values and simulated time to the emulated sensors. It reads the simulator's
  output, never `labels/`; HIL datasets keep labels in a separate file like every other run.
- Scripted runs (esp32sim) take a seeded config from `experiments/configs/` and log every run.
- Device attacks on the emulated boards follow `SECURITY.md`: local broker only, rate cap, kill switch, logged.

## Parts and wiring

- The Wokwi diagram, the parts list and (from P5.8) the KiCad schematic describe the same circuit; a change to one
  changes the others in the same PR.
- Every part in the final parts list is justified by a simulated number. Nothing is powered before the review in
  `docs/safety.md` (P6.1).
