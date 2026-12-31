# Architecture

Living document. Update it in the same PR as any change to a component boundary or interface. The SRS names
each feature's component after the table below ([`design/srs.md`](design/srs.md) §3), and
`tests/test_architecture.py` checks that the two stay in step. The contracts (C1–C17) are listed in
[`plan-tasks.md`](plan-tasks.md#cross-track-contracts). This document says **what runs where and what talks to
what**. It does not define any contract: message fields and topics are P0.3's, interfaces, schema and API are
P0.7's, and the threat catalogue is P0.4's.

## At a glance

- **One gateway laptop** runs the system: Mosquitto, the gateway, the API with its SQLite store, the plant
  simulator with the Python devices, and the federated server, each as its own process.
- **One gateway process serves all three sites** (Cairo, Aswan, Alexandria) and keeps its state per `site_id`.
  Only federated learning runs one client per site, so raw data never leaves its site's client.
- **Devices are swappable:** Python devices, ESP32-S3 firmware in emulation, and real boards (P6) all publish
  the same signed message (C1) to the same broker. The gateway does not change between them.
- **The browser** runs the React dashboard and talks only to the API. Until P2.7 adds HTTPS the API listens on
  localhost, so the browser runs on the gateway laptop; after that other machines on the LAN connect over HTTPS only
  (NFR-SEC-24, threat model D-08).
- **Ground truth stays out:** the simulator writes each run's labels file (C5, format in `labels/README.md`) and
  the true plant state (`plant-truth.csv`) into the run's folder `experiments/runs/<experiment>/`, apart from the
  readings; only the experiment runner reads them, at evaluation time. The gateway never does.
- **One actuator:** a load relay on the main node, switched by the energy scheduler through a signed command over
  the broker (FR-BRK-04, [decision 0012](decisions/0012-load-relay-on-the-main-node.md)). Its topic, message and safe
  state are still open ([Open design questions](#open-design-questions)).

## Component diagram

Boxes are components and frames are trust zones (see [Trust boundaries](#trust-boundaries)). Arrows point the way
data flows; dotted arrows are control (isolate, approve, drive) or files. Only the main connections are drawn: the
[Components](#components) table lists every one, and [Data flow of one reading](#data-flow-of-one-reading) shows the
order inside the gateway.

![Component diagram with trust zones](images/architecture-components.png)

<details>
<summary>Mermaid source (edit this first, then update the picture)</summary>

```mermaid
flowchart TB
  subgraph EXTDATA["External data (untrusted)"]
    PVGIS["PVGIS weather<br/>(downloaded once, P0.5)"]
  end

  subgraph EXT["External services (untrusted)"]
    METEO["Open-Meteo<br/>dust-storm forecast"]
    GEMINI["Gemini API"]
  end

  subgraph FIELD["Field side (untrusted senders)"]
    SIM["Plant simulator"]
    DM["device-main"]
    DR["device-reference"]
    BRIDGE["Bridge (C17)"]
    FW["Firmware on emulated<br/>or real ESP32-S3"]
    ATK["Attacker client<br/>localhost only"]
    RELAY["Load relay<br/>on the main node"]
  end

  subgraph TRUTH["Ground truth (evaluation only)"]
    LABELS[("labels file (C5), plant-truth.csv<br/>experiments/runs/")]
    RUNNER["Experiment runner"]
  end

  BROKER["Mosquitto broker<br/>ACLs (C16), mTLS from P2.1"]

  subgraph GW["Gateway process (trusted)"]
    VER["Verifier"]
    QLOG["Quarantine log"]
    STORE[("Reading store<br/>SQLite (C4)")]
    TWIN["Digital twin"]
    CUSUM["CUSUM"]
    REF["Reference witness"]
    CLS["Classifier"]
    TRUST["Trust score + gate"]
    RSP["Autonomous response"]
    SOIL["Soiling forecast"]
    CLEAN["Decisions: cleaning"]
    ENERGY["Decisions: energy scheduler"]
  end

  FED["Federated learning<br/>server + 1 client per site"]

  subgraph SRV["API process (trusted, holds the Gemini key)"]
    API["API<br/>login + roles (C12)"]
    AST["Assistant<br/>numbers-only snapshot (C13)"]
  end

  subgraph WEB["Browser (untrusted input)"]
    FE["Frontend"]
    CHAT["Chat panel"]
  end

  PVGIS --> SIM
  SIM -- "Sensor + Clock (C3)" --> DM & DR
  SIM --> BRIDGE --> FW
  SIM -. "labels (C5)" .-> LABELS
  DM & DR & FW -- "signed message v1 (C1)" --> BROKER
  ATK -- "seeded, rate-capped" --> BROKER
  BROKER --> VER
  VER -- "reject + cause" --> QLOG
  VER -- "accept" --> STORE
  STORE --> TWIN & REF
  TWIN -- "residual (C6)" --> CUSUM
  CUSUM & REF -- "evidence (C6)" --> CLS
  CLS -- "diagnosis (C8)" --> TRUST
  CUSUM --> SOIL -- "forecast (C11)" --> CLEAN
  TRUST -- "gate (C9)" --> RSP & CLEAN & ENERGY
  METEO --> CLEAN
  RSP -. "isolate a topic" .-> BROKER
  ENERGY -. "signed load command" .-> BROKER -. "gateway commands only" .-> FW -. "switches" .-> RELAY
  STORE -- "feature windows (C7)" --> FED -- "global model" --> CLS
  STORE --> API
  API -. "approval decisions" .-> STORE
  STORE -. "approved rotations (C10)" .-> RSP
  API --> AST -- "snapshot only" --> GEMINI
  API <-- "HTTP/JSON, localhost until HTTPS (P2.7)" --> WEB
  RUNNER -. "drives" .-> SIM & ATK
  LABELS --> RUNNER
```

</details>

## Components

Every part of [plan §2.1](plan.md#21-core-trust-system) has at least one row; the §2.2 features, the §2.3
assistant and the experiment runner (§5) have theirs too. "Runs on" names the machine and the process (see
[Deployment](#deployment)). `tests/test_architecture.py` fails if a §2.1 part has no row or a cell is empty.

| Component | Plan §2.1 part | Package / folder | Runs on | Talks to | How | Tasks |
|---|---|---|---|---|---|---|
| Plant simulator | Plant simulator | `trusttwin.simulator` | Gateway laptop, plant process | device-main, device-reference (gives them values); Bridge; the run's labels file in `experiments/runs/` (writes) | In-process Sensor and Clock (C3); label files (C5); reads the PVGIS files | P1.3, P2.4 |
| device-main | Devices | `trusttwin.devices` | Gateway laptop, plant process; one per site | Mosquitto broker | MQTT publish of signed message v1 (C1) with its own key (C2), certificate and topic scope | P1.4 |
| device-reference | Devices | `trusttwin.devices` | Gateway laptop, plant process; one per site | Mosquitto broker | Same as device-main with a separate key, certificate and topic scope (hard rule 3) | P1.4 |
| Firmware | Virtual hardware | `hardware/firmware/` | Emulated ESP32-S3 in Wokwi or esp32sim; real boards from P6 | Mosquitto broker; reads the emulated or real INA226 and DS18B20; on the main node, switches the Load relay | MQTT publish of the same message v1 (C1); `SIM-ONLY` keys in emulation, provisioned keys on real boards (P6.4) | P0.8, P1.8, P2.8, P6.2–P6.5 |
| Emulators | Virtual hardware | `hardware/wokwi/`, `hardware/esp32sim/` | Gateway laptop until P2.1; any developer PC on the LAN once the broker has TLS | Firmware (runs it); Bridge (sensor values in); Mosquitto broker (network out) | Emulated I2C and 1-Wire sensors; emulated Wi-Fi to the broker | P0.8, P1.8 |
| Bridge | Virtual hardware | `hardware/bridge/` | Gateway laptop, bridge process | Plant simulator (values and simulated time in); Emulators (sensor values out) | Hardware bridge feed ([C17](design/hardware-bridge.md)) | P1.8, P3.8 |
| Mosquitto broker | Broker | `broker/` | Gateway laptop, mosquitto process | Every device and firmware node, the Verifier, the Attacker client, Autonomous response, Decisions: energy scheduler (load commands out to the main node) | MQTT; localhost only until P2.1, then a self-signed CA, mutual TLS and per-topic ACLs (C16) | P2.1 |
| Verifier | Verifier + quarantine | `trusttwin.gateway` | Gateway laptop, gateway process | Mosquitto broker (subscribes); Quarantine log; Reading store; Trust score + gate | MQTT in; one KeyProvider (C2) per device identity; in-process calls out. Notes the connection each message came over, so a reject counts against a node only if it came over that node's own connection (NFR-SEC-17, D-03) | P1.5, P2.2 |
| Quarantine log | Verifier + quarantine | `trusttwin.gateway` (decides); `trusttwin.store.records` (writes and reads) | Gateway laptop, gateway process; rows in the SQLite file | Verifier (writes); API (reads) | Rejected message with its cause, stored in the reading store (C4) | P1.5, P2.2 |
| Reading store | API + dashboard | `trusttwin.store` (schema and connection; `records` writes and reads readings and quarantine; `files` keeps the file owner-only, SR-73); file under `data/` | Gateway laptop, one SQLite file | Gateway components (write and read); API (reads; records approvals and users); Federated learning (read); Experiment runner (read) | SQLite tables (C4, [`design/store.md`](design/store.md)); the `approvals` table carries key-rotation approvals from the API to Autonomous response | P0.7, P1.5 |
| Digital twin | Digital twin + CUSUM | `trusttwin.gateway` | Gateway laptop, gateway process | Reading store; PVGIS weather; CUSUM; Soiling forecast | pvlib model of the main panel; one residual record per main-panel reading (C6, [`design/residual.md`](design/residual.md)); P3.1 groups them into windows (C7) | P1.6 |
| CUSUM | Digital twin + CUSUM | `trusttwin.gateway` | Gateway laptop, gateway process | Digital twin (residual in); Classifier, Trust score + gate, Soiling forecast (evidence out) | In-process; evidence record (C6) | P2.6 |
| Reference witness | Reference witness | `trusttwin.gateway` | Gateway laptop, gateway process | Reading store (main and reference readings of one site); Classifier; Trust score + gate | Isc-normalised comparison and V/I/P check (hard rule 8); evidence record (C6) | P2.5 |
| Classifier | AI diagnosis | `trusttwin.gateway` | Gateway laptop, gateway process | Evidence from CUSUM and Reference witness; Trust score + gate; Reading store; Federated learning (global model in) | Feature window (C7) in; diagnosis with UNKNOWN, conformal set and SHAP (C8) out; model files on disk | P3.1, P3.2, P3.3 |
| Trust score + gate | Trust score | `trusttwin.gateway` (score); `trusttwin.common` (states and gate) | Gateway laptop, gateway process | Verifier, CUSUM, Reference witness, Classifier (in); Autonomous response, Decisions: cleaning, Decisions: energy scheduler, Reading store (out) | Trust state 0–100, normal / suspect / isolated, and the gate (C9, [`design/interfaces.md`](design/interfaces.md)) | P0.7, P3.4 |
| Autonomous response | — (plan §2.2) | `trusttwin.gateway` | Gateway laptop, gateway process | Trust score + gate; Mosquitto broker (isolates a topic); Reading store (approvals in, from the API) | Response and approval API (C10); key rotation waits for a human approval from the API. How to isolate without blocking the readings that show recovery is open (D-09) | P3.4, P3.5 |
| Soiling forecast | — (plan §2.2) | `trusttwin.gateway` | Gateway laptop, gateway process | Digital twin and CUSUM (in); Decisions: cleaning (out) | Soiling rate and days until cleaning pays off (C11) | P3.7 |
| Decisions: cleaning | — (plan §2.2) | `trusttwin.gateway` | Gateway laptop, gateway process | Soiling forecast; Trust score + gate; Open-Meteo; Reading store | In-process; HTTPS to Open-Meteo; prices from the experiment config (C14) | P4.1 |
| Decisions: energy scheduler | — (plan §2.2) | `trusttwin.gateway` | Gateway laptop, gateway process | Trust score + gate; battery and load model; Reading store; Mosquitto broker (commands to the Load relay) | In-process; acts on trusted forecasts only (hard rule 9); signed load command over MQTT (format open) | P4.2 |
| Load relay | — (FR-BRK-04, decision 0012) | `hardware/firmware/` (switching on the main node); `trusttwin.simulator` (modelled in Python runs) | Main node: emulated ESP32-S3, real board from P6; the plant process in Python runs | Decisions: energy scheduler (commands in, through the broker); the site's load | Signed command from the gateway only (FR-BRK-04) on a command topic; safe state by itself when it loses the gateway (NFR-SEC-22). Topic, format and safe state are open: P0.3 (C1, C16), P4.2, P4.8 | P4.2, P4.8 |
| Federated learning | — (plan §2.2) | `trusttwin.federated` | Gateway laptop: one Flower server process and one client process per site | Reading store (each client reads only its own site's feature windows); server and clients with each other; Classifier (global model) | Flower over localhost; model weights, `site_id` and round only (C15); median and trust-weighted aggregation | P4.3, P4.4 |
| API | API + dashboard | `trusttwin.api` | Gateway laptop, API process (FastAPI) | Reading store (reads; writes approval decisions); Frontend; Chat panel; Assistant | HTTP/JSON with login and roles (C12, [`design/api.md`](design/api.md)); listens on localhost until P2.7 adds HTTPS (NFR-SEC-24); SQLite through `trusttwin.store` | P1.7, P2.7 |
| Frontend | API + dashboard | `web/` | Browser on the gateway laptop; on other LAN machines over HTTPS from P2.7 | API only | HTTP/JSON (C12); never receives keys | P1.7, P2.7, P4.5, P4.8 |
| Assistant | — (plan §2.3) | `trusttwin.api` | Gateway laptop, API process | Reading store (builds the snapshot); Gemini; Chat panel through the API | Numbers-only snapshot (C13) over HTTPS to Gemini; key in the server's `.env`; never triggers actions | P4.6 |
| Chat panel | — (plan §2.3) | `web/` | Browser on the gateway laptop; on other LAN machines over HTTPS from P2.7 | Assistant, through the API | HTTP/JSON (C12) | P4.6 |
| Attacker client | Attacker client | `trusttwin.attacker` | Gateway laptop, attacker process, only during an experiment | Mosquitto broker on localhost or an isolated broker; emulated boards for device attacks | MQTT with a hard rate cap, kill switch, seeded config (C14) and a log of every run (hard rule 6) | P2.3, P2.8, P3.6 |
| Experiment runner | — (plan §5) | `experiments/` | Gateway laptop, command line | Plant simulator and Attacker client (drives them); Reading store (results); labels and plant-truth files (joins at evaluation); `experiments/results/` | Seeded configs (C14); runs systems A–E on the same data | P4.7 |

## Deployment

Everything runs on **one gateway laptop** as separate processes; only the emulators after TLS, the real boards and,
once the API has HTTPS (P2.7), the browser sit elsewhere on the LAN. The broker listens on localhost only until P2.1 adds TLS, so until then the
emulators run on the gateway laptop too.

![Deployment: what runs where](images/architecture-deployment.png)

<details>
<summary>Mermaid source (edit this first, then update the picture)</summary>

```mermaid
flowchart TB
  subgraph LAPTOP["Gateway laptop (Windows)"]
    direction TB
    P_BROKER["mosquitto<br/>broker/mosquitto.conf"]
    P_PLANT["plant process<br/>simulator + 6 Python devices<br/>(2 per site × 3 sites)"]
    P_BRIDGE["bridge process<br/>hardware/bridge/"]
    P_GW["gateway process<br/>all sites, state per site_id"]
    DB[("SQLite file<br/>reading store")]
    P_API["API process<br/>FastAPI + assistant"]
    P_FED["federated: 1 server +<br/>3 site clients"]
    P_ATK["attacker process<br/>(experiments only)"]
    P_RUN["experiment runner<br/>(command line)"]
    FILES[("data/ weather files<br/>experiments/runs/ readings + labels<br/>experiments/results/")]
  end

  subgraph DEVPC["Developer PC (or the laptop until P2.1)"]
    EMU["Wokwi / esp32sim<br/>running the firmware"]
  end

  subgraph BOARDS["Real boards (P6)"]
    B1["ESP32-S3 main<br/>100 W panel"]
    B2["ESP32-S3 reference<br/>10 W panel"]
  end

  BROWSER["Browser: the laptop until P2.7,<br/>then the LAN over HTTPS<br/>React dashboard"]
  CLOUD["Internet: Gemini, Open-Meteo"]

  P_PLANT -- "MQTT" --> P_BROKER
  P_BRIDGE --> EMU
  EMU -- "MQTT over Wi-Fi" --> P_BROKER
  B1 -- "MQTT over Wi-Fi, mTLS" --> P_BROKER
  B2 -- "MQTT over Wi-Fi, mTLS" --> P_BROKER
  P_ATK -- "MQTT, localhost" --> P_BROKER
  P_BROKER --> P_GW
  P_GW <--> DB
  DB --> P_API
  DB --> P_FED
  P_API -- "HTTP/JSON (HTTPS from P2.7)" --> BROWSER
  P_GW -- "load commands" --> P_BROKER
  P_API -- "HTTPS, snapshot" --> CLOUD
  P_GW -- "HTTPS, forecast" --> CLOUD
  P_RUN --> P_PLANT
  P_RUN --> P_ATK
  P_PLANT --> FILES
  P_RUN <--> FILES
```

</details>

| Machine | Processes | Reached by |
|---|---|---|
| Gateway laptop | mosquitto, plant (simulator + Python devices), bridge, gateway, API, federated server and clients; attacker and experiment runner during experiments | Browser over HTTP on localhost until P2.7, then over HTTPS from the LAN; boards and emulators over MQTT (localhost until P2.1, LAN with mutual TLS after) |
| Developer PC | Wokwi for VS Code or esp32sim running the firmware | Its emulated boards connect out to the broker; the bridge feeds them sensor values |
| Real boards (P6) | Firmware on two ESP32-S3 boards, one per panel, separate keys; the main board switches the load relay | Connect out to the broker over Wi-Fi with mutual TLS |
| Browser | React dashboard and chat panel | Connects to the API only: on the laptop until P2.7, over HTTPS after |
| Internet | Gemini (from the API process only), Open-Meteo (from the gateway), PVGIS and GPVS-Faults (download scripts, once) | Outbound HTTPS from the laptop; nothing calls in |

## Trust boundaries

The zones in the component diagram. Everything crossing into the gateway or the API is checked there; P0.4 lists
the attacks on each crossing.

| Zone | What is in it | Trusted? | Crossing into the trusted side |
|---|---|---|---|
| Field side | Plant simulator, device-main, device-reference, Bridge, Firmware, Emulators, real boards, Load relay, Attacker client | No: any message may be forged, replayed, delayed or shifted in time | Only through the broker and then the Verifier, which checks every message (C1) with the sender's own key (C2) |
| Broker | Mosquitto | Partly: it enforces who may publish where (C16) but does not check signatures | The Verifier subscribes; Autonomous response may block a topic |
| Gateway process | Verifier to the decisions, Reading store | Yes | Decisions run only on data the trust gate passed (C9, hard rule 9) |
| API process | API, Assistant, the Gemini key | Yes | Login and roles on every call (C12); the assistant only reads a numbers-only snapshot (C13) |
| Browser | Frontend, Chat panel | No: user input is data, never instructions | Only HTTP/JSON to the API, on localhost until HTTPS (P2.7, NFR-SEC-24); it never receives a key |
| External services | Gemini, Open-Meteo, PVGIS | No | Answers are data; Gemini sees only the snapshot |
| Ground truth | Labels files (C5) and `plant-truth.csv` in `experiments/runs/`, Experiment runner | Kept apart from the gateway | Labels are joined with detector output only in `experiments/`, at evaluation (hard rule 1) |

## Data flow of one reading

What happens to one reading, from the panel to the screen. Field names, topics and the timing rules are in the
message spec (C1, P0.3), not here. In Python, devices sign and the Verifier parses and checks signatures with one
library, `trusttwin.common.message` (P1.1); it is stateless, so the timestamp window and replay rule stay in the
Verifier.

![Data flow of one reading](images/architecture-data-flow.png)

<details>
<summary>Mermaid source (edit this first, then update the picture)</summary>

```mermaid
flowchart LR
  A["Panel values<br/>simulated, emulated or real"] --> B["Device signs<br/>with its own key (C1, C2)"]
  B --> C["Broker<br/>ACL check (C16)"]
  C --> D{"Verifier<br/>signature, replay,<br/>timestamp, sequence"}
  D -- "reject" --> Q["Quarantine log<br/>with cause"]
  D -- "accept" --> S[("Reading store")]
  S --> T["Twin residual + CUSUM<br/>reference witness (C6)"]
  T --> K["Classifier: cause or UNKNOWN,<br/>conformal set, SHAP (C8)"]
  K --> G{"Trust score + gate (C9)"}
  Q -- "only rejects from the node's own connection (NFR-SEC-17)" --> G
  G -- "trusted" --> X["Decisions: cleaning,<br/>energy (EGP)"]
  G -- "suspect / isolated" --> R["Autonomous response<br/>down-weight, isolate,<br/>twin estimates, recover"]
  X --> S
  R --> S
  S --> U["API → dashboard:<br/>status, evidence card,<br/>decisions, approvals"]
```

</details>

## Module boundaries

### Code map

| Component | Package / folder | First built in |
|---|---|---|
| Shared contracts: message format, signing, KeyProvider, Sensor, Clock, trust state and gate | `trusttwin.common` | P0.7, P1.1, P1.2 |
| Reading store: schema, connection, owner-only file, reading and quarantine read/write (C4) | `trusttwin.store` | P0.7, P1.5 |
| Plant simulator and fault injection | `trusttwin.simulator` | P1.3, P2.4 |
| Virtual devices | `trusttwin.devices` | P1.4 |
| Broker config, ACL policy and audit | `broker/` | P2.1 |
| Verifier, quarantine, twin, CUSUM, reference check | `trusttwin.gateway` | P1.5, P1.6, P2.2, P2.5, P2.6 |
| Diagnosis, uncertainty, XAI, trust score, response, soiling forecast | `trusttwin.gateway` | P3.1–P3.5, P3.7 |
| Cleaning and energy decisions | `trusttwin.gateway` | P4.1, P4.2 |
| Federated learning | `trusttwin.federated` | P4.3, P4.4 |
| REST API and assistant backend | `trusttwin.api` | P1.7, P2.7, P4.6 |
| Frontend | `web/` | P1.7, P2.7, P4.5 |
| Attacker client | `trusttwin.attacker` | P2.3, P3.6 |
| Experiment runner, configs, results | `experiments/` | P4.7 |
| ESP32-S3 firmware, simulator setup (Wokwi, esp32sim) | `hardware/` | P0.8, P1.8, P2.8 |
| Simulator → emulated sensor bridge (C17), HIL runs | `hardware/bridge/` | P1.8, P3.8 |
| Load relay: command (energy scheduler) and switching (main node firmware) | `trusttwin.gateway`, `hardware/firmware/` | P4.2, P4.8 |
| Real boards: bring-up, per-board keys, calibration | `hardware/` | P6.2–P6.5 |

Packages that do not exist yet are created by the task that first builds them. How the gateway's modules are split
inside `trusttwin.gateway` is up to the tasks that build them.

### What each package may import

The arrows of the component diagram, as import rules. A process is wired together by a small entry point (a
`__main__` or a script), so the packages themselves never need to know about each other beyond this table.

| Package | May import | Must never import | Checked by |
|---|---|---|---|
| `trusttwin.common` | Nothing else from `trusttwin` | Any other `trusttwin` package | `test_common_depends_on_no_other_trusttwin_package` |
| `trusttwin.simulator` | `common` | `gateway`, `api`, `attacker` | `test_simulator_depends_only_on_common` |
| `trusttwin.devices` | `common` (gets Sensor and Clock from outside) | `simulator`, `gateway`, `attacker` | `test_devices_depend_only_on_common`, `test_devices_have_no_clock_or_signing_code_of_their_own` |
| `trusttwin.store` | `common` | Any other `trusttwin` package | `test_store_depends_only_on_common` |
| `trusttwin.gateway` | `common`, `store` | `api`, `simulator`, `devices`, `attacker`, `experiments`, anything in `labels/`, `plant-truth.csv` | `test_gateway_never_imports_ground_truth_or_its_producers`, `test_gateway_source_never_mentions_labels_folder`, `test_gateway_source_never_mentions_the_plant_truth_file` |
| `trusttwin.federated` | `common`, `store`, `gateway` (feature windows C7, model) | `simulator`, `devices`, `attacker`, `labels/` | Review |
| `trusttwin.api` | `common`, `store` (reads; writes approval decisions and users) | `gateway` (a separate process, reached through the store), `simulator`, `devices`, `attacker`, `labels/` | `test_api_reaches_the_gateway_only_through_the_store` |
| `trusttwin.attacker` | `common` (to build messages) | `gateway`, `api` | — |
| Any product package | — | `trusttwin.attacker` | `test_nothing_in_the_product_imports_the_attacker` |
| `experiments/` | Everything; the only place labels meet detector output | — | — |

Why the gateway may not import the simulator: the twin must be a simpler, separate model from the simulator's
(plan §2.1), so the twin is never checked against itself; and the simulator is the side that knows the injected
faults.

### `hardware/` (confirmed by P0.8)

P0.2's proposed layout, kept. P0.8 owns the hardware approach
([decision 0011](decisions/0011-hardware-approach-left-to-the-task-owners.md)); setup, versions and how to run each
simulator are in [`hardware/README.md`](../hardware/README.md).

```
hardware/
  README.md     setup on Windows (WSL 2 for esp32sim) and Linux, pinned versions, problems met
  firmware/     one ESP32-S3 firmware for both nodes. node/src/trusttwin/: SHA-256, HMAC, canonical string,
                message, INA226 maths (no hardware calls, tested on the PC); node/src/config/: target, site,
                node and the SIM-ONLY key are build-time settings set by build.py; node.ino: the hardware glue
  wokwi/        Wokwi for VS Code project and the INA226 custom chip (source, build script, built .wasm)
  esp32sim/     setup.sh (pinned esp32sim + patches/) and sim.py: scripted runs from a C14 `hil` config,
                one log per run in experiments/runs/hil/
  bridge/       simulator → emulated sensor feed (C17, docs/design/hardware-bridge.md), Python: feed.py (values,
                times, comparison) and bridge.py (runs the boards into the Verifier and a new store)
  parts/        parts lists (v0 now), datasheet notes, schematics (P5.8)
```

How an emulated node reaches the gateway: the firmware publishes to the Mosquitto broker on the laptop, the same
broker the Python devices use. Wokwi reaches it as `host.wokwi.internal` through its built-in gateway; esp32sim as
`10.0.2.2`, which our patch 0001 maps to the laptop's `127.0.0.1` (on Windows through WSL's mirrored networking).
Only the Wi-Fi name, broker host and time server differ between the two; the signing, message and sensor code is
the same build. It speaks message format v1 (C1, [`message-spec.md`](message-spec.md)) on `twin/v1/{site_id}/{device_id}/reading`
(C16), and reproduces the spec's test vectors.

## Open design questions

Found in the gate P0 review (15 Dec 2026). The architecture fixes where each piece sits; the tasks named decide how.

| Question | Decided so far | Open, for |
|---|---|---|
| Load relay (threat model D-05, [decision 0012](decisions/0012-load-relay-on-the-main-node.md)) | One relay on the main node switches the site's load; the energy scheduler commands it through the broker; only the gateway may command it (FR-BRK-04); it goes to a safe state by itself when it loses the gateway (NFR-SEC-22) | Topic reserved in C16 by the P0.3 review: `twin/v1/{site_id}/main/command`, published only by the gateway. Still open: the ACL file (P2.1), the signed command message (P4.2), the safe state and the part (P4.2, P4.8, parts list) |
| Isolation that can recover (D-09) | Isolate means the node's readings are no longer used (FR-RSP-01) | How to block a node at the broker and still see the readings that show recovery (FR-RSP-03, SR-34): P2.1, P3.5 |
| Rejects and trust (D-03) | A reject lowers a node's trust only if it came over that node's own connection (NFR-SEC-17) | How the Verifier learns the connection's identity from the broker: P2.1, P2.2 |

## Interfaces that must not leak hardware details

- **KeyProvider (C2):** one instance per device identity. Development key from an environment variable in Python
  (`EnvKeyProvider`, `TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>`, P1.2); `SIM-ONLY` placeholder keys in emulated firmware;
  a key provisioned per real board in P6.4.
- **Sensor (C3):** simulated values for the Python devices (`SimulatedSensor` over the plant simulator, P1.2). The firmware reads the INA226 and DS18B20, emulated
  until P6 and real after, and publishes the same message (C1).
- **Clock (C3):** simulated (`SteppedClock`) or system (`SystemClock`) clock in Python, always `int` milliseconds
  since the Unix epoch, UTC; the firmware's clock follows the timestamp rules in the message spec (C1).
- **Trust state and gate (C9):** one `trust_gate` in `trusttwin.common` that every decision and the response call;
  it passes only `normal`. The score itself is computed in the gateway (P3.4).

Signatures, rules and diagrams: [`design/interfaces.md`](design/interfaces.md) (C2, C3, C9),
[`design/store.md`](design/store.md) (C4), [`design/api.md`](design/api.md) (C12).

## Hard rules

- The gateway never reads `labels/`.
- Main and reference devices never share a key, certificate or topic scope.
- Every message uses message format v1 once it is frozen.
- Only trusted diagnoses become decisions; the assistant is read-only and never sees keys.
- API keys (Gemini) stay on the server; the browser never receives them.
