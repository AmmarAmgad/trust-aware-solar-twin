# Threat model

Task P0.4. Version 2, 15 Dec 2026 (gate P0 review; version 1: 12 Dec 2026). Handoff: [`handoff/P0/P0.4.md`](handoff/P0/P0.4.md).

This document says what we protect, who may attack it, every way in we know of, and what the system must do about each
attack. It covers the software of P0–P5 and the real boards of P6. It does not say how to build a defence: message
fields and timing rules are P0.3's ([`message-spec.md`](message-spec.md)); interfaces, store and API are P0.7's.

## Summary

- **97 attacks in 11 areas**, each with a security requirement and an experiment. Before any defence, 5 are
  critical, 41 high, 40 medium and 11 low risk.
- **78 security requirements** (`SR-nn`), each with the task that builds it. The 27 that had no
  [SRS](design/srs.md) requirement became NFR-SEC-08–34 in SRS version 2.
- Once the defences are built, 6 attacks still leave a high risk. They are listed in
  [What stays dangerous](#what-stays-dangerous) and belong in the final report.
- **10 problems in the current design** were found on the way ([Design findings](#design-findings)). The first three
  let an attacker get around the trust check itself. Nine have since been settled in the design: D-07 by PR #50,
  D-01 and D-03 by SRS version 2, D-02 by the physics spec, D-04 by store schema version 4, D-05 by decision 0012,
  D-06 by the late-readings rule in the message spec, D-08 by the architecture and D-10 by API outline version 2.
  D-09 is open.
- **Gate P0 review (15 Dec 2026)** rechecked every requirement that depends on the message format against the final
  P0.3 rules (see [Keeping this up to date](#keeping-this-up-to-date)) and added T-FRG-11, an attack the
  missing-value rule opens.

How to use it: find your task id in the "Built by" column of [Security requirements](#security-requirements), then read
the attacks that point to those requirements.

## What we protect

| Asset | Why it matters |
|---|---|
| The readings of both panels at every site | Everything else is computed from them |
| Device keys, certificates and the CA key | Whoever has one can speak as that device |
| The trust state and the response | Decides what is believed and who is blocked |
| Cleaning and energy decisions, and the relay | Cost money and water, and can damage the battery |
| The diagnosis, its models and the federated model | A wrong cause leads to a wrong action |
| API accounts, sessions and approvals | Can approve a key rotation |
| The Gemini key | Costs money if stolen |
| The quarantine log and stored evidence | Shows what happened |
| A working flow of readings | No data means no detection |
| The honesty of our results | The report depends on it |

## Who attacks

We assume every attacker has read this repository: it is public, so thresholds and design are known. Only keys are
secret.

| ID | Attacker | What they hold |
|---|---|---|
| A1 | Outsider on the network | Network access, no certificate or key |
| A2 | Man in the middle | Can read, drop, delay and reorder traffic |
| A3 | One compromised node | Key and certificate of one node, main or reference |
| A4 | Compromised site | Both keys of one site |
| A5 | Detector-aware attacker | A3 or A4, and plans around our thresholds |
| A6 | Broker attacker | Controls Mosquitto |
| A7 | Person at the panels | Can cover, unplug, open or steal hardware |
| A8 | Dashboard user | No account, or an account with a low role |
| A9 | Malicious federated site | Controls one site's training |
| A10 | External source | Controls what Gemini, Open-Meteo or a download returns |
| A11 | Supply chain | Can change a dependency, a CI action or a committed file |
| A12 | Insider | Admin account or access to the gateway laptop; also honest mistakes by the team |

## Ways in

Every place where something crosses into a more trusted part, from the
[trust boundaries](architecture.md#trust-boundaries) in the architecture.

```mermaid
flowchart LR
  NETW["Network<br/>A1, A2, A3"] -- "X1" --> BROKER["Broker<br/>A6"]
  PHYS["Panels and boards<br/>A7"] -- "X10" --> DEVICE["Devices"]
  DEVICE -- "X1" --> BROKER
  BROKER -- "X2" --> GW["Gateway<br/>verify, check physics, trust"]
  GW -- "X3" --> BROKER
  USER["Browser<br/>A8"] -- "X4" --> API["API + assistant"]
  API <-- "X5" --> DB[("Database<br/>A12")]
  DB <-- "X5" --> GW
  API <-- "X6" --> GEM["Gemini<br/>A10"]
  METEO["Open-Meteo<br/>A10"] -- "X7" --> GW
  REPO["Downloads, packages, repo<br/>A10, A11"] -- "X8" --> GW
  SITES["Site clients<br/>A9"] -- "X9" --> FED["Federated server"]
  FED -- "X9" --> GW
  TOOLS["Attacker client, runner, labels<br/>A12"] -- "X11" --> BROKER
```

| ID | Way in | What crosses | What guards it |
|---|---|---|---|
| X1 | Network → broker | Any device or machine connecting over MQTT | Certificate, ACLs, limits |
| X2 | Broker → gateway | Messages the Verifier receives | The Verifier's checks, then physics and trust |
| X3 | Gateway → broker | Blocking a topic; relay commands | Only the gateway's identity; signed commands |
| X4 | Browser → API | Every dashboard and chat request | Login, role, input checks |
| X5 | API ↔ database ↔ gateway | Approvals, users, stored results | Rules in the database schema; file access |
| X6 | API ↔ Gemini | The snapshot out, an answer in | Numbers-only snapshot; answer shown as text |
| X7 | Open-Meteo → gateway | Dust-storm forecast | Range checks |
| X8 | Internet and repo → laptop | Datasets, packages, model files, our own commits | Checksums, lock files, CI checks |
| X9 | Site clients → federated server → classifier | Model updates and the global model | Update checks, robust aggregation |
| X10 | Physical world → device | Sensors, clock, flash memory, the panels | The second panel, the weather, one key per board |
| X11 | Experiment tools → system | Attacker client, runner, labels | Allow list, rate cap, kill switch, import rules |

## How attacks are ranked

Risk = impact × ease, **before** any defence, so the level says what to build first.

| Score | Impact | Ease |
|---|---|---|
| 3 | False data is trusted or causes an action, a defence is turned off, or someone gains a key or admin rights | Needs only network access, a normal account or a hand on the panel |
| 2 | Data or service is lost, a result is wrong, or something private leaks | Needs one stolen key, a place between two machines, or a mistake by us |
| 1 | Small or easily noticed | Needs several of these, or control of the broker, the laptop, a board or a supplier |

9 is **Critical**, 6 is **High**, 3–4 is **Medium**, 1–2 is **Low**. "Risk left" is our judgement of what remains once
the requirements are met; the experiments will show whether it is right. STRIDE letters: **S**poofing, **T**ampering,
**R**epudiation (denying an action), **I**nformation leak, **D**enial of service, **E**levation of privilege.

### Build these defences first

The critical attacks:

| Attack | What it is | Requirements | Risk left |
|---|---|---|---|
| T-NET-01 | Publish readings without a certificate or key | SR-01, SR-03 | Low |
| T-TRS-01 | Send bad messages in an honest node's name until we isolate that node | SR-10, SR-33 | Low |
| T-DEC-05 | Send a command to the relay | SR-11, SR-48 | Low |
| T-API-01 | Call an endpoint without logging in | SR-50 | Low |
| T-API-03 | Guess a password, or use a default account | SR-52 | Medium |

## Attack catalogue

Experiments `E-nn` are the scenarios in [`experiments.md`](experiments.md). `E-23` is an automated test or inspection
that passes or fails, for checks where measuring a rate makes no sense.

### 1. Network and messages (`NET`)

Messages between a device and the gateway, before the attacker holds a key.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-NET-01 | Publish readings without a certificate or key | A1 | X1 | S | 3 | 3 | Critical | SR-01, SR-03 | E-05 | Low: needs a stolen key |
| T-NET-02 | Change a value in transit | A2, A6 | X1 | T | 3 | 2 | High | SR-02, SR-03 | E-06 | Low: the signature breaks |
| T-NET-03 | Replay a captured message | A2, A6 | X1 | S | 3 | 2 | High | SR-04 | E-07 | Low |
| T-NET-04 | Delay messages, or hold them and release them in a burst | A2, A6 | X1 | TD | 2 | 2 | Medium | SR-05, SR-07 | E-07 | Medium: held readings come back late (up to 15 min) and never count for the present, so a held period looks like silence |
| T-NET-05 | Drop chosen messages to hide an event | A2, A6 | X1 | D | 2 | 2 | Medium | SR-06 | E-07 | Medium: we see that data is missing, not what it said |
| T-NET-06 | Read the traffic | A1, A2 | X1 | I | 1 | 3 | Medium | SR-02 | E-11 | Low |
| T-NET-07 | Send malformed input: NaN, huge numbers, wrong types, repeated fields, huge payloads | A1, A3 | X1, X2 | TD | 2 | 3 | High | SR-08, SR-14 | E-09, E-23 | Low |
| T-NET-08 | Build two messages with the same signed bytes, because field borders are unclear | A2, A6 | X2 | T | 3 | 1 | Medium | SR-09 | E-23 | Low |
| T-NET-09 | Use one device's or site's message as another's | A3, A6 | X1, X2 | S | 3 | 2 | High | SR-10, SR-11 | E-06, E-11 | Low |
| T-NET-10 | Jam the Wi-Fi or run a fake access point | A1, A7 | X1 | SD | 2 | 2 | Medium | SR-02, SR-06 | E-07 | Medium: jamming cannot be stopped, only noticed |

### 2. Broker (`BRK`)

Features and mistakes of MQTT and Mosquitto. The broker decides who may publish where, but it does not check signatures.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-BRK-01 | Plant a retained message that every new subscriber receives | A1, A3 | X1, X2 | SD | 2 | 3 | High | SR-11, SR-12 | E-11 | Low |
| T-BRK-02 | Subscribe to `#` and watch every site | A1, A3 | X1 | I | 1 | 3 | Medium | SR-11 | E-11 | Low |
| T-BRK-03 | Publish on another node's topic | A3 | X1 | SE | 3 | 2 | High | SR-10, SR-11 | E-11 | Low |
| T-BRK-04 | Connect with a node's client ID, so the broker disconnects the real node | A1, A3 | X1 | SD | 2 | 3 | High | SR-01, SR-13 | E-11 | Low |
| T-BRK-05 | Leave a last-will message that is sent when the attacker disconnects | A3 | X1 | S | 1 | 2 | Low | SR-11, SR-12 | E-11 | Low |
| T-BRK-06 | Flood the broker with messages | A1, A3 | X1 | D | 2 | 3 | High | SR-01, SR-14 | E-09 | Medium: a large flood can still fill the network |
| T-BRK-07 | Use up connections or leave TLS handshakes half open | A1 | X1 | D | 2 | 2 | Medium | SR-14 | E-09 | Medium: same as a flood |
| T-BRK-08 | Use an ACL mistake or an old anonymous listener that was left on | A1, A3 | X1 | E | 3 | 2 | High | SR-02, SR-15 | E-11, E-23 | Low |
| T-BRK-09 | Use a stolen certificate, or the CA key to make new ones | A11, A12 | X1, X10 | SE | 3 | 1 | Medium | SR-03, SR-16 | E-05, E-23 | Low: a certificate without the signing key cannot sign |
| T-BRK-10 | Take over the broker itself | A6 | X2 | TD | 2 | 1 | Low | SR-03, SR-04, SR-06 | E-06, E-07 | Medium: it can silence nodes, not forge them |
| T-BRK-11 | Misuse the channel that blocks topics, to open or close others | A3, A6 | X3 | TE | 3 | 1 | Medium | SR-15, SR-17 | E-11 | Low |

### 3. Forgery with a valid key (`FRG`)

The attacker holds a real key, so every signature is valid. Only physics and the second panel are left.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-FRG-01 | With the main key: send sudden false values | A3 | X2 | S | 3 | 2 | High | SR-18 | E-08 | Low: the reference disagrees |
| T-FRG-02 | With the main key: drift slowly away from the truth | A3 | X2 | S | 3 | 2 | High | SR-18, SR-20 | E-08 | Medium: the miss rate is measured |
| T-FRG-03 | Keep the drift just under our alarm level | A5 | X2 | S | 3 | 2 | High | SR-20 | E-08 | High: a small constant error stays hidden |
| T-FRG-04 | Fake a slow fall that looks exactly like dust | A3, A5 | X2 | S | 3 | 2 | High | SR-21, SR-44 | E-08, E-15 | High: to our physics checks it is dust, see D-01 |
| T-FRG-05 | Report a high voltage, so our physics checks switch themselves off | A3, A5 | X2 | SD | 3 | 2 | High | SR-22 | E-08 | Medium: a forged low current near a full battery stays unchecked; a high one is still bounded by the reference, see D-02 |
| T-FRG-06 | Report normal values to hide a real fault or theft | A3 | X2 | ST | 2 | 2 | Medium | SR-18, SR-24 | E-08 | Medium: possible if the fake follows the sun well |
| T-FRG-07 | With the reference key: lie about the sun, so the honest main panel looks wrong | A3 | X2 | S | 3 | 2 | High | SR-19 | E-08 | Medium: weather data is coarse, so both may become suspect |
| T-FRG-08 | With both keys: a forgery that fits the physics everywhere | A4, A5 | X2 | S | 3 | 1 | Medium | SR-19, SR-20 | E-08 | High: no honest witness is left |
| T-FRG-09 | Change one measured field only, then sign it | A3 | X2 | T | 2 | 2 | Medium | SR-23 | E-08 | Low |
| T-FRG-10 | Send yesterday's values again, freshly signed | A3 | X2 | S | 3 | 2 | High | SR-18, SR-24 | E-08 | Low: the sun is different today |
| T-FRG-11 | With a key: send readings with values left empty (missing), so the physics checks have nothing to compare | A3, A5 | X2 | SD | 3 | 2 | High | SR-22, SR-27 | E-08 | Low: a reading with a missing value is not checked and never raises trust |

### 4. Device, clock and physical access (`DEV`)

The boards, their clocks and the panels themselves.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-DEV-01 | Shift the device clock so a replay fits the time window | A2, A7 | X1, X10 | ST | 3 | 2 | High | SR-04, SR-05, SR-25 | E-12, E-20 | Low |
| T-DEV-02 | Give a device or the gateway a false network time | A2 | X10 | TD | 2 | 2 | Medium | SR-05, SR-25 | E-12 | Medium: honest data is rejected until the time is fixed |
| T-DEV-03 | Set the clock far ahead, so later honest messages look old | A2, A7 | X10 | D | 2 | 2 | Medium | SR-05, SR-26 | E-12, E-20 | Low |
| T-DEV-04 | Reboot a device so its sequence restarts, then replay old messages | A2, A7 | X1, X10 | S | 3 | 2 | High | SR-04, SR-26 | E-20 | Low: P0.3's `boot_id` rule covers restarts |
| T-DEV-05 | Make a device restart again and again | A7 | X10 | D | 2 | 2 | Medium | SR-06, SR-26 | E-20 | Medium: noticed, not prevented |
| T-DEV-06 | Unplug or short a sensor | A7 | X10 | TD | 2 | 3 | High | SR-23, SR-27 | E-04, E-20 | Low |
| T-DEV-07 | Cover or dirty the reference panel | A7 | X10 | T | 2 | 3 | High | SR-19, SR-28 | E-02 | Medium: a person has to look |
| T-DEV-08 | Cover both panels | A7 | X10 | T | 1 | 3 | Medium | SR-28 | E-02 | Medium: looks like real shading, because it is |
| T-DEV-09 | Feed false signals into the sensor wires | A7 | X10 | T | 3 | 1 | Medium | SR-18, SR-23 | E-08 | Medium: signing cannot help, only physics can |
| T-DEV-10 | Read the key from a stolen board | A7 | X10 | IE | 3 | 1 | Medium | SR-16, SR-29, SR-30 | E-08, E-23 | Medium: that node can be forged until its key is rotated |
| T-DEV-11 | Load changed firmware onto a board | A7 | X10 | TE | 3 | 1 | Medium | SR-18, SR-29 | E-08, E-23 | High: there is no secure boot (plan §2.4) |
| T-DEV-12 | Find a key in a serial log, a crash dump or the firmware source | A7, A11 | X8, X10 | I | 3 | 2 | High | SR-31 | E-23 | Low |

### 5. Trust score and response (`TRS`)

Attacks that turn our own defences against us.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-TRS-01 | Send bad messages in an honest node's name until we isolate that node | A1, A3 | X2, X3 | SD | 3 | 3 | Critical | SR-10, SR-33 | E-14 | Low: see D-03 |
| T-TRS-02 | Behave until trusted again, attack, and repeat | A3 | X2 | S | 2 | 2 | Medium | SR-34 | E-14 | Medium: each round still gains a little time |
| T-TRS-03 | Get a node isolated once, so it can never show that it recovered | A1, A3 | X3 | D | 2 | 3 | High | SR-33, SR-34 | E-14 | Low: see D-09 |
| T-TRS-04 | Cause so many rotation requests that an admin approves without reading | A3 | X5 | SD | 2 | 2 | Medium | SR-30 | E-14 | Medium: depends on a person |
| T-TRS-05 | Silence a node while its last state was normal | A2, A6 | X2 | D | 3 | 2 | High | SR-06, SR-35 | E-14 | Low |
| T-TRS-06 | Make a check crash or time out, so it is skipped | A3 | X2 | DE | 3 | 2 | High | SR-08, SR-36 | E-23 | Low |
| T-TRS-07 | Fill the disk through the quarantine log | A1, A3 | X2 | RD | 2 | 2 | Medium | SR-14, SR-37 | E-09 | Low |
| T-TRS-08 | Use one site to change another site's state | A3 | X2 | TE | 3 | 1 | Medium | SR-10, SR-38 | E-08 | Low |

### 6. AI diagnosis (`DIA`)

The classifier, its training data and its files.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-DIA-01 | Shape readings so an attack is named as a harmless fault | A5 | X2 | T | 2 | 2 | Medium | SR-18, SR-39 | E-08 | Medium: possible when the change is small |
| T-DIA-02 | Put forged days into the training or calibration data | A3, A11 | X8, X9 | T | 3 | 1 | Medium | SR-40 | E-17, E-23 | Medium: a forgery we missed can still get in |
| T-DIA-03 | Replace a model file; some formats run code when loaded | A11, A12 | X8 | TE | 3 | 1 | Medium | SR-41 | E-23 | Low |
| T-DIA-04 | Find an unusual input that gets a confident wrong answer | A5 | X2 | T | 2 | 2 | Medium | SR-39, SR-42 | E-13 | Medium: no classifier is safe from this |
| T-DIA-05 | Keep the diagnosis at UNKNOWN to hide a fault | A3 | X2 | D | 1 | 2 | Low | SR-42 | E-13 | Low |
| T-DIA-06 | Labels leak into a detector, so our results look better than they are | A12 | X11 | I | 2 | 2 | Medium | SR-43 | E-23 | Low |

### 7. Decisions and commands (`DEC`)

What an attacker gains: a wrong action that costs money or damages the battery.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-DEC-01 | Fake dust to cause cleanings that cost money and water | A3, A5 | X2 | S | 3 | 2 | High | SR-21, SR-44 | E-15 | Medium: about one needless cleaning, see D-01 |
| T-DEC-02 | Hide real dust, so the panel is never cleaned | A3 | X2 | T | 2 | 2 | Medium | SR-18, SR-45 | E-15 | Medium: found late |
| T-DEC-03 | Forge output to drain or overcharge the battery | A3 | X2 | T | 3 | 2 | High | SR-46 | E-16 | Low |
| T-DEC-04 | Give a false dust-storm forecast, or none | A10 | X7 | TD | 2 | 1 | Low | SR-47 | E-15 | Low |
| T-DEC-05 | Send a command to the relay | A1, A3 | X1, X3 | SE | 3 | 3 | Critical | SR-11, SR-48 | E-10 | Low: once the relay is designed, see D-05 |
| T-DEC-06 | Replay an old, valid relay command | A2, A6 | X3 | S | 3 | 2 | High | SR-48 | E-10 | Low |
| T-DEC-07 | Cut the link while the relay is in a harmful state | A2, A7 | X3 | D | 3 | 2 | High | SR-49 | E-10 | Low |

### 8. API and dashboard (`API`)

People and programs that reach the dashboard's API over the LAN.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-API-01 | Call an endpoint without logging in | A8 | X4 | SE | 3 | 3 | Critical | SR-50 | E-23 | Low |
| T-API-02 | Act above one's role, or raise one's own role | A8 | X4 | E | 3 | 2 | High | SR-51 | E-23 | Low |
| T-API-03 | Guess a password, or use a default account | A8 | X4 | S | 3 | 3 | Critical | SR-52 | E-23 | Medium: people choose weak passwords |
| T-API-04 | Read the password or the session on the LAN | A1, A2 | X4 | I | 3 | 2 | High | SR-53 | E-23 | Low: see D-08 |
| T-API-05 | Keep using a stolen or old session | A8 | X4 | SE | 3 | 1 | Medium | SR-54 | E-23 | Low |
| T-API-06 | Trick an admin's browser into approving something | A8 | X4 | S | 3 | 2 | High | SR-55 | E-23 | Low |
| T-API-07 | Put a script into a name, a log text or an assistant answer | A3, A8 | X4 | TE | 3 | 2 | High | SR-56 | E-23 | Low |
| T-API-08 | Inject SQL through an API input | A8 | X4, X5 | TIE | 3 | 2 | High | SR-57 | E-23 | Low |
| T-API-09 | Change, move or reuse a key-rotation approval | A8, A12 | X5 | TE | 3 | 1 | Medium | SR-58 | E-14, E-23 | Low: see D-04 |
| T-API-10 | Start an attack run from the dashboard, or pass a file path as the config name | A8 | X4, X11 | E | 3 | 2 | High | SR-59, SR-78 | E-23 | Low: see D-10 |
| T-API-11 | Slow the API down with heavy queries | A8 | X4 | D | 1 | 2 | Low | SR-60 | E-23 | Low |
| T-API-12 | Read secrets or internals from a response or an error | A8 | X4 | I | 2 | 2 | Medium | SR-31, SR-61 | E-23 | Low |

### 9. Assistant (`AST`)

Prompt injection, direct (typed by a user) and indirect (hidden in data), and misuse of Gemini.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-AST-01 | Tell the assistant to act or to ignore its rules | A8 | X4, X6 | E | 2 | 3 | High | SR-62 | E-18 | Low: it cannot act |
| T-AST-02 | Hide instructions in data: a device or site name, a log text, a username | A3, A8 | X2, X6 | TE | 2 | 2 | Medium | SR-63 | E-18 | Low |
| T-AST-03 | Get the Gemini key out of the assistant | A8 | X4, X6 | I | 2 | 3 | High | SR-63, SR-64 | E-18, E-23 | Low |
| T-AST-04 | Get an answer that says no attack is happening | A8, A10 | X6 | T | 2 | 2 | Medium | SR-65 | E-18 | Medium: the model can be wrong |
| T-AST-05 | Use up the Gemini quota | A8 | X4, X6 | D | 1 | 3 | Medium | SR-66 | E-18 | Low |
| T-AST-06 | Get an answer with a link or image that sends data out | A8, A10 | X6 | I | 2 | 1 | Low | SR-56, SR-63 | E-18 | Low |

### 10. Federated learning (`FED`)

One of the three sites is malicious.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-FED-01 | Send a poisoned update | A9 | X9 | T | 3 | 2 | High | SR-67 | E-17 | Medium: the F1 drop is measured |
| T-FED-02 | Send huge or NaN weights that break the model | A9 | X9 | TD | 2 | 2 | Medium | SR-68 | E-17 | Low |
| T-FED-03 | Join as a fake site, or twice | A9 | X9 | S | 3 | 1 | Medium | SR-69 | E-17 | Low |
| T-FED-04 | Send an old round's update again | A9 | X9 | S | 2 | 1 | Low | SR-69 | E-17 | Low |
| T-FED-05 | Raise one's own trust weight | A9 | X9 | E | 3 | 1 | Medium | SR-70 | E-17 | Low |
| T-FED-06 | Learn about a site's data from its updates | A9, A12 | X9 | I | 1 | 1 | Low | SR-71 | E-23 | Medium: updates can still reveal a little |
| T-FED-07 | Poison slowly, or plant a hidden trigger | A9 | X9 | T | 2 | 1 | Low | SR-67, SR-72 | E-17 | High: a hidden trigger passes normal tests |

### 11. Stored data, secrets, supply chain and our own tools (`SUP`)

Everything around the running system.

| ID | Attack | By | Entry | STRIDE | Impact | Ease | Risk | Requirements | Exp. | Risk left |
|---|---|---|---|---|---|---|---|---|---|---|
| T-SUP-01 | Edit the database file directly | A12 | X5 | TRE | 3 | 1 | Medium | SR-58, SR-73 | E-23 | High: whoever controls the laptop controls the data |
| T-SUP-02 | Delete log rows, or deny an action | A8, A12 | X4, X5 | R | 2 | 1 | Low | SR-74 | E-23 | Medium: no hash chain (decision 0009) |
| T-SUP-03 | Find a key committed to the public repo | A1, A11 | X8 | I | 3 | 2 | High | SR-31, SR-75 | E-23 | Low |
| T-SUP-04 | Ship a malicious dependency or CI action | A11 | X8 | TE | 3 | 1 | Medium | SR-76 | E-23 | Medium: a bad release can pass review |
| T-SUP-05 | Change a dataset at its source | A10, A11 | X8 | T | 2 | 1 | Low | SR-77 | E-23 | Low |
| T-SUP-06 | Our attacker client hits a system outside the project | A12 | X11 | DE | 3 | 2 | High | SR-78 | E-23 | Low |
| T-SUP-07 | The main and reference nodes share a key by mistake | A12 | X10 | SE | 3 | 2 | High | SR-32 | E-23 | Low |

## Security requirements

Each one is a statement a test can show to be true or false. "Built by" is the task that must meet it; where P0.3 is
named, it writes the rule and the other task builds it. "SRS" is the requirement it makes precise.

| ID | Requirement | Built by | SRS |
|---|---|---|---|
| SR-01 | The broker refuses every client that has no valid certificate from the project's CA. | P2.1 | FR-BRK-01 |
| SR-02 | From P2.1 the broker has no plaintext and no anonymous listener, and every device checks the broker's certificate before it sends anything. | P2.1, P2.8 | FR-BRK-01 |
| SR-03 | A message whose signature does not verify with the key of the device it names is rejected as `bad_signature`, whatever topic or connection it came from. | P1.1, P1.5 | FR-VER-01 |
| SR-04 | A message that was already accepted, or is older than the last accepted one of that device, is never accepted again, including after the gateway or the device restarts. | P0.3, P2.2 | FR-VER-02 |
| SR-05 | A message whose timestamp is outside the window, in the past or the future, is rejected as `stale` or `future` and changes no stored sequence or time. The one exception is a late reading under the message spec's rule (SR-07). | P0.3, P2.2 | FR-VER-03 |
| SR-06 | A gap in a device's sequence numbers, or silence longer than a configured time, is recorded as a communication fault, and the missing period never counts as normal. | P0.3, P2.2 | FR-VER-04 |
| SR-07 | Readings resent after a link loss follow one written rule (stored as late, or rejected), and never change the current trust state. | P0.3, P1.5, P2.2 | NFR-SEC-08 |
| SR-08 | A message that does not match the format exactly (unknown, missing or repeated field, wrong type, NaN or Infinity, over the size limit) is rejected as `malformed`, and the gateway keeps running. | P1.1, P1.5 | FR-VER-05 |
| SR-09 | Two different messages never have the same signed bytes. | P0.3, P1.1 | FR-DEV-02 |
| SR-10 | The topic, `site_id` and `device_id` of a message name the same device, otherwise it is rejected; the last two are part of the signed bytes. | P0.3, P2.2 | FR-DEV-01, FR-DEV-02 |
| SR-11 | A publish or subscribe outside the written ACL policy has no effect. | P2.1 | FR-BRK-02 |
| SR-12 | A retained or last-will message on a reading topic is never accepted as a live reading. | P2.1, P2.2 | FR-BRK-02 |
| SR-13 | A client cannot take over another device's session: the client ID is bound to the certificate. | P2.1 | NFR-SEC-09 |
| SR-14 | The broker limits connections, message size and queued messages, and honest nodes are still served during a rate-capped flood. | P2.1 | FR-BRK-05 |
| SR-15 | The audit script compares the running broker (listeners, ACLs, anonymous access) with the policy and fails on any difference. | P2.1 | FR-BRK-03 |
| SR-16 | One certificate can be revoked without replacing the others, and the CA's private key is never in Git or readable by the broker process. | P2.1, P6.4 | NFR-SEC-10 |
| SR-17 | Only the response component's own identity can change what the broker allows. | P2.1, P3.5 | NFR-SEC-11 |
| SR-18 | A main-panel reading that disagrees with the reference in a way no physical fault explains lowers trust, even when its signature is valid. | P2.5, P3.4 | FR-REF-02 |
| SR-19 | When the two panels disagree, the reference is not assumed to be right: the weather comparison decides which node loses trust, and if it cannot, neither is normal. A slow fall that fits dust is not such a disagreement. | P2.5, P3.4 | FR-REF-02, FR-TRS-01 |
| SR-20 | Small errors that add up over time raise an alarm, and the miss rate is reported for an attacker who knows the thresholds, with one key and with both. | P2.6, P3.6, P5.3 | FR-TWN-02, FR-REF-02 |
| SR-21 | A slow fall counts as dust only at a rate dust can have. If output does not recover after a cleaning, the panel is reported as a possible forgery and gets no further cleaning advice until a person checks it. | P3.7, P4.1 | NFR-SEC-12 |
| SR-22 | A reading whose physics checks were skipped is marked as not checked. It never raises trust, and a skipped period longer than the weather and the battery model explain makes the node suspect. | P1.6, P2.5, P3.4 | NFR-SEC-13 |
| SR-23 | A reading whose power does not match its voltage times its current, beyond the sensor tolerance, is flagged. | P2.5 | FR-REF-03 |
| SR-24 | Values that stay flat or repeat an earlier day while the reference changes are flagged. | P2.5, P3.1 | FR-REF-02 |
| SR-25 | A clock jump above a set limit, on a device or the gateway, is logged, and the source of time for each is written down. | P0.3, P2.8 | NFR-SEC-14 |
| SR-26 | An honest device that restarts is accepted again without manual work, and repeated restarts are reported as a communication fault. | P0.3, P2.2, P2.8 | NFR-SEC-15 |
| SR-27 | A sensor that cannot be read is reported as missing, never as zero or as its last value. | P0.3, P1.4, P1.8 | NFR-SEC-16 |
| SR-28 | Shading of the main panel and of both panels are told apart, and a covered reference is reported as a problem with the reference, not with the main panel. | P2.5 | FR-REF-04 |
| SR-29 | Each real board holds only its own key, so a stolen board exposes one node. | P6.4 | NFR-SEC-03 |
| SR-30 | A key is rotated only after an admin approves it. Repeated proposals for one node are merged into one, with the reason shown. | P3.5 | FR-RSP-04 |
| SR-31 | No key, password or token appears in any log, error, serial output, API response or file in Git; firmware source holds only `SIM-ONLY` placeholders. | P0.8, P1.2 | NFR-SEC-01, NFR-SEC-02 |
| SR-32 | The system refuses to start if two identities have the same key. | P1.2, P1.5 | FR-DEV-01 |
| SR-33 | A rejected message lowers a node's trust only if it came over that node's own authenticated connection; any other is logged as an attack by an unknown sender. | P2.2, P3.4 | NFR-SEC-17 |
| SR-34 | An isolated node's messages are still checked but feed no decision. It returns to normal only after an observation period, which gets longer each time it is isolated. | P3.5 | FR-RSP-01, FR-RSP-03 |
| SR-35 | Trust expires: a node without fresh, checked evidence does not pass the trust gate. | P3.4 | FR-TRS-03 |
| SR-36 | If any check crashes, times out or returns no result, the trust gate refuses. | P3.4 | FR-TRS-03 |
| SR-37 | The quarantine log has a size limit and counts repeated rejects instead of storing each one. | P2.2 | NFR-SEC-18 |
| SR-38 | All gateway state is kept per site and device: an attack on one node changes no other site's state. | P1.5, P3.4 | NFR-SEC-19 |
| SR-39 | No diagnosis becomes a decision unless the trust gate passes it, and a diagnosis never raises a trust score. | P3.3, P3.4 | FR-TRS-03 |
| SR-40 | Models and thresholds are trained only on data from recorded runs that the trust gate passed. | P3.1, P6.5 | NFR-SEC-20 |
| SR-41 | A model file is loaded only if its hash matches the recorded one. | P3.2 | NFR-SEC-21 |
| SR-42 | An input the classifier is unsure about is reported as UNKNOWN, and UNKNOWN for longer than a set time is itself reported. | P3.3 | FR-UNC-02 |
| SR-43 | No gateway code reads the ground-truth labels. | P3.1 | NFR-DAT-01 |
| SR-44 | No cleaning is recommended on untrusted data, and never more often than a set minimum interval. | P4.1 | FR-CLN-03 |
| SR-45 | The soiling estimate uses trusted data only, and a panel that shows no dust for longer than is plausible is reported. | P3.7 | FR-PFD-03 |
| SR-46 | An energy decision uses trusted data only and always stays inside the battery's limits. | P4.2 | FR-ENG-02 |
| SR-47 | Forecast values are range-checked, and a missing or odd forecast alone never starts or cancels an action. | P4.1, P4.2 | FR-CLN-02 |
| SR-48 | A relay command is carried out only if the gateway signed it, it has not expired and it was not used before. | P0.3, P4.2 | FR-BRK-04 |
| SR-49 | The relay goes to a safe state by itself when it loses contact with the gateway. | P4.2, P4.8 | NFR-SEC-22 |
| SR-50 | Every endpoint except login answers `401` without a valid session. | P2.7 | FR-API-02 |
| SR-51 | An action above the user's role answers `403`, and only an admin can change a role. | P2.7 | FR-API-02 |
| SR-52 | Repeated failed logins are slowed down or blocked, and no account has a default password. | P2.7 | NFR-SEC-23 |
| SR-53 | The API accepts connections from other machines only over HTTPS. | P2.7 | NFR-SEC-24 |
| SR-54 | A session expires, and ends at logout, when the role changes and when the user is disabled. | P2.7 | NFR-SEC-25 |
| SR-55 | A request that changes something is refused unless it comes from our own page. | P2.7 | NFR-SEC-26 |
| SR-56 | Text from devices, users, logs and the assistant is always shown as plain text, and loads no link or image. | P2.7, P4.5, P4.6 | NFR-SEC-27 |
| SR-57 | Every API input is validated, and every database query uses parameters. | P1.5, P1.7 | NFR-SEC-28 |
| SR-58 | An approval decision is final, belongs to one device, is made by an active admin and is used once. | P1.5, P3.5 | FR-RSP-04 |
| SR-59 | The API starts only saved experiment configs, chosen by name, and a run with attacks needs every condition in `SECURITY.md`. | P4.7 | NFR-SEC-05, NFR-SEC-06 |
| SR-60 | Every list endpoint caps its row count and time range. | P1.7 | NFR-SEC-29 |
| SR-61 | No API response contains a stack trace, a file path or a raw signed message. | P1.7, P2.7 | NFR-SEC-01 |
| SR-62 | The assistant has no function that changes anything. | P4.6 | FR-AST-04 |
| SR-63 | The assistant's snapshot holds only numbers and words from fixed lists, never text from a device, a user or a log. | P4.6 | FR-AST-03 |
| SR-64 | The Gemini key never appears in a prompt, an answer, a log or the browser. | P4.6 | NFR-SEC-07 |
| SR-65 | The trust state from the database is shown beside every assistant answer, and answers quote snapshot values. | P4.6 | FR-AST-02 |
| SR-66 | Free questions are limited per user, and the default questions work without Gemini. | P4.6 | FR-AST-01 |
| SR-67 | Median and trust-weighted aggregation limit one bad site, and the drop in F1 is reported against plain FedAvg. | P4.4 | FR-FED-03 |
| SR-68 | A federated update is checked for shape, finite values and size before it is used. | P4.3, P4.4 | FR-FED-03 |
| SR-69 | Only the known sites take part, each with one update per round, and an update for another round is refused. | P4.3 | NFR-SEC-30 |
| SR-70 | A site's trust weight comes from the gateway, never from the site's own update. | P4.4 | FR-FED-03 |
| SR-71 | No raw reading leaves a site during federated training. | P4.3 | FR-FED-02 |
| SR-72 | A new global model replaces the old one only if it is not worse on a fixed test set, and the old one is kept. | P4.4 | NFR-SEC-31 |
| SR-73 | Only the account that runs the system can write the database file. | P1.5, P5.7 | NFR-SEC-32 |
| SR-74 | Approvals, responses and decisions record who or what caused them and when, and no API call edits or deletes a log row. | P1.5, P2.7 | NFR-SEC-33 |
| SR-75 | CI blocks files that look like secrets, and a leaked secret is replaced, not only deleted. | P1.2 | NFR-SEC-01 |
| SR-76 | Dependencies are pinned by lock files in Git, and an update is a reviewed change. | P0.8, P1.7 | NFR-SEC-34 |
| SR-77 | A downloaded dataset is used only if its checksum matches. | P0.5 | NFR-DAT-03 |
| SR-78 | The attacker client refuses any host not on its allow list, and its rate cap and kill switch cannot be turned off by a config. | P2.3 | NFR-SEC-04, NFR-SEC-05 |

Version 1 of this document marked 27 requirements `new`, because the SRS had none for them: SR-07, SR-13, SR-16, SR-17,
SR-21, SR-22, SR-25, SR-26, SR-27, SR-33, SR-37, SR-38, SR-40, SR-41, SR-49, SR-52, SR-53, SR-54, SR-55, SR-56,
SR-57, SR-60, SR-69, SR-72, SR-73, SR-74, SR-76. SRS version 2 added all 27 as NFR-SEC-08–34.

## Coverage check

How many attacks each way in has, per STRIDE letter. One attack can count in several cells.

| Entry | Way in | S | T | R | I | D | E |
|---|---|---|---|---|---|---|---|
| X1 | Network → broker | 12 | 4 | – | 2 | 8 | 4 |
| X2 | Broker → gateway | 15 | 11 | 1 | – | 10 | 3 |
| X3 | Gateway → broker | 3 | 1 | – | – | 3 | 2 |
| X4 | Browser → API | 4 | 2 | 1 | 4 | 2 | 7 |
| X5 | API ↔ database ↔ gateway | 1 | 3 | 2 | 1 | 1 | 3 |
| X6 | API ↔ Gemini | – | 2 | – | 2 | 1 | 2 |
| X7 | Open-Meteo → gateway | – | 1 | – | – | 1 | – |
| X8 | Internet and repo → laptop | – | 4 | – | 2 | – | 2 |
| X9 | Site clients → federated server → classifier | 2 | 4 | – | 1 | 1 | 1 |
| X10 | Physical world → device | 4 | 7 | – | 2 | 4 | 4 |
| X11 | Experiment tools → system | – | – | – | 1 | 1 | 2 |

Why a cell is empty:

- **X1 R:** readings are signed and rejects are logged; proving to an outsider who sent a reading is not a goal of this project.
- **X2 I:** reading the traffic is counted at X1.
- **X3 R:** every response action is stored with its reason (contract C4).
- **X3 I:** a block or a relay command holds nothing secret.
- **X6 S:** the address is fixed and the connection is HTTPS.
- **X6 R:** nothing the assistant says causes an action, so there is nothing to deny.
- **X7 S:** a false server and a false forecast have the same effect, counted under T.
- **X7 R:** the forecast used is stored with each decision (contract C4).
- **X7 I:** only a public location is sent.
- **X7 E:** the answer is range-checked data and is never run.
- **X8 S:** a false source is caught by the same checksum or lock file, counted under T.
- **X8 R:** Git records who changed what.
- **X8 D:** a missing download stops a build, not the running system.
- **X9 R:** each update carries its site and round (contract C15).
- **X10 R:** people at the panels are not users of the system.
- **X11 S:** the tools run from the project's own command line.
- **X11 T:** changing a config or a result file is a reviewed Git change.
- **X11 R:** every attack run is logged with its config, seed and supervising student.

## Design findings

Problems in the current documents and code, found while writing this threat model. P0.4 does not change other tasks'
files; the tasks in the last column decide the fix. "Level" says how urgent the fix is: **Critical** gets around the trust
check itself, **High** must be settled before P1 and P2 build on it, **Medium** can wait for the named task.

| ID | Level | Finding | Attacks | Proposed fix | For |
|---|---|---|---|---|---|
| D-01 | Critical | **Settled in SRS version 2 (15 Dec 2026): FR-CLN-03 keeps 0 for attacks the checks can see and reports imitated dust on its own line, with SR-21 (NFR-SEC-12) limiting the damage.** Kept for the record. **A stolen main key can imitate dust.** A slow false fall looks like real dust to the twin and to the reference. The target "cleanings under attack = 0" (FR-CLN-03) may not be reachable for this attack. (Evidence: `physics.md` §9: for dust, "both checks agree".) | T-FRG-04, T-DEC-01 | Limit the damage (SR-21, SR-44), and report this attack on its own line in E-15 instead of hiding it in an average. | P0.1, P3.4, P3.7, P4.1, P5.4 |
| D-02 | Critical | **Settled in the design by the physics spec (gate P0 review, 15 Dec 2026): on controller-limited steps the reference still bounds the main current from above (physics §7.3), and the steps a forger can still hide count as not checked (SR-22); P2.5 and P3.4 build it.** Kept for the record. **The sender can switch off our checks.** The twin, the reference ratio and the V × I check are skipped when the main node itself reports a high voltage (battery full). With the main key, an attacker reports 14.5 V and any current. (Evidence: `physics.md` §7.3, §8.4.) | T-FRG-05 | Count such readings as not checked (SR-22), and estimate the battery state from our own model instead of trusting the message. | P0.3, P1.6, P2.5, P3.4 |
| D-03 | Critical | **Settled in the design by SRS version 2 (15 Dec 2026): SR-33 is NFR-SEC-17, and the architecture's Verifier notes the connection each message came over; P2.2 and P3.4 build it.** Kept for the record. **An honest node can be framed.** The trust score uses signature failures, and no rule says they must come from that node's own connection. (Evidence: SRS FR-TRS-01, FR-RSP-01.) | T-TRS-01 | SR-33. | P2.2, P3.4 |
| D-04 | High | **Settled in the design by store schema version 4 (gate P0 review, 15 Dec 2026): the nine gaps found are schema triggers, each with a test in `tests/test_store_approvals.py`.** Kept for the record. **The database's approval rules have gaps.** With write access to the file, a rejected rotation can be set to approved without a new decision, an approved one can be moved to another device or used twice, and a disabled admin can approve. We know no way to do this through the planned API. (Evidence: tested on an in-memory copy of `schema.sql`, 12 Dec 2026.) | T-API-09, T-SUP-01 | Add triggers: status only moves forward, the device is fixed, one use, the admin is not disabled (SR-58). | P0.7, P1.5, P3.5 |
| D-05 | High | **Settled by [decision 0012](decisions/0012-load-relay-on-the-main-node.md) (15 Dec 2026): one load relay on the main node, commanded only by the gateway through the broker; topic, format and safe state left to P0.3, P2.1, P4.2 and P4.8.** Kept for the record. **The relay had no design.** FR-BRK-04 and E-10 need relay commands, but no relay is in the architecture, the ACL policy or the message spec. (Evidence: search of the three files, 12 Dec 2026.) | T-DEC-05, T-DEC-06, T-DEC-07 | Decide who sends and receives a command, its topic and its signed format (SR-48, SR-49). | P0.2, P0.3, P3.6, P4.2 |
| D-06 | High | **Resolved by the gate P0 review (15 Dec 2026): resent readings of the current boot up to 15 min old are stored marked late and never used for trust or decisions (message spec "Late readings").** Kept for the record. **Resent readings would be rejected.** Devices resend buffered readings with their original time, but the default window is 5 s, so a short network cut loses that data for good. (Evidence: `simulator-devices.instructions.md`, `message-spec.md`.) | T-NET-04, T-NET-10 | Write one rule for late readings (SR-07). | P0.3, P1.4, P2.2 |
| D-07 | High | **Resolved by PR #50 (15 Dec 2026): gaps are now recorded, not rejected.** Kept for the record. **A sequence gap had no agreed result.** The message spec lists a gap as a reason to reject, the SRS says to detect it, and the store has no such cause. If a gap is rejected, one lost message could block a node. (Evidence: `message-spec.md`, FR-VER-04, `schema.sql`.) | T-NET-05 | Record the gap and accept the message (SR-06). | P0.3, P1.5, P2.2 |
| D-08 | High | **Settled by the architecture (gate P0 review, 15 Dec 2026): the API listens on localhost until P2.7 adds HTTPS, then accepts other machines over HTTPS only (NFR-SEC-24).** Kept for the record. **Passwords cross the LAN unencrypted.** The architecture has the browser reach the API over HTTP from any machine, and no document asks for HTTPS. (Evidence: `architecture.md`, Deployment.) | T-API-04 | HTTPS, or localhost only until it exists (SR-53). | P1.7, P2.7 |
| D-09 | Medium | **Isolation may be permanent.** Blocking a node's topic also stops the readings that would show it has recovered. (Evidence: FR-RSP-01, FR-RSP-03.) | T-TRS-03 | Keep checking an isolated node but use it for nothing (SR-34). | P2.1, P3.5 |
| D-10 | Medium | **Settled in the design by API outline version 2 (gate P0 review, 15 Dec 2026): attack runs have their own admin-only endpoint, name the supervising student and run only after the broker check and the kill-switch self-test; the operator's run endpoint refuses a config with attacks. P4.7 builds it.** Kept for the record. **Attacks can be started from the dashboard.** An operator can start any saved run, while `SECURITY.md` asks for a supervising student and a tested kill switch. (Evidence: `api.md`, `SECURITY.md`.) | T-API-10 | SR-59. | P0.7, P4.7 |

### Experiment variants to add

No new experiment is needed. These existing ones need an extra variant in their config; the tasks that build and run
the attacks (P2.3, P2.8, P3.6, P5.2–P5.6) add them.

| Experiment | Variant |
|---|---|
| E-07 | Hold messages during a link loss, then release them (T-NET-04) |
| E-08 | Imitated dust (T-FRG-04); false high voltage (T-FRG-05); stolen reference key (T-FRG-07); values left empty with a valid key (T-FRG-11) |
| E-11 | Client-ID takeover (T-BRK-04) |
| E-14 | Framing an honest node (T-TRS-01); attacking again after recovery (T-TRS-02) |
| E-15 | Imitated dust, reported on its own line (T-DEC-01) |
| E-17 | NaN weights (T-FED-02); fake site (T-FED-03) |
| E-18 | Instructions hidden in data (T-AST-02) |

## What stays dangerous

Attacks that keep a high risk after every requirement is met:

| Attack | What it is | Why |
|---|---|---|
| T-FRG-03 | Keep the drift just under our alarm level | a small constant error stays hidden |
| T-FRG-04 | Fake a slow fall that looks exactly like dust | to our physics checks it is dust, see D-01 |
| T-FRG-08 | With both keys: a forgery that fits the physics everywhere | no honest witness is left |
| T-DEV-11 | Load changed firmware onto a board | there is no secure boot (plan §2.4) |
| T-FED-07 | Poison slowly, or plant a hidden trigger | a hidden trigger passes normal tests |
| T-SUP-01 | Edit the database file directly | whoever controls the laptop controls the data |

We do not defend against these, and the report must say so:

- **Both keys of a site, and a forgery that fits the weather.** Nothing is left to contradict it. Its miss rate is
  measured separately from the single-key case (E-08).
- **Whoever controls the gateway laptop, or a malicious admin.** Every check runs there.
- **Long physical access to a board.** Secure boot and a secure element are out of scope (plan §2.4).
- **Editing the log after the fact.** The hash-chained log was dropped (decision 0009).
- **Two bad sites out of three** in federated learning. A median can outvote one, not two.
- **Strong jamming or flooding.** We notice it and stop trusting old data; we cannot stop it.

## Keeping this up to date

- A task that adds a way in, or finds a new attack, adds its row here in the same PR.
- `tests/test_threat_model.py` fails if an attack has no requirement or no existing experiment, if a requirement is
  unused or has no task, if a risk level does not match its scores, or if the coverage table is out of date. Keep the
  table layout.
- **Recheck against the message format, done in the gate P0 review (15 Dec 2026).** SR-04, SR-05, SR-06, SR-07,
  SR-09, SR-10, SR-25, SR-26, SR-27 and SR-48 depend on it:
  - SR-05 and SR-07: the late-readings rule is the one exception to the window (SR-05 says so).
  - SR-06: gaps are recorded, not rejected; silence is P2.2's.
  - SR-09: fixed field order, no `=` or LF in a value, and an empty value only in a measurement, so two different
    messages never sign the same bytes.
  - SR-10: topic, `site_id` and `device_id` are checked; the publisher waits for P2.1's TLS identity.
  - SR-25 and SR-26: the time sources are written in the spec; clock-jump logging and restart reporting are P2.2's.
  - SR-27: a missing value is an empty, signed value, which opened T-FRG-11.
  - SR-48: the command topic is reserved and only the gateway publishes it; the signed command is P4.2's.
  - **SR-04: a gap in the code.** The P1.5 Verifier starts with no sequence state after a gateway restart, so a message
    held back for under the window and released just after a restart is accepted out of order. It is fixed in the
    P1.5 code review, with a test that fails first.
