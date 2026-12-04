# 0006 — Phase-based plan with the supervisor's seven features

- **Date:** 2026-12-04
- **Status:** Accepted
- **Deciders:** the team; supervisor approved the summary

## Context

The plan of 29 Nov 2026 was organised in five dated stages with seat rotation and COMMIT/STRETCH tags. The
supervisor then asked for seven features: predictive fault detection, explainable AI, uncertainty-aware diagnosis,
federated learning, autonomous cyber response, intelligent cleaning optimization and smart energy management. She
approved a summary in which the core trust system and these seven features are all required work.

## Decision

- Replace the stage plan with seven phases, P0–P6, each with seven tasks and a gate, **without dates**. P0 is
  analysis and design (requirements, architecture, threat model, UML) before any code.
- The core trust system (signed messages, broker hardening, twin + CUSUM, reference witness, AI diagnosis, trust
  score) and the seven features are all committed. There is no STRETCH category.
- Keep two optional items inside their tasks: hash-chained quarantine log (P2.2) and a GRU/LSTM comparison (P3.2).
- Drop the clear-sky / BH1750 third witness and the counterfactual shadow twin.
- Add a read-only Gemini assistant (P4.6) and three simulated sites (Cairo, Aswan, Alexandria) for federated
  learning, with a `site_id` field in the message format.
- The task list lives on the team board (`docs/dashboard/plan-data.js`), shown by the dev dashboard and rendered to
  `docs/plan-tasks.md`. The narrative plan is `docs/plan.md`.

## Consequences

- The old plan (`docs/plan.md` of 29 Nov, its PDF, `docs/gates.md`, `docs/seats-and-rotation.md`) is removed; Git
  history keeps it.
- Scope is larger: the seven features are the riskiest work and are spread over P3–P5 so each builds on trusted data.
- Without dates, progress is tracked by gates and the board; the team should agree informal targets per phase.
- Dependencies change only through a new decision record.
