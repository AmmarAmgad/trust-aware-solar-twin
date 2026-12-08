# Chapter: Foundations (P0)

Introduction, requirements and design. Each P0 task adds its section; the P0 gate checks that the chapter is
complete ([README](README.md)).

## Requirements and evaluation plan (P0.1)

**What was built.** A software requirements specification ([`docs/design/srs.md`](../design/srs.md)) that turns
the supervisor-approved scope of [`plan.md`](../plan.md) §2 into 96 numbered requirements: 67 functional ones
across the 19 features (eleven parts of the core trust system, the supervisor's seven features and the assistant)
and 29 non-functional ones (security, reproducibility, data and labels, performance, usability, portability,
maintainability and safety). Thirteen use cases with a use-case diagram describe how the system is used, including
the attacker's misuse case. The evaluation plan ([`docs/experiments.md`](../experiments.md)) lists 26
experiments, each with the systems or baselines it compares, the run paths (Python devices, emulated firmware, real
boards), its metrics and its planned config, and defines 39 metrics with their units.

**Why.** Every later phase has to show that a feature works, not only that it exists. Fixing now which metric
decides each requirement and which experiment reports it means P5 measures exactly what the plan promised, and a
gap shows up as a requirement without an experiment rather than as a missing table at the end. Requirements say
what the system must do, never how, so the design stays with the tasks that own each contract.

Three choices shape the evaluation:

- **Targets.** Fixed targets only where a check must never fail (for example, every tampered reading rejected, no
  decision made on untrusted data) or where the plan sets one (conformal coverage of at least 90 %). Every other
  metric is measured and compared across systems A–E without a pass mark, since the plan sets none and a number
  chosen before any data exists would be a guess.
- **Four new experiments.** Acceptance checks (E-23: automated tests plus an inspection checklist, pass or fail per
  requirement at each phase gate); the soiling forecast's accuracy (E-24), so predictive fault detection is
  measured; clean days (E-25), the baseline of twin error, false alarms and timing that every other result depends
  on; and an explanation check (E-26), so explainable AI is judged on whether its explanations point to the right
  physical signals, not only on whether they exist.
- **Experiment config (contract C14).** One format for every experiment: required fields (seed, the systems to run
  on the same data, sites, duration, timestep, run path) and optional sections for faults, attacks, response,
  prices, cleaning, energy, federated learning and the assistant. Prices sit in each config so every result records
  the prices behind it; attack entries must carry a rate cap and may target only a local or explicitly isolated
  broker.

**Evidence.** `tests/test_srs_traceability.py` checks in CI that every feature has requirements, every requirement
has a verification method, a metric and an existing experiment, every experiment answers a requirement, and the
traceability table matches the requirements. `tests/test_experiment_configs.py` checks every committed config
against C14, including the rate cap and the broker restriction. Details: [handoff](../handoff/P0/P0.1.md).
