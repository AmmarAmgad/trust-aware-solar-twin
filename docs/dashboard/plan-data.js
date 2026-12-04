// Team plan board: the single source of truth for docs/dashboard/index.html.
// Generated JSON. Change it through scripts/plan_board.py (CLI or `serve`), not by hand,
// so humans and agents follow the same rules. Dependencies change only via docs/decisions/.

window.PLAN = {
  "meta": {
    "project": "Trust-Aware Digital Twin for Solar Microgrids",
    "repo": "https://github.com/AmmarAmgad/trust-aware-solar-twin",
    "branch": "dev",
    "updated": "2026-12-04",
    "team": [
      "Ammar",
      "Megz",
      "Bondok",
      "Omar",
      "Asseel",
      "Tuqa",
      "Tasbih"
    ],
    "handoffTemplate": "docs/handoff/TEMPLATE.md"
  },
  "tracks": {
    "SEC": {
      "name": "Security",
      "color": "#ff5c6c"
    },
    "PHY": {
      "name": "Physics & simulation",
      "color": "#ffb02e"
    },
    "AI": {
      "name": "AI",
      "color": "#b07cff"
    },
    "PLAT": {
      "name": "Platform & contracts",
      "color": "#4da3ff"
    },
    "DEC": {
      "name": "Decisions",
      "color": "#3ddc84"
    },
    "UI": {
      "name": "Dashboard & assistant",
      "color": "#ff6ec7"
    },
    "EXP": {
      "name": "Experiments & report",
      "color": "#2fd4d4"
    },
    "HW": {
      "name": "Hardware",
      "color": "#ff8a3d"
    }
  },
  "features": [
    {
      "id": "PRED",
      "name": "Predictive fault detection",
      "tasks": [
        "P3.7",
        "P4.1"
      ]
    },
    {
      "id": "XAI",
      "name": "Explainable AI",
      "tasks": [
        "P3.3",
        "P4.5"
      ]
    },
    {
      "id": "UNC",
      "name": "Uncertainty-aware diagnosis",
      "tasks": [
        "P3.3",
        "P5.1"
      ]
    },
    {
      "id": "FL",
      "name": "Federated learning",
      "tasks": [
        "P4.3",
        "P4.4",
        "P5.5"
      ]
    },
    {
      "id": "ACR",
      "name": "Autonomous cyber response",
      "tasks": [
        "P3.4",
        "P3.5",
        "P5.3"
      ]
    },
    {
      "id": "CLEAN",
      "name": "Intelligent cleaning optimization",
      "tasks": [
        "P3.7",
        "P4.1",
        "P5.4"
      ]
    },
    {
      "id": "ENERGY",
      "name": "Smart energy management",
      "tasks": [
        "P4.2",
        "P5.4"
      ]
    }
  ],
  "phases": [
    {
      "id": "P0",
      "name": "Analysis & design",
      "goal": "Agree on what we build and how the parts talk before writing code.",
      "gate": [
        {
          "text": "SRS + use-case diagram reviewed by the team",
          "done": false
        },
        {
          "text": "Component, deployment, sequence, class and state diagrams committed",
          "done": false
        },
        {
          "text": "Message format v1 draft (with site_id) and threat model committed",
          "done": false
        },
        {
          "text": "Data sources and physics spec committed; every P0 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P1",
      "name": "Walking skeleton",
      "goal": "One clean simulated day flows end to end through a signed message.",
      "gate": [
        {
          "text": "A clean simulated day on real PVGIS weather reaches the dashboard through signed messages",
          "done": false
        },
        {
          "text": "Main and reference devices use separate key identities",
          "done": false
        },
        {
          "text": "README run instructions tested by a student who did not write them",
          "done": false
        },
        {
          "text": "Every P1 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P2",
      "name": "Security & detection",
      "goal": "Reject bad messages, simulate faults, and detect drift.",
      "gate": [
        {
          "text": "No-credentials, tampered, replay and broker attacks rejected and logged with the right cause",
          "done": false
        },
        {
          "text": "Clean traffic passes (false rejections reported)",
          "done": false
        },
        {
          "text": "mTLS + per-topic ACL in place and the ACL audit script passes",
          "done": false
        },
        {
          "text": "Four fault types simulated with separate labels; CUSUM alarms on dust, not on clean days",
          "done": false
        },
        {
          "text": "Every P2 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P3",
      "name": "AI & trust",
      "goal": "Name the cause, know how sure we are, explain it, and respond to attacks.",
      "gate": [
        {
          "text": "Cause + confidence + conformal set + SHAP on held-out days (split by day)",
          "done": false
        },
        {
          "text": "Trust response isolates contradictable forgeries; key rotation waits for human approval",
          "done": false
        },
        {
          "text": "Soiling-rate forecast works on simulated dust",
          "done": false
        },
        {
          "text": "Physics-consistent forgery miss rate recorded, single-key and full-key",
          "done": false
        },
        {
          "text": "Every P3 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P4",
      "name": "Decisions, federated & dashboard",
      "goal": "Turn trusted diagnoses into decisions and show everything to the operator.",
      "gate": [
        {
          "text": "Cleaning and energy decisions correct on dust, rejected on attack",
          "done": false
        },
        {
          "text": "Three-site federated model trains; a poisoned site is down-weighted",
          "done": false
        },
        {
          "text": "Full dashboard and read-only assistant working",
          "done": false
        },
        {
          "text": "Experiment runner runs every seeded config",
          "done": false
        },
        {
          "text": "Every P4 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P5",
      "name": "Experiments & report",
      "goal": "Prove each layer's value with reproducible numbers. The software prototype is complete here.",
      "gate": [
        {
          "text": "Every result table reproduces from a clean checkout",
          "done": false
        },
        {
          "text": "Report with a limits section and updated UML",
          "done": false
        },
        {
          "text": "Full demo runs from a fresh clone",
          "done": false
        },
        {
          "text": "Every P5 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P6",
      "name": "Hardware",
      "goal": "Replace the simulated parts with real ESP32-S3 boards, safely.",
      "gate": [
        {
          "text": "Wiring reviewed and first power-up supervised by an instructor (before anything else)",
          "done": false
        },
        {
          "text": "Two boards, separate keys in eFuse",
          "done": false
        },
        {
          "text": "Signed real readings from both boards reach the same Verifier",
          "done": false
        },
        {
          "text": "Twin residual on clean real days within a measured noise band",
          "done": false
        }
      ]
    }
  ],
  "tasks": [
    {
      "id": "P0.1",
      "title": "Requirements & use cases",
      "track": "PLAT",
      "deps": [],
      "summary": "Functional and non-functional requirements, use-case diagram, the list of experiments and metrics.",
      "done": "SRS and use-case diagram in docs/design/, reviewed by the team.",
      "owns": [
        "C14"
      ],
      "uses": [],
      "issue": 6
    },
    {
      "id": "P0.2",
      "title": "Architecture",
      "track": "PLAT",
      "deps": [
        "P0.1"
      ],
      "summary": "Component and deployment diagrams, module boundaries, what runs where.",
      "done": "Component + deployment diagrams in docs/design/ and docs/architecture.md updated.",
      "owns": [],
      "uses": [],
      "issue": 7
    },
    {
      "id": "P0.3",
      "title": "Message format v1 draft",
      "track": "SEC",
      "deps": [
        "P0.2"
      ],
      "summary": "Topics, fields (incl. site_id), canonical string, HMAC-SHA256, sequence and timestamp rules; sequence diagram of one reading.",
      "done": "docs/message-spec.md drafted with a test vector; sequence diagram committed.",
      "owns": [
        "C1",
        "C16"
      ],
      "uses": [],
      "issue": 8
    },
    {
      "id": "P0.4",
      "title": "Threat model",
      "track": "SEC",
      "deps": [
        "P0.2"
      ],
      "summary": "Assets, attackers, attack catalogue including API, prompt injection and federated poisoning; security requirements.",
      "done": "docs/threat-model.md complete; every attack maps to an experiment.",
      "owns": [],
      "uses": [],
      "issue": 9
    },
    {
      "id": "P0.5",
      "title": "Data sources",
      "track": "AI",
      "deps": [],
      "summary": "PVGIS hourly weather for Cairo, Aswan and Alexandria; GPVS-Faults; labels file format.",
      "done": "Download scripts in data/ work on a fresh laptop; labels schema documented.",
      "owns": [
        "C5"
      ],
      "uses": [],
      "issue": 10
    },
    {
      "id": "P0.6",
      "title": "Physics spec",
      "track": "PHY",
      "deps": [],
      "summary": "Panel parameters (placeholders until datasheets), simulator vs twin models, Isc normalisation, fault models.",
      "done": "docs/design/physics.md agreed by the team.",
      "owns": [],
      "uses": [],
      "issue": 11
    },
    {
      "id": "P0.7",
      "title": "Interfaces & diagrams",
      "track": "PLAT",
      "deps": [
        "P0.2",
        "P0.3"
      ],
      "summary": "Sensor, Clock, KeyProvider and trust contracts; class and state diagrams; SQLite schema and API outline.",
      "done": "Class + state diagrams committed; interface signatures agreed.",
      "owns": [
        "C3",
        "C4",
        "C12"
      ],
      "uses": [
        "C1"
      ],
      "issue": 12
    },
    {
      "id": "P1.1",
      "title": "Signing library",
      "track": "SEC",
      "deps": [
        "P0.3"
      ],
      "summary": "Message v1 encode/decode and HMAC signing with known-answer tests.",
      "done": "Signing tests pass, including wrong key, flipped byte and reordered field.",
      "owns": [
        "C1"
      ],
      "uses": []
    },
    {
      "id": "P1.2",
      "title": "Keys, clock & sensor",
      "track": "SEC",
      "deps": [
        "P0.7",
        "P0.4"
      ],
      "summary": "KeyProvider with split dev keys from env vars, Clock and Sensor implementations.",
      "done": "Main and reference get different keys; no key in logs or repr (tested).",
      "owns": [
        "C2",
        "C3"
      ],
      "uses": []
    },
    {
      "id": "P1.3",
      "title": "Plant simulator",
      "track": "PHY",
      "deps": [
        "P0.5",
        "P0.6"
      ],
      "summary": "Clean day on PVGIS weather, 100 W main + 10 W reference, seeded, labels written apart.",
      "done": "Same seed gives the same day byte for byte; labels file separate.",
      "owns": [
        "C5"
      ],
      "uses": [
        "C3"
      ]
    },
    {
      "id": "P1.4",
      "title": "Virtual devices",
      "track": "PLAT",
      "deps": [
        "P0.2",
        "P1.1",
        "P1.2",
        "P1.3"
      ],
      "summary": "Main and reference devices read sensors, sign and publish over a local broker.",
      "done": "Both devices publish signed messages; mocked-broker test passes.",
      "owns": [],
      "uses": [
        "C1",
        "C2",
        "C3"
      ]
    },
    {
      "id": "P1.5",
      "title": "Verifier & ingest",
      "track": "SEC",
      "deps": [
        "P0.3",
        "P0.7",
        "P1.1"
      ],
      "summary": "Verifier with basic reject cases; accepted readings stored in SQLite.",
      "done": "One test per reject case; clean messages stored.",
      "owns": [
        "C4"
      ],
      "uses": [
        "C1",
        "C2"
      ]
    },
    {
      "id": "P1.6",
      "title": "Digital twin",
      "track": "PHY",
      "deps": [
        "P0.6",
        "P1.3"
      ],
      "summary": "pvlib twin of the main panel; residual on a clean day.",
      "done": "Residual on a clean simulated day within the expected noise band.",
      "owns": [
        "C6"
      ],
      "uses": [
        "C3"
      ]
    },
    {
      "id": "P1.7",
      "title": "API & UI skeleton",
      "track": "UI",
      "deps": [
        "P0.7",
        "P1.5"
      ],
      "summary": "FastAPI read endpoints and a React (Vite + TS) page in web/ showing the day.",
      "done": "The day's readings appear in the browser from SQLite.",
      "owns": [
        "C12"
      ],
      "uses": [
        "C4"
      ]
    },
    {
      "id": "P2.1",
      "title": "Broker hardening",
      "track": "SEC",
      "deps": [
        "P1.4"
      ],
      "summary": "Self-signed CA, per-device certificates, mutual TLS, per-topic ACL, ACL audit script.",
      "done": "Audit script passes; a client without a certificate is refused.",
      "owns": [
        "C16"
      ],
      "uses": []
    },
    {
      "id": "P2.2",
      "title": "Verifier + quarantine",
      "track": "SEC",
      "deps": [
        "P1.5"
      ],
      "summary": "All reject causes, configurable timestamp window, quarantine log (optional: hash-chained).",
      "done": "Every reject cause logged with INTEGRITY_VIOLATION or COMM_FAULT; tests per cause.",
      "owns": [],
      "uses": [
        "C1",
        "C4"
      ]
    },
    {
      "id": "P2.3",
      "title": "Attacker client",
      "track": "SEC",
      "deps": [
        "P1.4",
        "P2.1"
      ],
      "summary": "Rate cap, kill switch, seeded and logged runs; no-credentials, tamper, replay, retained-message and wildcard attacks.",
      "done": "Each attack runs against the local broker only and is rejected by the system.",
      "owns": [],
      "uses": [
        "C1",
        "C14",
        "C16"
      ]
    },
    {
      "id": "P2.4",
      "title": "Fault injection",
      "track": "PHY",
      "deps": [
        "P1.3"
      ],
      "summary": "Dust, shading, series resistance, stuck/biased sensor; labels apart.",
      "done": "Each fault changes the physical signal; labels file lists it.",
      "owns": [],
      "uses": [
        "C5",
        "C14"
      ]
    },
    {
      "id": "P2.5",
      "title": "Reference & physics check",
      "track": "PHY",
      "deps": [
        "P1.6"
      ],
      "summary": "Reference-panel channel normalised by rated Isc; V/I/P consistency check.",
      "done": "Reference agrees with the twin on clean days; forged V/I mismatch flagged.",
      "owns": [
        "C6"
      ],
      "uses": []
    },
    {
      "id": "P2.6",
      "title": "CUSUM",
      "track": "PHY",
      "deps": [
        "P1.6",
        "P2.4"
      ],
      "summary": "CUSUM on the twin residual, parameters from config.",
      "done": "Alarms on simulated dust, silent on clean days (tests for both).",
      "owns": [],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P2.7",
      "title": "Live dashboard + auth",
      "track": "UI",
      "deps": [
        "P1.7",
        "P2.2"
      ],
      "summary": "Live status, residual chart, quarantine log; API login and roles.",
      "done": "Unauthenticated API calls refused; live view updates.",
      "owns": [
        "C12"
      ],
      "uses": [
        "C4"
      ]
    },
    {
      "id": "P3.1",
      "title": "Features & training data",
      "track": "AI",
      "deps": [
        "P2.4",
        "P2.5",
        "P2.6"
      ],
      "summary": "Window features from verifier, twin, reference and CUSUM; simulated + GPVS-Faults; split by day.",
      "done": "Feature table reproducible from a seeded config; no label in gateway code.",
      "owns": [
        "C7"
      ],
      "uses": [
        "C5",
        "C6"
      ]
    },
    {
      "id": "P3.2",
      "title": "Cause classifier",
      "track": "AI",
      "deps": [
        "P2.4",
        "P3.1"
      ],
      "summary": "Random Forest / XGBoost with UNKNOWN; Isolation Forest baseline (optional: GRU/LSTM).",
      "done": "F1 per cause on held-out days reported; model saved for the gateway.",
      "owns": [
        "C8"
      ],
      "uses": [
        "C7"
      ]
    },
    {
      "id": "P3.3",
      "title": "Uncertainty + XAI",
      "track": "AI",
      "deps": [
        "P2.5",
        "P3.2"
      ],
      "summary": "Conformal prediction sets (90 % coverage) and SHAP explanations + evidence-card data.",
      "done": "Measured coverage near 90 %; every diagnosis carries a set and top SHAP features.",
      "owns": [
        "C8"
      ],
      "uses": [
        "C7"
      ]
    },
    {
      "id": "P3.4",
      "title": "Trust score",
      "track": "SEC",
      "deps": [
        "P2.2",
        "P2.5"
      ],
      "summary": "Per-node score from crypto, residual and reference; normal / suspect / isolated; trust gate.",
      "done": "Score drops on forged data, stays high on dust (tests).",
      "owns": [
        "C9"
      ],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P3.5",
      "title": "Autonomous response",
      "track": "SEC",
      "deps": [
        "P2.1",
        "P3.4"
      ],
      "summary": "Down-weight, isolate (block topic), continue on twin estimates, auto-recover; human approval for key rotation.",
      "done": "Isolation and recovery tested; key rotation only after approval.",
      "owns": [
        "C10"
      ],
      "uses": [
        "C9",
        "C16",
        "C2"
      ]
    },
    {
      "id": "P3.6",
      "title": "Advanced attacks",
      "track": "SEC",
      "deps": [
        "P2.3"
      ],
      "summary": "Valid-key forgery (single/full key), detector-aware drift, clock shift, delay/burst, command injection, capped DoS.",
      "done": "Seeded configs for each; all respect the rate cap and kill switch.",
      "owns": [],
      "uses": [
        "C2",
        "C14"
      ]
    },
    {
      "id": "P3.7",
      "title": "Soiling forecast",
      "track": "AI",
      "deps": [
        "P2.4",
        "P2.6"
      ],
      "summary": "Soiling-rate estimate and days until cleaning pays off.",
      "done": "Forecast error on simulated dust reported.",
      "owns": [
        "C11"
      ],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P4.1",
      "title": "Cleaning optimization",
      "track": "DEC",
      "deps": [
        "P3.4",
        "P3.7"
      ],
      "summary": "Cheapest cleaning day from lost EGP, cost, water and Open-Meteo dust-storm forecast; blocked on attack.",
      "done": "Beats fixed-interval cleaning on simulated dust; never cleans on attack.",
      "owns": [],
      "uses": [
        "C9",
        "C11"
      ]
    },
    {
      "id": "P4.2",
      "title": "Energy management",
      "track": "DEC",
      "deps": [
        "P3.4",
        "P3.7"
      ],
      "summary": "Battery and load model + scheduler; decisions on untrusted data rejected.",
      "done": "Schedules on trusted forecasts; forged-data decisions rejected (tests).",
      "owns": [],
      "uses": [
        "C9",
        "C11"
      ]
    },
    {
      "id": "P4.3",
      "title": "Federated learning",
      "track": "AI",
      "deps": [
        "P3.1",
        "P3.2"
      ],
      "summary": "Three simulated sites; Flower FedAvg on a small MLP.",
      "done": "Global model trains across 3 sites without sharing raw data.",
      "owns": [
        "C15"
      ],
      "uses": [
        "C7"
      ]
    },
    {
      "id": "P4.4",
      "title": "Federated security",
      "track": "SEC",
      "deps": [
        "P3.4",
        "P4.3"
      ],
      "summary": "Poisoned-site attack; median and trust-weighted aggregation.",
      "done": "Trust-weighted aggregation limits the poisoned site's effect.",
      "owns": [],
      "uses": [
        "C9",
        "C15"
      ]
    },
    {
      "id": "P4.5",
      "title": "Full dashboard",
      "track": "UI",
      "deps": [
        "P3.3",
        "P3.5",
        "P4.1",
        "P4.2"
      ],
      "summary": "Diagnosis with XAI and uncertainty, cleaning, energy, sites and security pages with approvals.",
      "done": "Every page works on live simulated data; approvals need login.",
      "owns": [],
      "uses": [
        "C8",
        "C9",
        "C10",
        "C12"
      ]
    },
    {
      "id": "P4.6",
      "title": "Assistant",
      "track": "UI",
      "deps": [
        "P3.3"
      ],
      "summary": "Offline default questions + Gemini free questions; read-only; numbers-only snapshot; prompt-injection defence.",
      "done": "Default questions work offline; answers cite the snapshot; injection test fails to change answers.",
      "owns": [
        "C13"
      ],
      "uses": [
        "C8",
        "C9",
        "C12"
      ]
    },
    {
      "id": "P4.7",
      "title": "Experiment runner",
      "track": "EXP",
      "deps": [
        "P3.2",
        "P3.6"
      ],
      "summary": "Runs systems A to E on every seeded config; joins labels only at evaluation.",
      "done": "One command runs any config and writes results with seed and commit.",
      "owns": [
        "C14"
      ],
      "uses": [
        "C5"
      ]
    },
    {
      "id": "P5.1",
      "title": "Fault experiments",
      "track": "EXP",
      "deps": [
        "P4.7"
      ],
      "summary": "Dust, shading, series resistance, sensor faults on A to E; F1, UNKNOWN rate, conformal coverage.",
      "done": "Tables in experiments/results/ reproduce from configs.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.2",
      "title": "Security experiments",
      "track": "EXP",
      "deps": [
        "P4.7"
      ],
      "summary": "Base, broker, clock-shift, DoS and command-injection attacks; detection and false-positive rates.",
      "done": "Tables reproduce; attack runs logged with supervisor.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.3",
      "title": "Forgery & response",
      "track": "EXP",
      "deps": [
        "P4.7"
      ],
      "summary": "Forgery miss rates (single/full key), time to isolation, response correctness.",
      "done": "Miss rates and time to isolation reported as tables.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.4",
      "title": "Decision experiments",
      "track": "EXP",
      "deps": [
        "P4.1",
        "P4.2"
      ],
      "summary": "Cleaning EGP and litres vs fixed schedule; energy decisions under attack.",
      "done": "Savings and rejected bad decisions reported.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.5",
      "title": "Federated experiments",
      "track": "EXP",
      "deps": [
        "P4.4"
      ],
      "summary": "Local vs FedAvg vs median vs trust-weighted, with and without poisoning.",
      "done": "F1 table for every method and condition.",
      "owns": [],
      "uses": [
        "C15"
      ]
    },
    {
      "id": "P5.6",
      "title": "Assistant evaluation",
      "track": "EXP",
      "deps": [
        "P4.5",
        "P4.6"
      ],
      "summary": "Answer accuracy against snapshots, prompt-injection results, demo polish.",
      "done": "Accuracy and injection results reported.",
      "owns": [],
      "uses": [
        "C13"
      ]
    },
    {
      "id": "P5.7",
      "title": "Report & demo",
      "track": "EXP",
      "deps": [
        "P5.1",
        "P5.2",
        "P5.3",
        "P5.4",
        "P5.5",
        "P5.6"
      ],
      "summary": "Final report, updated UML, limits section, demo from a clean checkout.",
      "done": "Report drafted; fresh clone runs the demo.",
      "owns": [],
      "uses": []
    },
    {
      "id": "P6.1",
      "title": "Safety review & wiring",
      "track": "HW",
      "deps": [
        "P5.1"
      ],
      "summary": "Instructor-reviewed wiring, real panel datasheets, INA226 range check.",
      "done": "Review recorded in docs/safety.md before first power-up.",
      "owns": [],
      "uses": []
    },
    {
      "id": "P6.2",
      "title": "Sensor & clock firmware",
      "track": "HW",
      "deps": [
        "P5.7",
        "P6.1"
      ],
      "summary": "ESP32-S3 INA226 / DS18B20 and NTP clock drivers behind the same interfaces.",
      "done": "Real readings flow with no pipeline change.",
      "owns": [],
      "uses": [
        "C3"
      ]
    },
    {
      "id": "P6.3",
      "title": "Secure firmware",
      "track": "HW",
      "deps": [
        "P5.2"
      ],
      "summary": "Signing, mTLS and a separate eFuse key per board.",
      "done": "Signed real messages verify; each board holds only its own key.",
      "owns": [],
      "uses": [
        "C1",
        "C2",
        "C16"
      ]
    },
    {
      "id": "P6.4",
      "title": "Twin calibration",
      "track": "HW",
      "deps": [
        "P5.1",
        "P6.2"
      ],
      "summary": "Calibrate the twin on clean real days with both panels.",
      "done": "Residual within a measured noise band on clean days.",
      "owns": [],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P6.5",
      "title": "Hardware attacks",
      "track": "HW",
      "deps": [
        "P5.2",
        "P5.3",
        "P6.3"
      ],
      "summary": "Rerun a subset of attacks on the isolated network.",
      "done": "Results compared with simulation.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P6.6",
      "title": "Real-data retune",
      "track": "HW",
      "deps": [
        "P5.3",
        "P6.4"
      ],
      "summary": "Retune trust thresholds and recalibrate the classifier on real data.",
      "done": "Before/after numbers reported.",
      "owns": [],
      "uses": [
        "C8",
        "C9"
      ]
    },
    {
      "id": "P6.7",
      "title": "Final demo",
      "track": "HW",
      "deps": [
        "P5.6",
        "P5.7"
      ],
      "summary": "Dashboard and assistant on real readings; hardware chapter of the report.",
      "done": "Live demo on hardware; report updated.",
      "owns": [],
      "uses": [
        "C12",
        "C13"
      ]
    }
  ],
  "contracts": [
    {
      "id": "C1",
      "name": "Message format v1",
      "owner": "P0.3 → P1.1",
      "file": "docs/message-spec.md",
      "status": "draft",
      "what": "Signed reading on the wire: fields, canonical string, HMAC, seq, timestamp, site_id."
    },
    {
      "id": "C2",
      "name": "KeyProvider (split keys)",
      "owner": "P1.2",
      "file": "src/trusttwin/common/",
      "status": "draft",
      "what": "One key per device identity; main and reference never share. eFuse in P6."
    },
    {
      "id": "C3",
      "name": "Sensor & Clock",
      "owner": "P0.7 → P1.2",
      "file": "src/trusttwin/common/",
      "status": "draft",
      "what": "Hardware-agnostic reads and time; swapped for ESP32 drivers in P6."
    },
    {
      "id": "C4",
      "name": "Reading store schema",
      "owner": "P0.7 → P1.5",
      "file": "docs/design/",
      "status": "draft",
      "what": "SQLite tables for readings, quarantine, diagnoses and decisions."
    },
    {
      "id": "C5",
      "name": "Labels format",
      "owner": "P0.5 → P1.3",
      "file": "labels/README.md",
      "status": "draft",
      "what": "Ground truth for faults and attacks. Read only at evaluation, never by the gateway."
    },
    {
      "id": "C6",
      "name": "Residual & evidence record",
      "owner": "P1.6 → P2.5",
      "file": "docs/design/",
      "status": "draft",
      "what": "Twin expected vs actual, reference agreement, V/I/P check, per time window."
    },
    {
      "id": "C7",
      "name": "Feature window",
      "owner": "P3.1",
      "file": "docs/design/",
      "status": "draft",
      "what": "Feature vector per window fed to the classifier and federated model."
    },
    {
      "id": "C8",
      "name": "Diagnosis result",
      "owner": "P3.2 → P3.3",
      "file": "docs/design/",
      "status": "draft",
      "what": "Cause, confidence, conformal set, top SHAP features, UNKNOWN allowed."
    },
    {
      "id": "C9",
      "name": "Trust state & gate",
      "owner": "P3.4",
      "file": "docs/design/",
      "status": "draft",
      "what": "Score 0–100, normal/suspect/isolated, and the gate every decision must pass."
    },
    {
      "id": "C10",
      "name": "Response & approval API",
      "owner": "P3.5",
      "file": "docs/design/",
      "status": "draft",
      "what": "Isolate, recover, and human-approved key rotation."
    },
    {
      "id": "C11",
      "name": "Soiling forecast",
      "owner": "P3.7",
      "file": "docs/design/",
      "status": "draft",
      "what": "Soiling rate and days until cleaning pays off."
    },
    {
      "id": "C12",
      "name": "REST API + auth",
      "owner": "P0.7 → P1.7 → P2.7",
      "file": "src/trusttwin/api/",
      "status": "draft",
      "what": "FastAPI endpoints and roles used by the React dashboard and the assistant."
    },
    {
      "id": "C13",
      "name": "Assistant snapshot",
      "owner": "P4.6",
      "file": "docs/design/",
      "status": "draft",
      "what": "Numbers-only state sent to Gemini; no free text from devices, no keys."
    },
    {
      "id": "C14",
      "name": "Experiment config",
      "owner": "P0.1 → P4.7",
      "file": "experiments/configs/_example.yaml",
      "status": "draft",
      "what": "Seed, system A–E, faults, attacks (with rate cap), duration."
    },
    {
      "id": "C15",
      "name": "Federated update",
      "owner": "P4.3",
      "file": "docs/design/",
      "status": "draft",
      "what": "Model weights + site_id + round; trust weight applied at aggregation."
    },
    {
      "id": "C16",
      "name": "Topics & ACL policy",
      "owner": "P0.3 → P2.1",
      "file": "broker/acl-policy.md",
      "status": "draft",
      "what": "Who may publish/subscribe where; no wildcard across both panels."
    }
  ]
};
