// Content of the dashboard section "What we built" (docs/dashboard/index.html).
//
// Finished a task? Add its entry under "tasks": result (one line), did (2-4 short lines), proof (how we
// know it works) and files (what to read first, without the handoff). Take every fact from your handoff.
// If your task built a box that says "planned" files, put the real files in that box ("components").
// Titles, owners, status and dependencies come from plan-data.js: never copy them here.
// Everything after "window.BUILT =" is plain JSON (double quotes, no comments, no comma after the last item);
// tests/test_dashboard_built.py checks it.
//
// phases      before / after texts. A sentence written as {"text", "until"} disappears when that task is done.
// components  boxes: col 0-5 and row 0-2 place them. builtBy: tasks that build it, they decide its color.
//             alsoFrom: tasks that prepare or use it; they only highlight it.
// arrows      points are pixels in the 1116 x 536 diagram. needs: the task that makes the link itself work,
//             when having both ends is not enough.
// wholeSystem tasks that cover everything. A task in no box and not listed here is "not drawn".

window.BUILT = {
  "phases": {
    "P0": {
      "before": ["Only the project plan."],
      "after": ["An emulated ESP32 board signs a reading and publishes it to a local broker.", "The rest of the system is agreed on paper: requirements, threats, physics and interfaces."]
    },
    "P1": {
      "before": ["Signed readings from the emulated boards reached the broker, but nothing in the gateway checked them."],
      "after": [
        "Six Python devices sign and publish their own readings.",
        "The verifier accepts a message or quarantines it, and the twin compares the main panel with what the weather says it should give.",
        {"text": "So far these parts are joined only in tests and in one clean-day check script: the verifier does not listen to the broker yet.", "until": "P2.2"},
        {"text": "There is no web page yet.", "until": "P1.7"}
      ]
    },
    "P2": {
      "before": ["The verifier and the twin exist, but nothing yet spots a fault or a slow drift."]
    }
  },
  "zones": [
    {"name": "Site side: makes the readings", "x": 4, "y": 4, "w": 548, "h": 350, "color": "#ffb02e"},
    {"name": "Delivery", "x": 564, "y": 4, "w": 178, "h": 350, "color": "#4da3ff"},
    {"name": "Gateway laptop: check, store and serve", "x": 754, "y": 4, "w": 358, "h": 350, "color": "#3ddc84"},
    {"name": "Gateway laptop: understand and decide", "x": 4, "y": 366, "w": 928, "h": 166, "color": "#b07cff"},
    {"name": "Show", "x": 944, "y": 366, "w": 168, "h": 166, "color": "#ff6ec7"}
  ],
  "components": [
    {
      "id": "wx", "name": "Weather data", "col": 0, "row": 0,
      "builtBy": ["P0.5"], "alsoFrom": [],
      "what": "Real hourly weather for the three sites.",
      "gets": "The PVGIS download", "gives": "Sunlight, temperature and wind, to the simulator and the twin",
      "files": ["scripts/download_data.py", "data/README.md"],
      "icon": "M12 7a5 5 0 1 0 0 10a5 5 0 0 0 0-10M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"
    },
    {
      "id": "sim", "name": "Plant simulator", "col": 1, "row": 0,
      "builtBy": ["P1.3", "P2.4"], "alsoFrom": ["P0.6", "P1.8"],
      "what": "Stands in for the real panels until P6.",
      "gets": "Weather data", "gives": "What each sensor would read, every minute",
      "files": ["src/trusttwin/simulator/"],
      "icon": "M6 4h12l3 11H3zM12 4v11M4.5 9.5h15M12 15v5M8 20h8"
    },
    {
      "id": "dev", "name": "Python devices", "col": 2, "row": 0,
      "builtBy": ["P1.4"], "alsoFrom": ["P0.3", "P1.1", "P1.2"],
      "what": "A main and a reference device at each site, each with its own key.",
      "gets": "Sensor values from the simulator", "gives": "A signed message for each reading",
      "files": ["src/trusttwin/devices/"],
      "icon": "M7 7h10v10H7zM10 10h4v4h-4zM9 3v4M15 3v4M9 17v4M15 17v4M3 9h4M3 15h4M17 9h4M17 15h4"
    },
    {
      "id": "brk", "name": "Broker", "col": 3, "row": 0,
      "builtBy": ["P0.8", "P2.1"], "alsoFrom": ["P0.3", "P1.4", "P3.5"],
      "what": "The post office: every message goes through it. First used by the emulated boards in P0.8. On this laptop only until P2.1 secures it.",
      "gets": "Signed messages from the devices", "gives": "The same messages, for the gateway",
      "files": ["broker/mosquitto.conf", "broker/acl-policy.md"],
      "icon": "M12 10a2 2 0 1 0 0 4a2 2 0 0 0 0-4M8 8a6 6 0 0 0 0 8M16 8a6 6 0 0 1 0 8M5 5a10 10 0 0 0 0 14M19 5a10 10 0 0 1 0 14"
    },
    {
      "id": "ver", "name": "Verifier", "col": 4, "row": 0,
      "builtBy": ["P1.5", "P2.2"], "alsoFrom": ["P0.3", "P1.1", "P1.2"],
      "what": "Checks each message: shape, topic, device, signature, time and order.",
      "gets": "A signed message and its topic", "gives": "An accepted reading, or a rejection with its reason",
      "files": ["src/trusttwin/gateway/verifier.py", "src/trusttwin/gateway/config.py"],
      "icon": "M12 3l8 3v6c0 5-3.500 7.500-8 9c-4.500-1.500-8-4-8-9V6zM8.500 12l2.500 2.500l4.500-5"
    },
    {
      "id": "qua", "name": "Quarantine log", "col": 5, "row": 0,
      "builtBy": ["P1.5", "P2.2"], "alsoFrom": [],
      "what": "Keeps why each message was rejected, never the message itself.",
      "gets": "Rejections from the verifier", "gives": "A list of rejects with their reasons",
      "files": ["src/trusttwin/store/records.py"],
      "icon": "M4 4h16v5H4zM6 9v11h12V9M10 13l4 4M14 13l-4 4"
    },
    {
      "id": "esp", "name": "Emulated ESP32", "col": 2, "row": 1,
      "builtBy": ["P0.8", "P1.8", "P2.8"], "alsoFrom": ["P0.3", "P3.8", "P6.2", "P6.3", "P6.4", "P6.6", "P6.7"],
      "what": "The board firmware, running in an emulator. The same firmware goes on the real boards in P6.",
      "gets": "Emulated sensors at first, the simulator from P1.8", "gives": "The same kind of signed message as the Python devices",
      "files": ["hardware/firmware/node/", "hardware/bridge/", "hardware/README.md"],
      "icon": "M4 5h16v14H4zM8 5v4h8V5M8 13h3v3H8zM15 13h1M15 16h1"
    },
    {
      "id": "atk", "name": "Attacker client", "col": 3, "row": 1,
      "builtBy": ["P2.3", "P3.6"], "alsoFrom": ["P6.6"],
      "what": "Sends controlled attacks during an experiment.",
      "gets": "An experiment config", "gives": "Forged, replayed or altered messages",
      "files": [], "planned": "src/trusttwin/attacker/",
      "icon": "M12 3L2.500 20h19zM12 10v4M12 17v.1"
    },
    {
      "id": "sto", "name": "Reading store", "col": 4, "row": 1,
      "builtBy": ["P0.7", "P1.5"], "alsoFrom": [],
      "what": "The one database file. Only checked readings get in.",
      "gets": "Accepted readings", "gives": "Readings for the twin, the checks and the API",
      "files": ["src/trusttwin/store/", "docs/design/store.md"],
      "icon": "M4 6c0-4 16-4 16 0s-16 4-16 0M4 6v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0"
    },
    {
      "id": "api", "name": "API", "col": 5, "row": 1,
      "builtBy": ["P1.7", "P2.7", "P4.5"], "alsoFrom": ["P0.7"],
      "what": "The only door between the browser and the data.",
      "gets": "Readings and rejects from the store", "gives": "JSON for the web page",
      "files": ["docs/design/api.md"], "planned": "src/trusttwin/api/",
      "icon": "M8 6l-6 6l6 6M16 6l6 6l-6 6M14 4l-4 16"
    },
    {
      "id": "dec", "name": "Decisions", "col": 0, "row": 2,
      "builtBy": ["P4.1", "P4.2"], "alsoFrom": [],
      "what": "When to clean the panel and how to use the energy.",
      "gets": "Diagnoses that passed the trust gate", "gives": "Cleaning and energy decisions",
      "files": [], "planned": "src/trusttwin/gateway/",
      "icon": "M12 3l9 9l-9 9l-9-9zM9 12h6M12.500 9.500L15 12l-2.500 2.500"
    },
    {
      "id": "tru", "name": "Trust score & gate", "col": 1, "row": 2,
      "builtBy": ["P3.4"], "alsoFrom": ["P0.7", "P3.5", "P6.5"],
      "what": "Scores each device and blocks decisions on data we do not trust. P0.7 already fixed the three states and the gate; P3.4 builds the score.",
      "gets": "Evidence and the diagnosis", "gives": "Normal, suspect or isolated",
      "files": ["src/trusttwin/common/trust.py"], "planned": "the score, in src/trusttwin/gateway/",
      "icon": "M4 17a8 8 0 1 1 16 0M12 17l4-6M4 21h16"
    },
    {
      "id": "cls", "name": "Fault classifier", "col": 2, "row": 2,
      "builtBy": ["P3.1", "P3.2", "P3.3"], "alsoFrom": ["P6.5"],
      "what": "Names the cause, or says UNKNOWN.",
      "gets": "Evidence from the checks", "gives": "The cause, how sure we are and why",
      "files": [], "planned": "src/trusttwin/gateway/",
      "icon": "M10 3a7 7 0 1 0 0 14a7 7 0 0 0 0-14M15 15l6 6M7.500 10h5M10 7.500v5"
    },
    {
      "id": "chk", "name": "Drift & panel checks", "col": 3, "row": 2,
      "builtBy": ["P2.5", "P2.6"], "alsoFrom": ["P3.7"],
      "what": "Spots slow drift, and disagreement between the two panels.",
      "gets": "Twin differences and both panels' readings", "gives": "Evidence that something is wrong",
      "files": [], "planned": "src/trusttwin/gateway/",
      "icon": "M2 13h4l3-8l5 14l3-6h5"
    },
    {
      "id": "twn", "name": "Digital twin", "col": 4, "row": 2,
      "builtBy": ["P1.6"], "alsoFrom": ["P0.6", "P6.5"],
      "what": "A physics model of a healthy main panel. In P1 it runs as a batch command over stored readings.",
      "gets": "Stored readings and the weather", "gives": "Measured minus expected current (power, with an MPPT charge controller)",
      "files": ["src/trusttwin/gateway/twin.py", "docs/design/residual.md"],
      "icon": "M3 3h11v11H3zM10 14v7h11V10h-7"
    },
    {
      "id": "web", "name": "Web page", "col": 5, "row": 2,
      "builtBy": ["P1.7", "P2.7", "P4.5", "P4.8"], "alsoFrom": [],
      "what": "What people will see in the browser.",
      "gets": "JSON from the API", "gives": "Charts, status and evidence",
      "files": [], "planned": "web/",
      "icon": "M3 4h18v16H3zM3 8h18M7 16v-3M12 16v-5M17 16v-2"
    }
  ],
  "arrows": [
    {"id": "wx-sim", "from": "wx", "to": "sim", "label": "weather", "at": [177, 44], "points": [[115, 72], [240, 72]]},
    {"id": "sim-dev", "from": "sim", "to": "dev", "label": "sensor values", "at": [367, 44], "points": [[305, 72], [430, 72]]},
    {"id": "dev-brk", "from": "dev", "to": "brk", "label": "signed reading", "at": [557, 44], "points": [[495, 72], [620, 72]]},
    {"id": "brk-ver", "from": "brk", "to": "ver", "needs": "P2.2", "label": "delivers", "at": [747, 44], "points": [[685, 72], [810, 72]]},
    {"id": "ver-qua", "from": "ver", "to": "qua", "label": "rejected", "at": [937, 44], "points": [[875, 72], [1000, 72]]},
    {"id": "ver-sto", "from": "ver", "to": "sto", "label": "accepted", "at": [895, 170], "points": [[843, 142], [843, 215]]},
    {"id": "sto-twn", "from": "sto", "to": "twn", "label": "readings", "at": [895, 345], "points": [[843, 326], [843, 405]]},
    {"id": "sto-api", "from": "sto", "to": "api", "label": "readings", "at": [937, 218], "points": [[875, 246], [1000, 246]]},
    {"id": "api-web", "from": "api", "to": "web", "label": "JSON", "at": [1075, 345], "points": [[1033, 326], [1033, 405]]},
    {"id": "twn-chk", "from": "twn", "to": "chk", "label": "difference", "at": [748, 408], "points": [[811, 436], [686, 436]]},
    {"id": "chk-cls", "from": "chk", "to": "cls", "label": "evidence", "at": [558, 408], "points": [[621, 436], [496, 436]]},
    {"id": "cls-tru", "from": "cls", "to": "tru", "label": "diagnosis", "at": [368, 408], "points": [[431, 436], [306, 436]]},
    {"id": "tru-dec", "from": "tru", "to": "dec", "label": "if trusted", "at": [178, 408], "points": [[241, 436], [116, 436]]},
    {"id": "sim-esp", "from": "sim", "to": "esp", "needs": "P1.8", "label": "sensor values", "at": [350, 218], "points": [[273, 142], [273, 246], [430, 246]]},
    {"id": "esp-brk", "from": "esp", "to": "brk", "label": "signed reading", "at": [558, 165], "points": [[495, 246], [558, 246], [558, 90], [620, 90]]},
    {"id": "atk-brk", "from": "atk", "to": "brk", "label": "attacks", "at": [690, 170], "points": [[653, 215], [653, 142]]}
  ],
  "steps": [
    {"arrow": "wx-sim", "text": "Weather drives the simulator"},
    {"arrow": "sim-dev", "text": "The simulator gives each device its sensor values"},
    {"arrow": "dev-brk", "text": "The device signs the reading and publishes it"},
    {"arrow": "brk-ver", "text": "The broker passes the message to the verifier"},
    {"arrow": "ver-qua", "text": "Rejected: the reason is saved in quarantine"},
    {"arrow": "ver-sto", "text": "Accepted: saved in the reading store"},
    {"arrow": "sto-twn", "text": "The twin compares it with what it expected"},
    {"arrow": "sto-api", "text": "The API reads the store"},
    {"arrow": "api-web", "text": "The web page shows it"}
  ],
  "wholeSystem": ["P0.1", "P0.2", "P0.4", "P5.1", "P5.2", "P5.3", "P5.4", "P5.7", "P6.8"],
  "tasks": {
    "P0.1": {
      "result": "123 numbered requirements, 26 planned experiments and one format for every experiment config.",
      "did": ["Wrote the requirements, each with an ID and a way to check it: 96 at first, 123 after the P0 review.", "Planned 26 experiments and defined 39 metrics.", "Fixed one config format that every experiment uses."],
      "proof": "A test in CI checks that every requirement has a metric and an experiment.",
      "files": ["docs/design/srs.md", "docs/experiments.md"]
    },
    "P0.2": {
      "result": "27 components placed: what runs where, who talks to whom, and which side is trusted.",
      "did": ["Placed 27 components: where each runs, what it talks to and how.", "Drew the component, deployment and data flow diagrams.", "Set the import rules, so the gateway can never see the true answers it is tested against."],
      "proof": "Tests fail if a part of the plan has no component, or if a package breaks a tested import rule.",
      "files": ["docs/architecture.md"]
    },
    "P0.3": {
      "result": "The exact shape of a signed reading, and the broker topic each device may use.",
      "did": ["Fixed the fields of a signed reading and their exact order.", "Set the rules for signatures, sequence numbers and time.", "Gave each device its own topic on the broker."],
      "proof": "Three example messages with known signatures, one of them with missing values. Python and the firmware both reproduce them.",
      "files": ["docs/message-spec.md", "broker/acl-policy.md"]
    },
    "P0.4": {
      "result": "97 possible attacks and the 78 security requirements that answer them.",
      "did": ["Listed what we protect, 12 kinds of attacker and 11 ways in.", "Described the attacks and scored their risk: 96 at first, 97 after the P0 review.", "Turned them into 78 security requirements, each given to a task."],
      "proof": "A test checks that every attack has a requirement and an experiment.",
      "files": ["docs/threat-model.md"]
    },
    "P0.5": {
      "result": "Five years of hourly weather for Cairo, Aswan and Alexandria, checked by checksum.",
      "did": ["Wrote the script that downloads the weather and a public dataset of solar faults.", "Pinned the checksum of all 21 files.", "Defined the labels file, kept apart from the readings."],
      "proof": "A teammate downloaded the data on another laptop and every checksum matched.",
      "files": ["scripts/download_data.py", "data/README.md", "labels/README.md"]
    },
    "P0.6": {
      "result": "One physics reference for the panels, battery and sensors, with a worked example.",
      "did": ["Wrote the panel, battery, charge controller and sensor models.", "Defined how to compare the 10 W panel with the 100 W one.", "Described each fault: dust, shade, added resistance and sensor errors."],
      "proof": "The document's worked example is recomputed by the code printed next to it. The part values are placeholders until the real parts are chosen.",
      "files": ["docs/design/physics.md"]
    },
    "P0.7": {
      "result": "The shared interfaces, the database tables and an outline of 28 API endpoints.",
      "did": ["Defined the shared interfaces for keys, clocks and sensors, and the trust states and gate.", "Designed the database tables and the rules that protect them.", "Outlined the API endpoints and who may use each one: 27 at first, 28 after the P0 review."],
      "proof": "122 new tests, among them the trust gate, the database rules and the endpoint list.",
      "files": ["docs/design/interfaces.md", "docs/design/store.md", "docs/design/api.md"]
    },
    "P0.8": {
      "result": "One ESP32 firmware for every node, signing readings inside two emulators.",
      "did": ["Wrote one ESP32 firmware for every node.", "Made it read the sensors, sign the reading and publish it.", "Got it running in two emulators, one live and one scripted."],
      "proof": "A scripted run verified 6 of 6 readings, and 0 of 6 with the wrong key.",
      "files": ["hardware/README.md", "hardware/firmware/node/"]
    },
    "P1.1": {
      "result": "Python signs and checks messages byte for byte like the firmware does.",
      "did": ["Built the code that turns a reading into a signed message.", "Built the code that reads a message back and checks its signature.", "Made it round numbers exactly as the firmware does."],
      "proof": "Flipping any single byte of a real message gets it rejected. Messages recorded from the emulated boards are accepted.",
      "files": ["src/trusttwin/common/message.py"]
    },
    "P1.2": {
      "result": "Each device loads its own key, and simulated time and sensors work.",
      "did": ["Built the key loader: each device gets its own key from the environment.", "Built the simulated clock and the simulated sensor.", "Added a CI check that refuses files with a filled-in device key, Gemini key or private key."],
      "proof": "In a test, 288 of 288 messages were accepted. With the two panels' keys swapped, all were rejected.",
      "files": ["src/trusttwin/common/env_keys.py", "src/trusttwin/common/clocks.py", "src/trusttwin/common/sim_sensor.py", "scripts/check_secrets.py"]
    },
    "P1.3": {
      "result": "A full simulated day for three sites from real weather, the same every run.",
      "did": ["Simulated a full day for three sites from real weather.", "Modelled both panels, the battery, the charge controller and the load.", "Kept the true answers in separate files."],
      "proof": "The same seed gives identical files, and the energy adds up at every step.",
      "files": ["src/trusttwin/simulator/"]
    },
    "P1.4": {
      "result": "Six devices, main and reference at each site, that sign and publish readings.",
      "did": ["Built six devices: main and reference at three sites.", "Gave each its own key, sensor, connection and topic.", "Made them hold up to 60 readings while the link is down and send them after."],
      "proof": "The real verifier accepts every message from all six devices in the tests. CI also publishes to a real Mosquitto broker.",
      "files": ["src/trusttwin/devices/"]
    },
    "P1.5": {
      "result": "Good readings are stored. Bad ones go to quarantine with the reason.",
      "did": ["Built the verifier: it checks shape, topic, device, signature, time and order.", "Stored the accepted readings in the database.", "Logged each rejection with its reason, without keeping the message itself.", "Made it remember each device's last message after a restart."],
      "proof": "One test for each of the eight reasons it rejects a message. Removing any check makes the tests fail.",
      "files": ["src/trusttwin/gateway/verifier.py", "src/trusttwin/store/records.py"]
    },
    "P1.6": {
      "result": "Predicts what the main panel should give and records the difference.",
      "did": ["Built a model that predicts the main panel from the weather alone.", "Recorded measured minus expected for each accepted main-panel reading.", "Marked steps that cannot be compared, such as night, with the reason."],
      "proof": "On the clean day, at least 95% of compared steps are within 5% of the rated current at every site (checked in CI on real weather). The table with the exact numbers is still to be added.",
      "files": ["src/trusttwin/gateway/twin.py", "docs/design/residual.md"]
    },
    "P1.8": {
      "result": "The real board firmware lives through a simulated day, and the verifier accepts its readings.",
      "did": ["Fed the simulator's voltage, current and temperature into two emulated boards.", "Made simulated time pass up to 300 times faster, so a day takes about 5 minutes.", "Made the firmware keep up to 60 readings while the link is down and send them after.", "Compared every stored reading with the simulator."],
      "proof": "Over a whole day, every compared reading matched the simulator within the sensor's resolution and none was rejected. After a 20 second link cut, the kept readings arrived late but complete.",
      "files": ["hardware/bridge/bridge.py", "docs/design/hardware-bridge.md"]
    }
  }
};
