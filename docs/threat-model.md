# Threat model

**Owner task:** P0.4. **Status:** draft, not started. The lists below are a starting point; P0.4 completes them and
maps every attack to an experiment.

## Assets

- Integrity of measurements from the main and reference panels of every site
- Device keys (main, reference) and broker certificates
- Trust state and the autonomous response (isolation, key-rotation approvals)
- Cleaning and energy decisions, and the relay / robot command path
- Quarantine log and stored evidence
- The federated global model
- The REST API, its accounts and roles; the Gemini API key
- Availability of the telemetry path

## Attackers

| Attacker | Capability | Example |
|---|---|---|
| Outsider, no credentials | Network access only | Publishes unsigned or forged data |
| Network man-in-the-middle | Reads, modifies or delays traffic | Tamper, replay, delay, burst |
| Single-key compromise | Holds the main panel key | Valid-key forgery with slow drift |
| Full compromise | Holds both keys of a site | Forgery on both channels |
| Detector-aware attacker | Knows the CUSUM threshold | Drift just under the alarm level |
| Broker-level attacker | Abuses MQTT features | Retained-message injection, wildcard subscription |
| Clock attacker | Shifts device time | Replay inside the timestamp window |
| Device-level attacker | Reboots a device, cuts a sensor, resets its clock | Sequence restart after reboot passed off as fresh data; tested on the emulated boards (P2.8) |
| Command attacker | Reaches the actuator path | Command injection on the simulated relay |
| API attacker | Reaches the dashboard API | Unauthenticated calls, role escalation, forged approvals |
| Prompt injector | Puts text where the assistant may read it | Instructions hidden in data to change answers or leak secrets |
| Poisoned federated site | Controls one site's training | Sends a poisoned model update |
| Decision manipulator | Forges data to trigger a decision | Fake soiling to cause a needless cleaning, fake load to drain the battery |

## Attack catalogue

Each attack maps to an experiment in [`experiments.md`](experiments.md).

## Security requirements

_P0.4 writes them as testable statements (for example "a message with a reused sequence number is rejected and
logged as INTEGRITY_VIOLATION")._

## Known limits

- A forgery consistent with physics on every path may go undetected. Its miss rate is measured and reported,
  separately for single-key and full-key compromise.
- Federated aggregation can limit, not remove, a poisoned site's effect.
