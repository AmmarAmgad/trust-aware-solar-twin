---
applyTo: "src/trusttwin/gateway/**"
---

# Gateway (Verifier, quarantine, twin, CUSUM, diagnosis, trust, response, decisions): path-specific rules

Narrows `AGENTS.md` hard rules 1, 4, 8 and 9.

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

- The classifier must be able to answer UNKNOWN; it never forces a cause. A diagnosis result (contract C8) carries
  the cause, confidence, the conformal prediction set and the top SHAP features.
- Only trusted diagnoses become decisions. A reading the trust gate (C9) down-weights or rejects must not drive a
  cleaning or energy decision on its own.
- Models are trained in `experiments/`, split by day; the gateway only loads a saved model.

## Autonomous response and decisions

- The response (C10) is graded: down-weight, isolate (block the topic), continue on twin estimates, recover. Every
  action is logged with its reason. Key rotation never happens without a recorded human approval.
- Cleaning and energy decisions record the inputs they used (trust state, soiling forecast, cost, forecast weather)
  so the dashboard and the assistant can explain them.
- External forecasts (Open-Meteo) are inputs, not authority: a failed or odd forecast degrades the decision, it does
  not crash the pipeline. Tests mock them.
