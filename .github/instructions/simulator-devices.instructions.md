---
applyTo: "src/trusttwin/simulator/**,src/trusttwin/devices/**"
---

# Plant simulator and virtual devices: path-specific rules

Narrows `AGENTS.md` hard rules 1, 3, 4 and 5.

## Simulator

- Deterministic: every random draw comes from a `numpy.random.Generator` seeded from the config. Same config and
  seed give the same day, byte for byte.
- Faults (dust, shading, series resistance, stuck or biased sensor) change the physical signal. Their labels go to
  a **separate** file under `labels/` or the run's label output, never as a field in the readings the devices
  publish.
- Simulates two panels per site: 100 W main and 10 W reference, each with its own rated Isc and coefficients. A
  fault can hit one panel or both (shading scenario 2 needs both cases).
- Weather comes from PVGIS hourly data for the three sites (Cairo, Aswan, Alexandria). The simulator models more
  detail than the twin (contract C6), so the twin is never checked against itself.
- Simulated time comes from the Clock interface so experiments can run a day in seconds. The bridge (C17) uses
  the same simulated time to drive the emulated boards on a compressed day.

## Virtual devices

- One device per panel per site. Each has its own `site_id` + device ID, KeyProvider instance, certificate (from
  P2.1) and topic scope. Never share or reuse the other panel's key or identity, even in tests.
- Readings come through the Sensor interface and time through the Clock interface, never directly. The ESP32
  firmware in `hardware/` is the same device in C++; keep the two in step through the message spec, not by
  sharing code.
- Messages follow `docs/message-spec.md` and are signed with the shared signing library in `trusttwin.common`;
  no local copy of the signing code.
- Link-drop buffering resends in order with the original sequence numbers and timestamps.
- Never log key material or full signed payloads that include it.
