# Threat model

**Owner:** Seat 6 (Stage 1 draft). **Status:** draft, not started. The lists below are a starting point.

## Assets

- Integrity of measurements from the main and reference panels
- Device keys (main, reference) and broker certificates
- Cleaning decisions and the relay / robot command path
- Quarantine log and stored evidence
- Availability of the telemetry path

## Attackers

| Attacker | Capability | Example |
|---|---|---|
| Outsider, no credentials | Network access only | Publishes unsigned or forged data |
| Network man-in-the-middle | Reads, modifies or delays traffic | Tamper, replay, delay, burst |
| Single-key compromise | Holds the main panel key | Valid-key forgery with slow drift |
| Full compromise | Holds both keys | Forgery on both channels |
| Broker-level attacker | Abuses MQTT features | Retained-message injection, wildcard subscription |
| Clock attacker | Shifts device time | Replay inside the timestamp window |

## Attack list

Maps to experiments 5–12 in [`experiments.md`](experiments.md).

## Known limits

- A forgery consistent with physics on every path may go undetected. Its miss rate is measured and reported,
  separately for single-key and full-key compromise.
