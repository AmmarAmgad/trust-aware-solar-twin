# Chapter: Foundations (P0)

## Introduction

A small solar system loses output for many reasons: dust on the panel, a passing shadow, a loose connection, a
failing sensor, or someone sending false readings. To the owner every one of these looks the same, a drop in
power, yet each needs a different answer. Dust calls for cleaning, a fault for a repair, an attack for a security
response, and treating one as another costs money: cleaning a panel that is not dirty wastes water and labour,
and blaming an attack on dust leaves the attacker in place. Tools for small systems usually do one half of the job:
they either diagnose faults and take the data on trust, or watch for attacks and treat dust as noise.

This project builds a low-cost, trust-aware digital twin of a small solar microgrid that tells those causes apart.
Before a reading is believed it is checked three independent ways. **Cryptography:** each device signs its
readings, so a forged or replayed message is rejected. **Physics:** a model of the panel driven by the weather
predicts what it should produce, and a lasting gap means something is wrong. **A second physical witness:** a
small reference panel next to the main one sees the same sun, so a reading that a valid key signed but that
disagrees with real sunlight is still caught. Only readings that pass these checks earn trust; only a trusted
diagnosis becomes a decision about cleaning or energy use, priced in Egyptian pounds.

On top of this core the project delivers the seven features the supervisor requires: predictive fault detection,
explainable diagnosis, uncertainty-aware diagnosis, federated learning across sites, an autonomous cyber response,
cleaning optimisation and smart energy management, together with a read-only assistant that explains the system's
state in plain words. The system is simulated first: a plant simulator on real hourly weather for Cairo, Aswan and
Alexandria feeds virtual devices, and the same firmware that will run on the real boards is run in emulation. Real
ESP32-S3 boards and panels replace the simulated parts in the last phase, with no change to the rest of the system.

This chapter sets the foundations the rest of the work is built on. It states what the system must do and how each
claim will be measured (the requirements and evaluation plan), how the parts fit together (the architecture), what
a signed reading looks like on the wire (the message format), what an attacker could try and what defends against
it (the threat model), which data the experiments use and how ground truth is kept apart from the detectors (data
and labels), the physics of the panels, battery and sensors (the physics spec), the interfaces, store and API the
code shares (interfaces and store), and the firmware running on simulated boards (the hardware baseline). Each
section was written by the task that produced it and was reviewed at the end of the phase.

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
traceability table matches the requirements. The table also carries each feature's component and the contracts
(C1–C17) it owns or uses, and the test checks that every contract serves a feature, which closes the gate's
requirement → component → contract → experiment chain. In the gate P0 review (SRS version 2) the threat model's 27
security requirements that had no SRS requirement became NFR-SEC-08–34, and FR-CLN-03 now keeps its zero target
for attacks the checks can see while reporting dust imitated with a stolen key on its own line (threat model D-01). `tests/test_experiment_configs.py` checks every committed config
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
  run on one laptop as separate processes; the browser runs on the laptop until the API has HTTPS (P2.7) and
  anywhere on the LAN after, emulated boards join from a
  developer PC once the broker has TLS, and the real boards join over Wi-Fi in P6. This matches the project's
  scale and needs no server hosting.
- **One gateway for three sites.** A single gateway process keeps its state per site. Only federated learning runs
  one client per site, which is where keeping raw data at its site matters.
- **Trust zones.** Devices, the broker, the browser and external services are treated as untrusted. Data crosses
  into the gateway only through the Verifier, and into the API only through login and roles; decisions use only
  data the trust gate passed. The threat model (P0.4) is drawn on these zones.

The gate P0 review (15 Dec 2026) added the one actuator the requirements need, a load relay on the main node
commanded by the energy scheduler through the broker; kept the API on localhost until it has HTTPS; counted the
simulator's `plant-truth.csv` as ground truth next to the labels; and listed the open design questions (relay
command format, isolation that can recover, which connection a reject came over) with the tasks that decide them.

**Evidence.** `tests/test_architecture.py` checks in CI that every part of the plan's core trust system has a
component with its host, connections and protocol filled in, and that every component the requirements
specification names still exists. It also checks the import rules the guarantees above depend on. Details:
[handoff](../handoff/P0/P0.2.md).

## Message format and MQTT topics (P0.3)

