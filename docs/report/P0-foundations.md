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

## System architecture (P0.2)

**What was built.** An architecture description ([`docs/architecture.md`](../architecture.md)) that places every
part of the system: a component diagram, a deployment diagram, the trust boundaries, the path of one reading
through the system, and the module boundaries in the code. A table of 27 components gives each one's package,
the machine and process it runs in, what it talks to and through which contract. It covers the eleven parts of the
core trust system, the supervisor's seven features, the assistant and the experiment runner.

**Why.** Eight people build these parts in parallel, often against contracts that do not exist yet. Deciding
now where each part runs and what it may depend on lets every later task start in the right package. The same
decisions also make two of the project's guarantees structural rather than a matter of discipline. The gateway
cannot see the ground truth it is judged against, because it never imports the simulator, devices, attacker or
experiments, or reads the labels folder. The simulated, emulated and real devices are interchangeable, because all
three publish the same signed message to the same broker.

Three choices shape the deployment:

- **One gateway laptop.** The broker, gateway, API with its SQLite store, plant simulator and federated server
  run on one laptop as separate processes; the browser runs anywhere on the LAN, emulated boards join from a
  developer PC once the broker has TLS, and the real boards join over Wi-Fi in P6. This matches the project's
  scale and needs no server hosting.
- **One gateway for three sites.** A single gateway process keeps its state per site. Only federated learning runs
  one client per site, which is where keeping raw data at its site matters.
- **Trust zones.** Devices, the broker, the browser and external services are treated as untrusted. Data crosses
  into the gateway only through the Verifier, and into the API only through login and roles; decisions use only
  data the trust gate passed. The threat model (P0.4) is drawn on these zones.

**Evidence.** `tests/test_architecture.py` checks in CI that every part of the plan's core trust system has a
component with its host, connections and protocol filled in, and that every component the requirements
specification names still exists. It also checks the import rules the guarantees above depend on. Details:
[handoff](../handoff/P0/P0.2.md).

## Data downloads and the labels format (P0.5)

**What was built.** One script, `scripts/download_data.py`, fetches the two external datasets into `data/`, which
is never committed: five years (2019–2023) of PVGIS hourly weather for the three sites, and the GPVS-Faults lab
dataset. A committed manifest, `scripts/data_checksums.json`, pins every request (PVGIS 5.3 `seriescalc`, radiation
database SARAH3 with ERA5 temperature and wind, a horizontal plane, fixed city-centre coordinates; GPVS-Faults
version 1, DOI 10.17632/n76t439f65.1, by file id) and the SHA-256 of every file. A download is kept only if its
checksum matches, and a file already on disk that does not match is never overwritten. `data/README.md` documents
the sources, the pins, the variables, the licences and the commands. The labels format, contract C5, is drafted
in `labels/README.md` as JSON Lines: a run record (experiment, config, seed, commit) followed by one record per
injected fault or attack, with the C14 entry's parameters copied unchanged.

**Why.** Every later result depends on these inputs, so "the same files on every laptop" has to be checked, not
trusted. A checksum turns a silent change at the source into a loud failure. PVGIS was tested before relying on
it: identical requests return identical bytes, so the raw file is hashed as downloaded and nothing needs
normalising. GPVS-Faults is CC BY 4.0, so the script downloads it from the publisher and the repository carries
only the citation. Labels are JSON Lines because fault and attack parameters are nested and differ per type; one
event per line still diffs cleanly. Where C5 depends on decisions other tasks own (the time basis, the node field
name, parameter names, per-message attack truth, file location, shading on both panels), the draft names each as
open with its owner instead of guessing.

**Evidence.** All 21 pinned files (3 PVGIS, 18 GPVS-Faults) were downloaded, deleted and downloaded again on
10 Dec 2026 with identical checksums; the GPVS-Faults checksums also equal the publisher's. 25 offline tests
(`tests/test_download_data.py`, `tests/test_labels_format.py`) cover the pinned requests, checksum handling,
retries and the C5 example, with HTTP mocked. A teammate's fresh-laptop run is the task's acceptance check and is
recorded in the [handoff](../handoff/P0/P0.5.md).
