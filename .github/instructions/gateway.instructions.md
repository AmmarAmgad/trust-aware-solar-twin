---
applyTo: "src/trusttwin/gateway/**"
---

# Gateway (Verifier, quarantine, twin, CUSUM, AI diagnosis, trust score): path-specific rules

Narrows `AGENTS.md` hard rules 1, 4 and 8.

## Labels never reach detectors

Nothing under `gateway/` may import from, open, or receive data from `labels/`, and no function here takes a
ground-truth field (true cause, injected fault type, attack flag) as input. The simulator writes faults into the
physical signal and labels to a separate file; the gateway only sees signed readings. Evaluation joins labels
with gateway output later, in `experiments/`. If a design seems to need labels here, stop: it's a leak.

## Verifier

- Fails closed: anything not positively verified (bad MAC, unknown device, old sequence number, timestamp outside
  the window, malformed message) is rejected and written to the quarantine log with its cause.
- Each reject cause has its own unit test. Clean traffic has a test too (no false rejections).
- The timestamp window comes from config, not a constant, because experiment 12 varies it.
- Time comes from the Clock interface, not the wall clock.

## Twin and physics

- Compare the 10 W reference and 100 W main panels through each panel's rated Isc and temperature coefficients
  (pvlib), never through raw power.
- Residual thresholds and CUSUM parameters come from config so experiments can tune them.

## Diagnosis and trust

- The classifier must be able to answer UNKNOWN; it never forces a cause.
- Only trusted diagnoses become cleaning decisions. A reading the trust score down-weights must not drive an EGP
  decision on its own.
- Models are trained in `experiments/`, split by day; the gateway only loads a saved model.
