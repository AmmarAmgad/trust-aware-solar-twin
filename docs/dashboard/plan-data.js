// Team plan board: the single source of truth for docs/dashboard/index.html.
// Generated JSON. Change it through scripts/plan_board.py (CLI or `serve`), not by hand,
// so humans and agents follow the same rules. Dependencies change only via docs/decisions/.

window.PLAN = {
  "meta": {
    "project": "Trust-Aware Digital Twin for Solar Microgrids",
    "repo": "https://github.com/AmmarAmgad/trust-aware-solar-twin",
    "branch": "dev",
    "updated": "2026-12-31",
    "team": [
      "Ammar",
      "Megz",
      "Bondok",
      "Omar",
      "Asseel",
      "Tuqa",
      "Tasbih",
      "Mohamed"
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
      "name": "Foundations",
      "goal": "Agree what we build and how the parts talk, and set up the hardware-simulation baseline.",
      "chapter": "Introduction, requirements, design.",
      "gate": [
        {
          "text": "Design review: each P0 document reviewed by the owner of a task that uses it",
          "done": true
        },
        {
          "text": "Traceability table requirement → component → contract → experiment, with no gaps",
          "done": true
        },
        {
          "text": "The emulated node runs from a fresh clone and reproduces the P0.3 test vector",
          "done": true
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P0.md`, and every P0 handoff written",
          "done": true
        }
      ]
    },
    {
      "id": "P1",
      "name": "Walking skeleton",
      "goal": "One clean simulated day flows end to end through signed messages, from the Python devices and from the emulated ESP32s.",
      "chapter": "Implementation of the skeleton; the simulated hardware.",
      "gate": [
        {
          "text": "One command runs the clean day with the Python devices and with the emulated ESP32s (compressed day), and both reach the browser chart",
          "done": false
        },
        {
          "text": "Main and reference use separate key identities on both paths",
          "done": false
        },
        {
          "text": "A student who wrote no P1 code follows the README and gets the same result",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P1.md`, and every P1 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P2",
      "name": "Security & detection",
      "goal": "Reject bad messages, harden the network, simulate faults and detect drift, on the Python and the emulated devices.",
      "chapter": "Security design and the detection layer.",
      "gate": [
        {
          "text": "The P1 demo runs over mTLS with per-topic ACLs, and the ACL audit passes",
          "done": false
        },
        {
          "text": "Network, broker and device attacks are rejected and logged with the right cause; clean traffic passes (false rejections counted)",
          "done": false
        },
        {
          "text": "Four faults simulated with separate labels; CUSUM alarms on dust and stays silent on clean days",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P2.md`, and every P2 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P3",
      "name": "AI & trust",
      "goal": "Name the cause, know how sure we are, explain it, score trust and respond, and check it on data that went through the real firmware.",
      "chapter": "The AI and trust layer.",
      "gate": [
        {
          "text": "On held-out days (split by day) each diagnosis shows its cause, conformal set and SHAP evidence",
          "done": false
        },
        {
          "text": "The trust response isolates a forgery and recovers; key rotation waits for human approval",
          "done": false
        },
        {
          "text": "The soiling forecast runs on simulated dust and its error is reported",
          "done": false
        },
        {
          "text": "Diagnosis and trust are also scored on the HIL set, with any difference explained",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P3.md`, and every P3 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P4",
      "name": "Decisions, federated & dashboard",
      "goal": "Turn trusted diagnoses into decisions, learn across sites, and show everything, including the live hardware.",
      "chapter": "Decisions, federated learning, dashboard and assistant.",
      "gate": [
        {
          "text": "A simulated week of dust and attacks: cleaning and energy decisions are made only on trusted data",
          "done": false
        },
        {
          "text": "Three sites train, and a poisoned site is down-weighted",
          "done": false
        },
        {
          "text": "The full dashboard, the live hardware view and the read-only assistant run",
          "done": false
        },
        {
          "text": "The experiment runner runs every config, including the HIL configs",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P4.md`, and every P4 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P5",
      "name": "Experiments & software complete",
      "goal": "Prove each layer's value with reproducible numbers, finish the software prototype, and fix the hardware we will buy.",
      "chapter": "Experiments and results (including the HIL rows); limits. All earlier chapters updated with final numbers.",
      "gate": [
        {
          "text": "Every results table reproduces from a clean clone, including the HIL rows",
          "done": false
        },
        {
          "text": "The full demo runs from a fresh clone, run by someone who wrote no code",
          "done": false
        },
        {
          "text": "The final parts list and schematic are approved for purchase",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P5.md`, and every P5 handoff written",
          "done": false
        }
      ]
    },
    {
      "id": "P6",
      "name": "Real hardware & final delivery",
      "goal": "Swap the emulated boards for real ones without changing the pipeline, and deliver.",
      "note": "Parts are ordered at the start of P6. Before they arrive: P6.1 orders and runs the review, P6.4 tests provisioning in emulation, P6.7 prepares the comparison scripts, and P6.8 assembles the report. P6.2, P6.3, P6.5 and P6.6 need the parts.",
      "chapter": "Hardware and the final assembly.",
      "gate": [
        {
          "text": "Wiring reviewed and first power-up supervised by an instructor, before anything else",
          "done": false
        },
        {
          "text": "Two real boards with separate keys send signed readings to the same verifier",
          "done": false
        },
        {
          "text": "The twin is calibrated: the residual on clean real days is within a measured band",
          "done": false
        },
        {
          "text": "Sim vs real is reported; the dashboard and assistant run on real readings",
          "done": false
        },
        {
          "text": "Report chapter complete, gate record in `docs/gates/P6.md`, and every P6 handoff written",
          "done": false
        }
      ]
    }
  ],
  "tasks": [
    {
      "id": "P0.1",
      "title": "Write the requirements & evaluation plan",
      "track": "PLAT",
      "deps": [],
      "links": [],
      "summary": "Write the functional and non-functional requirements and the use cases (with a use-case diagram). List every experiment (systems A–E) and the metric each one reports.",
      "output": "SRS + use-case diagram in `docs/design/`; `docs/experiments.md` updated",
      "done": "Every feature in plan §2 has a requirement ID, and every requirement has a metric and an experiment.",
      "owns": [
        "C14"
      ],
      "uses": [],
      "issue": 6,
      "owner": "Ammar",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.1.md",
      "affects": [
        "P0.2",
        "P0.3",
        "P0.7",
        "P2.3",
        "P3.6",
        "P4.7",
        "P5.1",
        "P5.4"
      ]
    },
    {
      "id": "P0.2",
      "title": "Design the system architecture",
      "track": "PLAT",
      "deps": [],
      "links": [
        "P0.1"
      ],
      "summary": "Draw the component and deployment diagrams. Decide what runs where (gateway laptop, Python devices, emulated and real ESP32s, browser) and set the module boundaries in `src/` and `hardware/`.",
      "output": "`docs/architecture.md` + component and deployment diagrams",
      "done": "Every component in plan §2.1 appears with where it runs and what it talks to.",
      "owns": [],
      "uses": [],
      "issue": 7,
      "owner": "Tasbih",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.2.md",
      "affects": [
        "P0.1",
        "P0.3",
        "P0.4",
        "P0.7",
        "P0.8",
        "P1.4",
        "P1.5",
        "P1.6",
        "P2.2",
        "P2.5",
        "P2.6",
        "P3.1",
        "P3.4",
        "P4.3"
      ]
    },
    {
      "id": "P0.3",
      "title": "Draft message format v1 & MQTT topics",
      "track": "SEC",
      "deps": [],
      "links": [
        "P0.2"
      ],
      "summary": "Define the message fields (including `site_id`), canonical string, HMAC, sequence and timestamp rules, and the MQTT topics (C16). Hint: think about what a device restart does to the sequence number, and what a device clock that runs fast or slow does to the timestamp check; the design is yours. Draw the sequence diagram of one reading.",
      "output": "`docs/message-spec.md` + `broker/acl-policy.md` topics + sequence diagram",
      "done": "The spec has a test vector (key, message, expected HMAC) that a teammate recomputes with a script.",
      "owns": [
        "C1",
        "C16"
      ],
      "uses": [],
      "issue": 8,
      "owner": "Bondok",
      "handoff": "docs/handoff/P0/P0.3.md",
      "affects": [
        "P0.4",
        "P0.5",
        "P0.6",
        "P0.7",
        "P0.8",
        "P1.1",
        "P1.4",
        "P1.5",
        "P1.6",
        "P1.8",
        "P2.1",
        "P2.2",
        "P2.3",
        "P3.6",
        "P5.2",
        "C1",
        "C4",
        "C5",
        "C16"
      ],
      "status": "done"
    },
    {
      "id": "P0.4",
      "title": "Write the threat model",
      "track": "SEC",
      "deps": [],
      "links": [
        "P0.2",
        "P0.3"
      ],
      "summary": "List the assets and attackers. Write the attack catalogue (network, broker, forgery, device clock and reboot, API, prompt injection, federated poisoning) and the security requirement each attack leads to.",
      "output": "`docs/threat-model.md`",
      "done": "Every attack maps to a security requirement and an experiment.",
      "owns": [],
      "uses": [],
      "issue": 9,
      "owner": "Megz",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.4.md",
      "affects": [
        "P0.1",
        "P0.2",
        "P0.3",
        "P0.7",
        "P0.8",
        "P1.1",
        "P1.2",
        "P1.4",
        "P1.5",
        "P1.6",
        "P1.7",
        "P1.8",
        "P2.1",
        "P2.2",
        "P2.3",
        "P2.5",
        "P2.6",
        "P2.7",
        "P2.8",
        "P3.1",
        "P3.2",
        "P3.3",
        "P3.4",
        "P3.5",
        "P3.6",
        "P3.7",
        "P4.1",
        "P4.2",
        "P4.3",
        "P4.4",
        "P4.5",
        "P4.6",
        "P4.7",
        "P4.8",
        "P5.2",
        "P5.3",
        "P5.4",
        "P5.5",
        "P5.6",
        "P5.7",
        "P6.4",
        "P6.5",
        "C1",
        "C4",
        "C6",
        "C9",
        "C10",
        "C12",
        "C16"
      ]
    },
    {
      "id": "P0.5",
      "title": "Set up data downloads & the labels format",
      "track": "AI",
      "deps": [],
      "links": [],
      "summary": "Write scripts that download PVGIS hourly weather for Cairo, Aswan and Alexandria and the GPVS-Faults dataset. Define the labels file format (C5).",
      "output": "Download scripts in `scripts/`, `data/README.md`, `labels/README.md`",
      "done": "A teammate runs the scripts on a fresh laptop and gets the same files (checksums match).",
      "owns": [
        "C5"
      ],
      "uses": [],
      "type": "feat",
      "issue": 10,
      "owner": "Mohamed",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.5.md",
      "affects": [
        "P0.1",
        "P0.3",
        "P0.6",
        "P0.7",
        "P1.3",
        "P2.3",
        "P2.4",
        "P3.1",
        "P4.7"
      ]
    },
    {
      "id": "P0.6",
      "title": "Write the physics spec",
      "track": "PHY",
      "deps": [],
      "links": [],
      "summary": "Write down the panel parameters (placeholders until datasheets), the simulator and twin models, the Isc normalisation between panels, each fault model, and the battery, charge controller and load models.",
      "output": "`docs/design/physics.md`",
      "done": "Worked example of the 10 W ↔ 100 W Isc normalisation; every fault and every hardware part has its parameters.",
      "owns": [],
      "uses": [],
      "issue": 11,
      "owner": "Tuqa",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.6.md",
      "affects": [
        "P0.3",
        "P0.7",
        "P0.8",
        "P1.3",
        "P1.6",
        "P2.4",
        "P2.5",
        "P2.6",
        "P3.1",
        "P4.2",
        "P4.8",
        "P5.8",
        "C1",
        "C3",
        "C6",
        "C14"
      ]
    },
    {
      "id": "P0.7",
      "title": "Define the interfaces, database schema & API outline",
      "track": "PLAT",
      "deps": [],
      "links": [
        "P0.2",
        "P0.3"
      ],
      "summary": "Write the Sensor, Clock, KeyProvider and trust-gate signatures (C2, C3, C9) as code stubs. Design the SQLite schema (C4) and the REST endpoint list with roles (C12). Draw the class and state diagrams.",
      "output": "Stubs in `src/trusttwin/common/`, `docs/design/api.md`, class and state diagrams",
      "done": "The stubs import and the schema creates a database (tests).",
      "owns": [
        "C2",
        "C3",
        "C4",
        "C9",
        "C12"
      ],
      "uses": [],
      "type": "feat",
      "issue": 12,
      "owner": "Asseel",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.7.md",
      "affects": [
        "P0.3",
        "P0.4",
        "P0.5",
        "P0.6",
        "P1.2",
        "P1.3",
        "P1.5",
        "P1.7",
        "P2.5",
        "P2.7",
        "P3.1",
        "P3.2",
        "P3.3",
        "P3.4",
        "P3.5",
        "P4.1",
        "P4.2",
        "P4.3",
        "P4.6",
        "P4.7",
        "C5",
        "C10"
      ]
    },
    {
      "id": "P0.8",
      "title": "Build the hardware-simulation baseline",
      "track": "HW",
      "deps": [],
      "links": [
        "P0.3",
        "P0.6"
      ],
      "summary": "Set up `hardware/` so everyone can run our ESP32-S3 node firmware in simulation: the firmware (reads the panel sensors, signs each reading and publishes it in the P0.3 format), a live, visual simulation and a scriptable one. Start from Wokwi for VS Code and esp32sim, set up however you choose, or use other tools if the plan still holds (decision 0011). Write the setup steps and chosen versions in `hardware/README.md`, add a CI job that builds the firmware, and start parts list v0.",
      "output": "`hardware/` (firmware + simulator setup) + `hardware/README.md` + parts list v0",
      "done": "A teammate follows `hardware/README.md` on a fresh clone and gets signed readings from the emulated board, both live and from a script; the firmware's HMAC routine reproduces the P0.3 test vector; CI builds the firmware.",
      "owns": [],
      "uses": [
        "C1"
      ],
      "type": "feat",
      "issue": 20,
      "owner": "Omar",
      "status": "done",
      "handoff": "docs/handoff/P0/P0.8.md",
      "affects": [
        "P0.1",
        "P0.3",
        "P0.6",
        "P1.1",
        "P1.4",
        "P1.5",
        "P1.8",
        "P2.1",
        "P6.4",
        "C1",
        "C14"
      ]
    },
    {
      "id": "P1.1",
      "title": "Build the message signing library",
      "track": "SEC",
      "deps": [
        "P0.3"
      ],
      "links": [],
      "summary": "Implement message v1 encoding, decoding and HMAC signing (C1), tested against the P0.3 test vector.",
      "output": "Signing module in `src/trusttwin/common/` + tests",
      "done": "The P0.3 test vector passes; a wrong key, a flipped byte and a reordered field are each rejected (tests).",
      "owns": [
        "C1"
      ],
      "uses": [],
      "owner": "Asseel",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.1.md",
      "affects": [
        "P0.8",
        "P1.4",
        "P1.5",
        "P1.8",
        "P2.2",
        "P2.3",
        "C1"
      ]
    },
    {
      "id": "P1.2",
      "title": "Implement the key, clock & sensor interfaces",
      "track": "SEC",
      "deps": [
        "P0.4",
        "P0.7"
      ],
      "links": [],
      "summary": "Implement the KeyProvider that loads split dev keys from env vars (C2), and the Clock and Sensor implementations (C3).",
      "output": "KeyProvider, Clock and Sensor in `src/trusttwin/common/` + tests",
      "done": "Main and reference get different keys, and no key appears in logs or repr (tests).",
      "owns": [
        "C2",
        "C3"
      ],
      "uses": [],
      "owner": "Megz",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.2.md",
      "affects": [
        "P1.3",
        "P1.4",
        "P1.5",
        "P1.6",
        "P1.7",
        "P1.8",
        "P2.1",
        "P2.4",
        "P2.8",
        "P6.4",
        "C2",
        "C3"
      ]
    },
    {
      "id": "P1.3",
      "title": "Build the plant simulator (clean day)",
      "track": "PHY",
      "deps": [
        "P0.5",
        "P0.6"
      ],
      "links": [],
      "summary": "Simulate a clean day on PVGIS weather for the 100 W main and 10 W reference panels, with battery and load, from a fixed seed. Write labels to a separate file.",
      "output": "`src/trusttwin/simulator/` + tests",
      "done": "The same seed gives the same day byte for byte, and labels are in a separate file (tests).",
      "owns": [
        "C5"
      ],
      "uses": [
        "C3",
        "C14"
      ],
      "owner": "Mohamed",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.3.md",
      "affects": [
        "P0.6",
        "P1.1",
        "P1.2",
        "P1.4",
        "P1.6",
        "P1.8",
        "P2.3",
        "P2.4",
        "P2.5",
        "P3.1",
        "P3.8",
        "P4.2",
        "P4.7",
        "P4.8",
        "C5",
        "C14"
      ]
    },
    {
      "id": "P1.4",
      "title": "Build the Python virtual devices",
      "track": "PLAT",
      "deps": [
        "P0.2"
      ],
      "links": [
        "P1.1",
        "P1.2",
        "P1.3"
      ],
      "summary": "Build the main and reference devices in Python: each reads its sensor, signs the reading with its own key and publishes it.",
      "output": "`src/trusttwin/devices/` + tests",
      "done": "Both publish signed messages to a mocked broker (test).",
      "owns": [],
      "uses": [
        "C1",
        "C2",
        "C3",
        "C16"
      ],
      "owner": "Tuqa",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.4.md",
      "affects": [
        "P0.3",
        "P0.8",
        "P1.2",
        "P1.3",
        "P1.5",
        "P1.8",
        "P2.1",
        "P2.2",
        "P2.3",
        "C1",
        "C3",
        "C16"
      ]
    },
    {
      "id": "P1.5",
      "title": "Build the verifier & reading storage",
      "track": "SEC",
      "deps": [
        "P0.3",
        "P0.7"
      ],
      "links": [
        "P1.1"
      ],
      "summary": "Build the verifier with the basic reject cases, and store accepted readings in SQLite.",
      "output": "`src/trusttwin/gateway/` verifier + store + tests",
      "done": "One test per reject case; clean messages are stored.",
      "owns": [
        "C4"
      ],
      "uses": [
        "C1",
        "C2"
      ],
      "owner": "Tasbih",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.5.md",
      "affects": [
        "P0.7",
        "P1.1",
        "P1.2",
        "P1.4",
        "P1.6",
        "P1.7",
        "P1.8",
        "P2.1",
        "P2.2",
        "P3.6",
        "P5.2",
        "C1",
        "C2",
        "C4",
        "C16"
      ]
    },
    {
      "id": "P1.6",
      "title": "Build the digital twin",
      "track": "PHY",
      "deps": [
        "P0.6"
      ],
      "links": [
        "P1.3"
      ],
      "summary": "Build the pvlib twin of the main panel and write the residual record (C6) for each reading.",
      "output": "`src/trusttwin/gateway/` twin + tests",
      "done": "For a fixed hour, the twin matches a hand-computed pvlib value (test); at join time, the clean-day residual is within the noise band.",
      "owns": [
        "C6"
      ],
      "uses": [
        "C3"
      ],
      "owner": "Omar",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.6.md",
      "affects": [
        "P0.1",
        "P0.5",
        "P0.6",
        "P1.3",
        "P1.8",
        "P2.5",
        "P2.6",
        "P3.1",
        "P3.4",
        "P3.5",
        "P4.2",
        "P4.7",
        "P4.8",
        "P5.8",
        "P6.5",
        "C6",
        "C14"
      ]
    },
    {
      "id": "P1.7",
      "title": "Build the API & web page skeleton",
      "track": "UI",
      "deps": [
        "P0.7"
      ],
      "links": [
        "P1.5"
      ],
      "summary": "Build FastAPI read endpoints and a React + Vite + TypeScript page that charts the day, and add the Node setup and its CI job.",
      "output": "`src/trusttwin/api/`, `web/`",
      "done": "API tests pass on a fixture database; the page renders the day; the web build passes in CI.",
      "owns": [
        "C12"
      ],
      "uses": [
        "C4"
      ]
    },
    {
      "id": "P1.8",
      "title": "Drive the emulated ESP32s from the simulator",
      "track": "HW",
      "deps": [
        "P0.8"
      ],
      "links": [
        "P1.1",
        "P1.3",
        "P1.5"
      ],
      "summary": "Complete message v1 in the firmware (all fields and topics). Build a bridge that feeds the plant simulator's currents into the emulated INA226s and define how simulated time maps to device time, so a day runs compressed (contract C17). Run two emulated nodes that publish into the same verifier, and add a CI job that boots both briefly.",
      "output": "`hardware/bridge/`, firmware on message v1, `docs/design/hardware-bridge.md`",
      "done": "The emulated nodes' messages pass the P1.5 verifier; their readings match the simulator within the INA226 resolution (test); the CI boot check passes.",
      "owns": [
        "C17"
      ],
      "uses": [
        "C1",
        "C16"
      ],
      "owner": "Ammar",
      "status": "done",
      "handoff": "docs/handoff/P1/P1.8.md",
      "affects": [
        "P0.8",
        "P1.4",
        "P1.5",
        "P2.2",
        "P2.4",
        "P2.8",
        "P3.8",
        "P4.8",
        "P6.4",
        "P6.7",
        "C14",
        "C17"
      ]
    },
    {
      "id": "P2.1",
      "title": "Harden the broker (mTLS + ACL)",
      "track": "SEC",
      "deps": [
        "P0.4",
        "P1.4"
      ],
      "links": [],
      "summary": "Create a self-signed CA and one certificate per device. Turn on mutual TLS and a per-topic ACL (C16) in Mosquitto, connect the Python devices with their certificates, and write the ACL audit script.",
      "output": "`broker/` config, certificate script, ACL audit script",
      "done": "The audit passes, a client without a certificate is refused, and each Python device can publish only on its own topic.",
      "owns": [
        "C16"
      ],
      "uses": [
        "C2"
      ]
    },
    {
      "id": "P2.2",
      "title": "Complete the verifier & quarantine log",
      "track": "SEC",
      "deps": [
        "P1.1",
        "P1.5"
      ],
      "links": [],
      "summary": "Add every reject cause, a configurable timestamp window and the sequence rules from the spec to the verifier. Log every rejected message to the quarantine log with its cause.",
      "output": "Verifier + quarantine log in `src/trusttwin/gateway/` + tests",
      "done": "One test per cause, each logged as INTEGRITY_VIOLATION or COMM_FAULT; the timestamp window is tested at 5 s and 30 s.",
      "owns": [],
      "uses": [
        "C1",
        "C4"
      ],
      "owner": "Tasbih"
    },
    {
      "id": "P2.3",
      "title": "Build the attacker client & base attacks",
      "track": "SEC",
      "deps": [
        "P1.1",
        "P1.4"
      ],
      "links": [
        "P2.1"
      ],
      "summary": "Build the attacker client with a rate cap, kill switch and seeded, logged runs. Implement the no-credentials, tamper, replay, retained-message and wildcard attacks.",
      "output": "`src/trusttwin/attacker/` + attack configs",
      "done": "Rate-cap and kill-switch tests pass; each attack runs against the local broker only and is rejected.",
      "owns": [],
      "uses": [
        "C1",
        "C14",
        "C16"
      ]
    },
    {
      "id": "P2.4",
      "title": "Add fault injection to the simulator",
      "track": "PHY",
      "deps": [
        "P1.3"
      ],
      "links": [],
      "summary": "Add dust, shading, series-resistance and stuck/biased-sensor faults to the simulator, with their labels kept in the separate labels file.",
      "output": "Fault models in `src/trusttwin/simulator/` + tests",
      "done": "One test per fault shows the physical signal changes; the labels file lists it.",
      "owns": [],
      "uses": [
        "C5",
        "C14"
      ],
      "owner": "Tuqa"
    },
    {
      "id": "P2.5",
      "title": "Add the reference-panel & physics checks",
      "track": "PHY",
      "deps": [
        "P1.6"
      ],
      "links": [],
      "summary": "Compare the reference panel with the main panel through each panel's rated Isc, and add the V/I/P consistency check.",
      "output": "Reference check in `src/trusttwin/gateway/` + tests",
      "done": "The reference agrees with the twin on clean days, and a forged V/I mismatch is flagged (tests).",
      "owns": [
        "C6"
      ],
      "uses": []
    },
    {
      "id": "P2.6",
      "title": "Add CUSUM drift detection",
      "track": "PHY",
      "deps": [
        "P1.6"
      ],
      "links": [
        "P2.4"
      ],
      "summary": "Run CUSUM on the twin residual, with its parameters read from config.",
      "output": "CUSUM in `src/trusttwin/gateway/` + tests",
      "done": "Alarms on simulated dust and stays silent on clean days (tests).",
      "owns": [],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P2.7",
      "title": "Add the live dashboard & login",
      "track": "UI",
      "deps": [
        "P1.7"
      ],
      "links": [
        "P2.2"
      ],
      "summary": "Add live status, the residual chart and the quarantine log to the web page. Add login and roles to the API.",
      "output": "`src/trusttwin/api/` auth + `web/` live pages",
      "done": "Unauthenticated and wrong-role calls are refused (tests); the live view updates.",
      "owns": [
        "C12"
      ],
      "uses": [
        "C4"
      ],
      "owner": "Ammar"
    },
    {
      "id": "P2.8",
      "title": "Secure the emulated ESP32s & test device attacks",
      "track": "HW",
      "deps": [
        "P1.8"
      ],
      "links": [
        "P2.1",
        "P2.2",
        "P2.4",
        "P2.5",
        "P2.6"
      ],
      "summary": "Add mTLS with per-device certificates to the firmware and connect the emulated nodes to the P2.1 broker. Send the simulator's faults to the emulated sensors through the bridge. Add device-level scenarios in emulation: clock shift, reboot, unplugged sensor.",
      "output": "Firmware with TLS; device-scenario configs",
      "done": "The emulated nodes connect only with their own certificate; a dust fault fed through the bridge triggers P2.6 CUSUM; each device scenario is caught by the verifier or the physics check with the right cause.",
      "owns": [],
      "uses": [
        "C1",
        "C16",
        "C17"
      ]
    },
    {
      "id": "P3.1",
      "title": "Build the features & training dataset",
      "track": "AI",
      "deps": [
        "P0.5",
        "P2.2",
        "P2.4",
        "P2.5",
        "P2.6"
      ],
      "links": [],
      "summary": "Compute window features (C7) from the verifier, twin, reference and CUSUM outputs. Build the training data from simulated days and GPVS-Faults, split by day.",
      "output": "Feature pipeline + seeded config",
      "done": "The feature table reproduces from its config; no label appears in gateway code (test).",
      "owns": [
        "C7"
      ],
      "uses": [
        "C5",
        "C6",
        "C14"
      ]
    },
    {
      "id": "P3.2",
      "title": "Train the fault-cause classifier",
      "track": "AI",
      "deps": [
        "P2.4"
      ],
      "links": [
        "P3.1"
      ],
      "summary": "Train a Random Forest / XGBoost classifier with an UNKNOWN class, and an Isolation Forest baseline to compare against.",
      "output": "Saved model + training script in `experiments/`",
      "done": "F1 per cause on held-out days is reported next to the Isolation Forest baseline (even if AI adds nothing), and the model loads in the gateway.",
      "owns": [
        "C8"
      ],
      "uses": [
        "C7"
      ]
    },
    {
      "id": "P3.3",
      "title": "Add uncertainty (conformal) & explanations (SHAP)",
      "track": "AI",
      "deps": [
        "P2.5"
      ],
      "links": [
        "P3.2"
      ],
      "summary": "Wrap the classifier with conformal prediction (MAPIE, 90 % coverage) and compute SHAP values. Produce the evidence-card data for each diagnosis (C8).",
      "output": "Diagnosis module in `src/trusttwin/gateway/` + tests",
      "done": "Measured coverage is near 90 %; every diagnosis carries a set and its top SHAP features.",
      "owns": [
        "C8"
      ],
      "uses": [
        "C6",
        "C7"
      ]
    },
    {
      "id": "P3.4",
      "title": "Build the trust score & trust gate",
      "track": "SEC",
      "deps": [
        "P2.2",
        "P2.5"
      ],
      "links": [],
      "summary": "Combine crypto, residual and reference evidence into one trust score per node, with normal / suspect / isolated states. Build the trust gate every decision must pass (C9).",
      "output": "Trust score + gate in `src/trusttwin/gateway/` + tests",
      "done": "The score drops on forged data and stays high on dust (tests).",
      "owns": [
        "C9"
      ],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P3.5",
      "title": "Build the autonomous attack response",
      "track": "SEC",
      "deps": [
        "P2.1"
      ],
      "links": [
        "P3.4"
      ],
      "summary": "Act on the trust state: down-weight, isolate (block the topic), continue on twin estimates, and recover automatically. Key rotation waits for human approval (C10).",
      "output": "Response module in `src/trusttwin/gateway/` + tests",
      "done": "Isolation and recovery are tested; rotation waits for approval.",
      "owns": [
        "C10"
      ],
      "uses": [
        "C2",
        "C9",
        "C16"
      ]
    },
    {
      "id": "P3.6",
      "title": "Build the advanced attacks",
      "track": "SEC",
      "deps": [
        "P2.3"
      ],
      "links": [],
      "summary": "Implement valid-key forgery (single and full key), detector-aware drift, clock-shift replay, delay/burst, command injection and capped DoS, each as a seeded config.",
      "output": "Attack code + configs",
      "done": "Each runs from a seeded config against the local stack only, respects the rate cap and kill switch, and logs whether it was detected.",
      "owns": [],
      "uses": [
        "C2",
        "C14"
      ]
    },
    {
      "id": "P3.7",
      "title": "Build the soiling forecast",
      "track": "AI",
      "deps": [
        "P2.4",
        "P2.6"
      ],
      "links": [],
      "summary": "Estimate the soiling rate from the residual and CUSUM, and forecast how many days until cleaning pays off (C11).",
      "output": "Soiling forecast in `src/trusttwin/gateway/` + tests",
      "done": "The forecast error on simulated dust is reported.",
      "owns": [
        "C11"
      ],
      "uses": [
        "C6"
      ]
    },
    {
      "id": "P3.8",
      "title": "Build the hardware-in-the-loop test set",
      "track": "HW",
      "deps": [
        "P2.8"
      ],
      "links": [
        "P3.1",
        "P3.2",
        "P3.4"
      ],
      "summary": "Run the fault and attack scenarios through the emulated firmware (seeded, scripted runs on compressed days) to build a test set that has passed through the real sensor resolution and timing. Labels stay in a separate file.",
      "output": "HIL dataset + runner config",
      "done": "The HIL set reproduces from its config; P3.2 and P3.4 are scored on it, and the difference from pure-Python data is reported and explained.",
      "owns": [],
      "uses": [
        "C5",
        "C14",
        "C17"
      ]
    },
    {
      "id": "P4.1",
      "title": "Build the cleaning optimizer",
      "track": "DEC",
      "deps": [
        "P3.4",
        "P3.7"
      ],
      "links": [],
      "summary": "Pick the cheapest cleaning day from lost EGP, cleaning cost, water and the Open-Meteo dust-storm forecast. Never clean when the drop is an attack.",
      "output": "Cleaning optimizer in `src/trusttwin/gateway/` + tests",
      "done": "Compared with fixed-interval cleaning on simulated dust (EGP and litres), and never cleans when the drop is an attack (tests). Open-Meteo is mocked in tests.",
      "owns": [],
      "uses": [
        "C9",
        "C11"
      ]
    },
    {
      "id": "P4.2",
      "title": "Build the energy manager",
      "track": "DEC",
      "deps": [
        "P1.3",
        "P1.6",
        "P3.4"
      ],
      "links": [],
      "summary": "Model the battery and load, forecast PV output from the twin and the Open-Meteo forecast, and schedule energy use on trusted forecasts only. Reject any decision built on untrusted data.",
      "output": "Energy manager in `src/trusttwin/gateway/` + tests",
      "done": "Schedules on trusted data, and forged-data decisions are rejected (tests).",
      "owns": [],
      "uses": [
        "C9"
      ]
    },
    {
      "id": "P4.3",
      "title": "Train a federated model across 3 sites",
      "track": "AI",
      "deps": [
        "P3.1",
        "P3.2"
      ],
      "links": [],
      "summary": "Set up three simulated sites (one per city) and train a small MLP with Flower FedAvg without sharing raw data (C15).",
      "output": "`src/trusttwin/federated/` + tests",
      "done": "The global model trains across 3 sites without sharing raw data, and its F1 is reported next to each site's local-only model.",
      "owns": [
        "C15"
      ],
      "uses": [
        "C7"
      ]
    },
    {
      "id": "P4.4",
      "title": "Defend federated learning against poisoning",
      "track": "SEC",
      "deps": [
        "P3.4"
      ],
      "links": [
        "P4.3"
      ],
      "summary": "Add a poisoned site, then defend with median and trust-weighted aggregation.",
      "output": "Robust aggregation in `src/trusttwin/federated/` + tests",
      "done": "Trust-weighted aggregation gives the poisoned site a lower weight, and its effect on the global model is measured against plain FedAvg (test).",
      "owns": [],
      "uses": [
        "C9",
        "C15"
      ]
    },
    {
      "id": "P4.5",
      "title": "Build the full dashboard",
      "track": "UI",
      "deps": [
        "P2.7",
        "P3.3",
        "P3.5"
      ],
      "links": [
        "P4.1",
        "P4.2"
      ],
      "summary": "Build the diagnosis page (with XAI and uncertainty) and the cleaning, energy, sites and security pages, with approvals behind login.",
      "output": "`web/` pages + API endpoints",
      "done": "Every page works on live simulated data, and approvals need a login.",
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
      "title": "Build the read-only assistant",
      "track": "UI",
      "deps": [
        "P2.7",
        "P3.3",
        "P3.4"
      ],
      "links": [],
      "summary": "Answer default questions offline and free questions with Gemini from a numbers-only snapshot (C13). The assistant is read-only and defends against prompt injection.",
      "output": "Assistant in `src/trusttwin/api/` + chat panel in `web/`",
      "done": "Default questions work offline; answers cite the snapshot; an injection test fails to change the answers.",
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
      "title": "Build the experiment runner",
      "track": "EXP",
      "deps": [
        "P0.1",
        "P3.2",
        "P3.6",
        "P3.8"
      ],
      "links": [],
      "summary": "Build one command that runs systems A–E on any seeded config (C14), including hardware-in-the-loop configs, and joins labels only at evaluation.",
      "output": "Runner in `experiments/` + tests",
      "done": "One command runs any config and writes results with its seed and commit.",
      "owns": [
        "C14"
      ],
      "uses": [
        "C5"
      ],
      "type": "feat"
    },
    {
      "id": "P4.8",
      "title": "Build the live hardware view & choose power-side parts",
      "track": "HW",
      "deps": [
        "P2.8",
        "P3.8"
      ],
      "links": [
        "P4.2",
        "P4.5"
      ],
      "summary": "Build a dashboard page that shows the live circuit (both nodes, signed values, trust per message). Choose the power-side parts (battery, load, and the charging and protection they need), and check their sizing (capacity, charge current, daily energy balance) in the plant simulator and the energy manager.",
      "output": "Hardware page in `web/`; parts list v1",
      "done": "The page shows the emulated nodes live; the power-side parts in parts list v1 are justified by simulated numbers.",
      "owns": [],
      "uses": [
        "C9",
        "C12",
        "C17"
      ]
    },
    {
      "id": "P5.1",
      "title": "Run the fault experiments",
      "track": "EXP",
      "deps": [
        "P4.7"
      ],
      "links": [],
      "summary": "Run dust, shading, series-resistance and sensor-fault scenarios on systems A–E, in Python and through the emulated firmware. Report F1, the UNKNOWN rate and conformal coverage.",
      "output": "Results tables in `experiments/results/`",
      "done": "The tables reproduce from their configs and include the HIL rows.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.2",
      "title": "Run the security experiments",
      "track": "EXP",
      "deps": [
        "P4.7"
      ],
      "links": [],
      "summary": "Run the network, broker, device, clock-shift, DoS and command-injection attacks, in Python and through the emulated firmware. Report detection and false-positive rates.",
      "output": "Results tables in `experiments/results/`",
      "done": "The tables reproduce from their configs, include the HIL rows, and every attack run is logged.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.3",
      "title": "Run the forgery & response experiments",
      "track": "EXP",
      "deps": [
        "P3.5",
        "P4.7"
      ],
      "links": [],
      "summary": "Measure forgery miss rates (single and full key), time to isolation and whether each response was correct.",
      "output": "Results tables in `experiments/results/`",
      "done": "Miss rates and time to isolation are reported, and the tables reproduce from their configs.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.4",
      "title": "Run the decision experiments",
      "track": "EXP",
      "deps": [
        "P4.1",
        "P4.2",
        "P4.7"
      ],
      "links": [],
      "summary": "Compare cleaning cost (EGP and litres) against a fixed schedule, and count the bad energy decisions rejected under attack.",
      "output": "Results tables in `experiments/results/`",
      "done": "Savings and rejected bad decisions are reported, and the tables reproduce from their configs.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P5.5",
      "title": "Run the federated experiments",
      "track": "EXP",
      "deps": [
        "P4.3",
        "P4.4"
      ],
      "links": [],
      "summary": "Compare local, FedAvg, median and trust-weighted training, with and without a poisoned site.",
      "output": "Results table in `experiments/results/`",
      "done": "F1 is reported for every method and condition, and the table reproduces from its config.",
      "owns": [],
      "uses": [
        "C14",
        "C15"
      ]
    },
    {
      "id": "P5.6",
      "title": "Evaluate the assistant",
      "track": "EXP",
      "deps": [
        "P4.6"
      ],
      "links": [],
      "summary": "Score the assistant's answers against the snapshots and run the prompt-injection tests.",
      "output": "Results table in `experiments/results/`",
      "done": "Accuracy and injection results are reported, and they reproduce from the recorded snapshots and responses.",
      "owns": [],
      "uses": [
        "C13"
      ]
    },
    {
      "id": "P5.7",
      "title": "Package the demo & verify a clean clone",
      "track": "EXP",
      "deps": [
        "P4.5",
        "P4.6",
        "P4.7"
      ],
      "links": [
        "P5.1",
        "P5.2",
        "P5.3",
        "P5.4",
        "P5.5",
        "P5.6"
      ],
      "summary": "Write the one-command demo, the README run steps and the limits section, then have someone run it all from a fresh clone.",
      "output": "Demo script, README run steps, limits section",
      "done": "Someone who wrote no code runs the full demo from a fresh clone.",
      "owns": [],
      "uses": [],
      "type": "feat"
    },
    {
      "id": "P5.8",
      "title": "Finalize the hardware design for purchase",
      "track": "HW",
      "deps": [
        "P0.6",
        "P4.8"
      ],
      "links": [],
      "summary": "Write the final parts list, draw the KiCad schematic and wiring, and prepare the safety review pack.",
      "output": "Final parts list, KiCad schematic, `docs/safety.md` review pack",
      "done": "Each part is justified by a simulated number; the schematic matches the Wokwi diagram; the supervisor or instructor approves the purchase list.",
      "owns": [],
      "uses": [],
      "type": "docs"
    },
    {
      "id": "P6.1",
      "title": "Order the parts & pass the safety review",
      "track": "HW",
      "deps": [
        "P5.8"
      ],
      "links": [],
      "summary": "Order the approved parts list. Have an instructor review the wiring before the first power-up.",
      "output": "Order record, `docs/safety.md` signed off",
      "done": "The review is recorded in `docs/safety.md` before anything is powered.",
      "owns": [],
      "uses": [],
      "type": "docs"
    },
    {
      "id": "P6.2",
      "title": "Build & bring up the real main node",
      "track": "HW",
      "deps": [
        "P5.8"
      ],
      "links": [
        "P6.1"
      ],
      "summary": "Wire the 100 W chain, flash the same firmware used in simulation, and compare the real readings with the simulation.",
      "output": "Bring-up log in `hardware/`",
      "done": "Signed real readings from the main node pass the verifier, and its current and voltage agree with a multimeter within the INA226 tolerance.",
      "owns": [],
      "uses": []
    },
    {
      "id": "P6.3",
      "title": "Build & bring up the real reference node",
      "track": "HW",
      "deps": [
        "P5.8"
      ],
      "links": [
        "P6.1"
      ],
      "summary": "Wire the 10 W reference chain, flash the same firmware, and compare the real readings with the simulation.",
      "output": "Bring-up log in `hardware/`",
      "done": "Signed real readings from the reference node pass the verifier, and its current and voltage agree with a multimeter within the INA226 tolerance.",
      "owns": [],
      "uses": []
    },
    {
      "id": "P6.4",
      "title": "Provision per-board keys & certificates",
      "track": "SEC",
      "deps": [
        "P1.2",
        "P2.8"
      ],
      "links": [
        "P6.1"
      ],
      "summary": "Write the provisioning script and test it in emulation first. Then provision a separate key and certificate on each real board (eFuse/NVS, spare board first). Main and reference never share.",
      "output": "Provisioning script + doc in `hardware/`",
      "done": "Each board holds only its own key, and signed messages verify.",
      "owns": [],
      "uses": [
        "C2"
      ]
    },
    {
      "id": "P6.5",
      "title": "Calibrate the twin & retune on real data",
      "track": "PHY",
      "deps": [
        "P5.1",
        "P5.3"
      ],
      "links": [
        "P6.2",
        "P6.3"
      ],
      "summary": "Calibrate the twin on clean real days; retune trust thresholds and recalibrate the classifier.",
      "output": "Calibration config + before/after numbers",
      "done": "The residual on clean real days is within a measured band, and before/after numbers are reported.",
      "owns": [],
      "uses": [
        "C6",
        "C8",
        "C9"
      ]
    },
    {
      "id": "P6.6",
      "title": "Rerun attacks on the real hardware",
      "track": "SEC",
      "deps": [
        "P5.2"
      ],
      "links": [
        "P6.2",
        "P6.3",
        "P6.4"
      ],
      "summary": "Rerun a chosen subset of the attacks against the real boards on the isolated network.",
      "output": "Results table in `experiments/results/`",
      "done": "Results are compared with simulation, and every run is logged.",
      "owns": [],
      "uses": [
        "C14"
      ]
    },
    {
      "id": "P6.7",
      "title": "Compare the simulation with reality",
      "track": "EXP",
      "deps": [
        "P3.8",
        "P5.8"
      ],
      "links": [
        "P6.2",
        "P6.3"
      ],
      "summary": "Measure how well the virtual hardware predicted reality: readings, timing and faults (for example, covering the panel).",
      "output": "Comparison table + discussion",
      "done": "The differences are measured and explained in the report.",
      "owns": [],
      "uses": [
        "C17"
      ]
    },
    {
      "id": "P6.8",
      "title": "Assemble the final report & live demo",
      "track": "EXP",
      "deps": [
        "P5.1",
        "P5.2",
        "P5.3",
        "P5.4",
        "P5.5",
        "P5.6",
        "P5.7"
      ],
      "links": [
        "P6.5",
        "P6.6",
        "P6.7"
      ],
      "summary": "Assemble the chapters, write the hardware chapter, and prepare the final live demo on real readings.",
      "output": "Final report + demo",
      "done": "The live demo runs on hardware, and the report is submitted.",
      "owns": [],
      "uses": [
        "C12",
        "C13"
      ],
      "type": "docs"
    }
  ],
  "contracts": [
    {
      "id": "C1",
      "name": "Message format v1",
      "owner": "P0.3 → P1.1",
      "file": "docs/message-spec.md",
      "status": "draft",
      "what": "Signed reading on the wire: fields (incl. site_id), canonical string, HMAC, seq, timestamp rules. Python devices and ESP32 firmware both follow it."
    },
    {
      "id": "C2",
      "name": "KeyProvider (split keys)",
      "owner": "P0.7 → P1.2",
      "file": "src/trusttwin/common/",
      "status": "draft",
      "what": "One key per device identity; main and reference never share. Per-board provisioning in P6.4."
    },
    {
      "id": "C3",
      "name": "Sensor & Clock",
      "owner": "P0.7 → P1.2",
      "file": "src/trusttwin/common/",
      "status": "draft",
      "what": "Hardware-agnostic reads and time for the simulator, Python devices and gateway; no wall-clock calls."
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
      "what": "Feature vector per window fed to the classifier and the federated model."
    },
    {
      "id": "C8",
      "name": "Diagnosis result",
      "owner": "P3.2 → P3.3",
      "file": "docs/design/",
      "status": "draft",
      "what": "Cause, confidence, conformal set, top SHAP features; UNKNOWN allowed."
    },
    {
      "id": "C9",
      "name": "Trust state & gate",
      "owner": "P0.7 → P3.4",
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
      "what": "Seed, system A–E, faults, attacks (with rate cap), duration, Python or HIL run."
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
    },
    {
      "id": "C17",
      "name": "Hardware bridge feed",
      "owner": "P1.8",
      "file": "docs/design/",
      "status": "draft",
      "what": "How simulator values and simulated time reach the emulated sensors (INA226 feed, time scale), so the same scenario runs in Python and through the firmware."
    }
  ]
};