**What was built.** Contract C1, the signed reading on the wire (`docs/message-spec.md`), and contract C16, the
topic and ACL policy (`broker/acl-policy.md`). A reading is a short block of `name=value` lines in a fixed order
— format version, `site_id`, `device_id`, a per-boot `boot_id`, `seq`, `ts`, the four measured values, then an
HMAC-SHA256 signature line. The signed bytes are the ten lines before the signature, joined by line feeds. The spec
also fixes the restart-safe sequence rule, the five-second timestamp window, the checks the Verifier runs and the
reason for each rejection, a sequence diagram of one reading, and two known-answer test vectors (main and
reference panels). The ACL policy fixes one publish topic per site and panel,
`twin/v1/{site_id}/{device_id}/reading`, the publish/subscribe matrix for the six devices, the gateway and the
dashboard, and the rules that keep the two panels apart. A standard-library script (`scripts/message_vector.py`)
recomputes the vectors.

**Why.** The simulated devices, the emulated boards and, in P6, the real boards must be interchangeable, which only
works if all three produce the same bytes and the same signature. A line-oriented format of integers and fixed
decimals was chosen over JSON because floating-point formatting and key order differ between Python and C, and the
P0 gate needs the ESP32 firmware to reproduce the vector exactly. The signature uses each device's own key, and the
two panels have separate keys and topics, so stealing the main panel's key does not let an attacker forge the
reference witness (decision 0003). The sequence rule resolves the restart problem: a reboot gets a new `boot_id` and
starts `seq` at 1, while a fresh timestamp plus the remembered last `(boot_id, seq)` rejects a replay across the
reboot. That decision has a consequence for the store, whose unique key must gain `boot_id`; it is handed to the
schema and store tasks rather than changed here. The format carries the current sensor's own `power_w` so the
current/voltage/power consistency check (physics spec §8.4) can run; the charge-controller state is left out of v1
and handed on.

**Evidence.** `tests/test_message_spec_vector.py` pins the field order, the canonical bytes, both signatures and the
topic tree, checks that the spec and the ACL agree on the topics and that devices may publish only their own panel,
and shows that a flipped byte or the other panel's key changes the signature. It also checks that the signatures in
the spec equal the script's output. `scripts/message_vector.py` reproduces the two vectors on a fresh clone. The
firmware reproducing them is the P0 gate and is P0.8's check. Details: [handoff](../handoff/P0/P0.3.md).

The gate P0 review (15 Dec 2026) reserved the load-relay command topic `twin/v1/{site_id}/main/command`, which
only the gateway may publish (decision 0012, FR-BRK-04), wrote down where each clock gets its time, and noted that the
publisher check waits for the broker's TLS identity (P2.1). It also set two C1 changes, each built in its own PR with
its code. First, a measurement the sensor could not give is sent as an empty, signed value (`voltage_v=`) instead of
the whole reading being skipped, so the gateway sees which sensor failed and never a made-up number (NFR-SEC-16).
The spec gained a third test vector for it, which the Python library and the firmware both reproduce, and the store
(C4 version 2) keeps the value as `NULL`. Second, readings resent after a link loss are stored as late instead of
being lost (threat-model finding D-06). Before, a device's buffered readings came back with their original
timestamps and every one was rejected as stale, so a short network cut lost the data for good. Now a reading older
than the 5 s window is stored and marked late when it belongs to the device's current boot and is at most 15 minutes
old (configurable); a new boot must still start with a fresh timestamp, so an old capture cannot be replayed as
late. Late readings are kept for history but never feed the trust state or a decision (NFR-SEC-08). A test that
cuts a Python device's link for five minutes shows all five buffered readings stored as late, where the old Verifier
rejected all five.

## Threat model (P0.4)

**What was built.** A threat model ([`docs/threat-model.md`](../threat-model.md)) that lists what the system protects, twelve
kinds of attacker and every point where data enters a more trusted part of the system. Its catalogue has 96 attacks in
eleven areas: the network, the broker, forgery with a stolen key, the devices and their clocks, the trust score, the AI
diagnosis, the decisions, the API, the assistant, federated learning and the supply chain. Each attack leads to at least
one of 78 security requirements and to an experiment, and each requirement names the task that builds it.

**Why.** Security requirements are only useful if each one answers a real attack and can be tested. The attacks were found
by taking each entry point in the architecture and asking the six STRIDE questions about it (false identity, changed data,
denied actions, leaks, loss of service, gained rights), then adding what STRIDE misses: physical tricks on the panels,
attacks on the AI, and attacks that turn our own defences against us. Risk is impact times ease, both scored from 1 to 3
before any defence. This gives 5 critical, 40 high, 40 medium and 11 low attacks, and tells the team what to build first.
We assume the attacker has read our code, since the repository is public.

Writing it exposed ten problems in the design while they are still cheap to fix. Three of them get around the trust check
itself. A stolen main-panel key can fake a slow loss that both the twin and the reference panel read as dust. The physics
checks are skipped when the main node reports a full battery, so the sender can switch them off. And nothing yet stops an
attacker from sending bad messages in an honest node's name until the system isolates it.

**Limits.** Six attacks keep a high risk even after every requirement is met, among them imitated dust and a forgery made
with both keys of a site. The experiments measure how often the forgeries succeed instead of claiming they are stopped.

**Evidence.** `tests/test_threat_model.py` checks in CI that every attack has a requirement and an existing experiment, that
every requirement is used and has a task, that each risk level follows from its scores, and that the coverage table is up
to date. It was shown to fail for 15 planted mistakes. Details: [handoff](../handoff/P0/P0.4.md).

The gate P0 review (15 Dec 2026) brought the threat model in line with the rest of Phase 0. Six of the ten design
problems are now settled in the design documents, among them framing an honest node (only rejects from a node's own
connection count against it) and passwords on the LAN (the API stays on localhost until it has HTTPS); four remain
for the tasks that build the fixes. Every requirement that depends on the message format was checked again against
its final rules. That check found one new attack, which our own missing-value rule opens: with a stolen key, an
attacker can leave the measurements empty so the physics checks have nothing to compare. It is now attack 97,
answered by the rule that a reading whose checks were skipped never raises trust. It also found a narrow gap in the
Verifier code: after a gateway restart, a message held back for under five seconds is accepted out of order, which
the code review of P1.5 fixes.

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

The gate P0 review (15 Dec 2026) met the task's last open check: a second teammate downloaded the data on another
laptop and every checksum matched. CI now downloads the PVGIS files too, cached on the checksum pins, so the
simulator's tests on real weather run on every pull request instead of being skipped. The review also gave the
experiment config a way to describe an unplugged sensor (the sensor fault's `missing` mode), and tightened two data
requirements: datasets are used only if their checksum matches, and GPVS-Faults, which has no dates, is split by
experiment file rather than by day.

## Physics spec (P0.6)

**What was built.** `docs/design/physics.md` is the single physics reference for the plant simulator, the digital
twin, the reference-panel check and the hardware choices. It fixes how PVGIS's horizontal weather becomes sunlight
on a south-facing panel tilted at the site's latitude, the parameters of the 100 W main and 10 W reference panels
(typical 12 V, 36-cell values, marked as placeholders until the real panels are chosen), two cell-temperature models,
the simulator's single-diode panel model, the twin's simpler PVWatts model, the four fault models with their
parameters, a lead-acid battery with a PWM charge controller and a small DC load, and how the INA226 and DS18B20
sensors are simulated. Twelve open questions are handed to the tasks that own them.

**Why.** The project tells faults from attacks by checking each reading against physics, so the simulator, the
twin and the reference check must share one set of models and numbers. The simulator is deliberately more detailed
than the twin (anisotropic sky, glass reflection, wind cooling, an I–V curve solve), so the twin is never checked
against itself. The reference panel is short-circuited through its current shunt, which makes its current
proportional to the sunlight reaching it: dividing each panel's current by its own rated short-circuit current puts
a 10 W and a 100 W panel on one scale, as hard rule 8 requires, while their raw powers cannot be compared at all.
Writing the models down early also surfaced consequences of the design: under a PWM controller the main panel gives
about 13 % less than its maximum power, so the twin must predict current rather than power; when the battery is
full the controller limits the panel and no comparison is possible; a small added series resistance is almost
invisible under PWM; and partial shading that trips a bypass diode can make the current collapse.

**Evidence.** The spec contains a worked example of the 10 W ↔ 100 W normalisation together with the Python code
that recomputes it with pvlib; extracted from the document and run, it gives an irradiance fraction of 0.800 from
the reference panel and an agreement ratio of 1.001 for a clean main panel and 0.951 with 5 % dust. The other
derived numbers (fitted single-diode parameters, temperature-model values, series-resistance effects, clear-sky
daily energy) were recomputed with pvlib while writing; the details are in the [handoff](../handoff/P0/P0.6.md).
These are design numbers on placeholder parts, not experimental results: P5 replaces them with measured and
simulated results from `experiments/`.

The gate P0 review (15 Dec 2026) closed what the simulator task had sent back to this spec. The nine rules the
simulator had to assume where the spec was silent (no current at night, how the controller behaves when the panel
cannot hold the battery voltage, how the load is drawn, how a step is averaged, and others) were checked and written
into the spec. The battery size had two values, 480 Wh here and 1200 Wh in the experiment config; the physics value
now holds, and the simulator refuses any other, so energy experiments can be configured. The review also closed a
security gap this spec had created: when the main node reports a full battery, the twin and the reference ratio
are skipped, so a forger could switch them off by reporting a high voltage. Because throttling can only lower the
current, the reference still bounds it from above on those steps, and what remains hidden is counted as not
checked, never as passed. Finally the spec now says what the reference check does with a missing value, and asks
the reference-check task how closely in time a main and a reference reading must be paired.

## Interfaces, store schema and API outline (P0.7)

**What was built.** The shared contracts the rest of the system is written against. In `trusttwin.common`:
a device identity (site and `main` or `reference`); the KeyProvider (C2), which signs for one device; the Sensor
and Clock (C3), which give readings and time without touching hardware; and the trust state and gate (C9): a
score from 0 to 100, the states normal, suspect and isolated, cut-offs read from config, and one gate that passes
only normal. In a new package, `trusttwin.store`, the SQLite schema of the reading store (C4): devices, readings,
quarantine, trust states, diagnoses, decisions, response actions, approvals and users. And the REST API outline
(C12): three roles (viewer, operator, admin), the six rights the requirements name mapped to them, and 27
endpoints with the lowest role allowed for each. Three design documents in `docs/design/` (`interfaces.md`,
`store.md`, `api.md`) explain them with a class diagram, an entity-relationship diagram and state diagrams for
trust and for key-rotation approval.

**Why.** These are the seams between eight people's work, so each was shaped to make a project rule hold by
construction rather than by care. The KeyProvider computes signatures and never hands out its key, so no other
code can log or leak a key. Time is an integer count of milliseconds in UTC everywhere (messages, store, labels),
so a signed timestamp never rounds and every part compares times the same way. There is one trust gate for the
whole system, and it fails closed. The store schema itself refuses rows that would break a rule even if another
task's code has a bug: a replayed reading cannot be stored twice, a decision that did not pass the trust gate
cannot be stored, only an admin can decide an approval, and a key rotation cannot be recorded without an approved
request for that device. The store is its own package so the API, which runs as a separate process, reads it and
passes approvals to the gateway through an `approvals` table instead of importing gateway code or opening a new
network channel; the table doubles as the record of who approved each rotation. Interfaces are Python Protocols,
so the simulated devices, the emulated boards and the real boards in P6 can each implement them without sharing a
base class.

**Evidence.** 122 new tests run in CI. Reusable contract checks (`tests/contract_checks.py`) hold any KeyProvider,
Sensor or Clock to C2 and C3, and P1.2 runs the same checks on its real implementations. `tests/test_common_trust.py`
covers every trust boundary and the gate; `tests/test_store_schema.py` creates the database (the task's acceptance
check) and shows each schema rule refusing a bad row; `tests/test_api_outline.py` checks the endpoint and rights
tables; `tests/test_architecture.py` checks that the store depends only on `common` and that the API never imports
the gateway. The main safety rules (the trust-gate check on decisions, the admin-only approval, the approved-
rotation check, the admin-only approve endpoint, the no-wall-clock rule and the store's import rule) were each
removed once to confirm their test fails without them. Details:
[handoff](../handoff/P0/P0.7.md).

The gate P0 review (15 Dec 2026) closed two gaps the threat model had found in this design. First, the store's
approval table is the only path from a human decision to a key rotation, yet with write access to the database
file a refused rotation could be turned into an approved one, moved to another device, used twice or approved by a
disabled admin; testing found five more such edits, including deleting the record. All nine are now refused by the
database itself (schema version 4), whatever the API does, and each refusal has a test that failed before the fix.
Second, any operator could start a saved experiment with attacks from the dashboard, while the project's safety
rules ask for a tested kill switch and a supervising student. Attack runs now have their own endpoint, open only to
an admin, which names the supervising student and starts only after the broker check and the kill-switch self-test.
The review also made every list endpoint cap its time range as well as its rows, and made the readings endpoint show
missing values and late readings as the message format now defines them.

## Hardware-simulation baseline (P0.8)

**What was built.** One firmware for the ESP32-S3 boards that will sit on every panel, and two simulators that
run it before any part is bought. The firmware reads the INA226 current/voltage/power sensor and the DS18B20
temperature sensor, writes the reading in message format v1, signs it with HMAC-SHA256 under the node's own key and
publishes it over MQTT to the local broker. Its signing code (SHA-256, HMAC, the canonical string) is plain C++ with
no hardware calls, so the same source runs on the board and in the PC tests. Wokwi for VS Code gives a live view:
a wired board whose INA226 — a custom chip written for this project and compiled to WebAssembly — has sliders for
panel voltage and current. esp32sim gives scripted runs: one command boots the emulated nodes, collects their
readings and checks every signature in Python. Three small patches were needed in esp32sim: one lets the emulated
board reach the laptop's broker, one gives it a fixed local clock so runs need no internet, and one adds a model of
the DS18B20, which esp32sim did not have. Scripted runs take a seeded configuration from `experiments/configs/` and
log every run. A GitHub Actions job builds the firmware for all three sites and both panels on both simulators and
runs the scripted simulation, with a wrong-key run that must fail. `hardware/README.md` lists the setup, the pinned
versions and the problems met; parts list v0 names the circuit the simulators model.

**Why.** The project is software first, but the gateway must accept the emulated boards, and later the real ones, in
place of the Python devices without change (hard rule 4). That only holds if the firmware produces exactly the bytes
the Verifier expects, so the firmware is tested against the message specification's own test vectors rather than
against itself. Running the real firmware early also tests the parts: the sensor settings, the shunt values and the
wiring are exercised in simulation before they are bought. Two rules the message format left open were decided here
and handed to its owner: a reading with a sensor that did not answer is skipped rather than sent with an invented
value, since v1 has no way to mark a value missing; and values are rounded half away from zero, after a test showed
that rounding the floating-point value directly gave 4.210 A instead of 4.211 A for a reading of exactly 4.2105 A.
Each node keeps its own placeholder key, and main and reference never share one, so the split-key design (decision
0003) holds on the boards too.

**Evidence.** `tests/test_firmware_signing.py` compiles the firmware's own C++ and shows that its payloads for both
test vectors in `docs/message-spec.md` equal the reference script's and the signatures in the specification, byte
for byte; its HMAC also matches Python's on 180 generated cases. The emulated board repeats the first vector check
at every boot and refuses to sign if it fails. A scripted run of `experiments/configs/p0.8-hil-smoke.yaml` verified
6 of 6 readings from two nodes, and the same readings checked with the other panel's key verified 0 of 6; a live
Wokwi reading verified with its own key only. `tests/test_esp32sim_sim.py` keeps real recorded messages from both
simulators and shows that changing any value, or any byte of the format, is rejected. Details:
[handoff](../handoff/P0/P0.8.md).

The gate P0 review (15 Dec 2026) found the firmware and both simulators as described, and left three things for the
hardware-bridge task (P1.8). The one check of this task's goal still owed, a teammate following the setup guide on a
fresh clone, is done at its start on a laptop that has none of the tools yet. The firmware does not yet keep the
readings it could not send during a link loss, which the Python devices already do; the bridge task adds that, so
the two kinds of device behave the same. And because a run is reproducible to the byte, two runs of one experiment
send the same messages, so every run now writes to its own new store: a second run into the first one's store is
correctly rejected as replays. The parts list now also names two connections a real build needs and the load relay
still to be chosen.
