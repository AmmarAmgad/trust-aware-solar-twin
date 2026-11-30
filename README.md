# Trust-Aware Digital Twin for Solar Microgrids

> A low-cost, trust-aware digital twin for small solar systems that tells dust, shading, electrical and sensor
> faults apart from cyberattacks. It checks each reading against cryptography, physics and an independent
> reference panel, and turns only trusted diagnoses into cleaning decisions priced in EGP.

Graduation project · 7 students · software-first: the whole system runs in simulation, then real hardware
(ESP32-S3, INA226, a 100 W main panel and a 10 W reference panel) replaces the simulated parts in Stage 5.

The plan of record is [`docs/plan.md`](docs/plan.md).

## Status

| Stage | Goal | Deadline | Gate |
|---|---|---|---|
| 1 | Contracts and walking skeleton | 12 Dec 2026 | ⬜ Not passed |
| 2 | Detection layers | 30 Dec 2026 | ⬜ Not passed |
| 3 | AI and trust | 20 Jan 2027 | ⬜ Not passed |
| 4 | Experiments and report (finished software prototype) | 6 Feb 2027 | ⬜ Not passed |
| 5 | Hardware integration | ~6 Mar 2027 (estimate) | ⬜ Not passed |
| 6 | Optional extras | if time allows | — |

Gate criteria and evidence: [`docs/gates.md`](docs/gates.md). Who holds which seat: [`docs/seats-and-rotation.md`](docs/seats-and-rotation.md).

## Architecture at a glance

```
 plant simulator ──► virtual devices ──► MQTT broker ──► gateway ──────────────► dashboard
 (100 W + 10 W,      (main + reference,   (Mosquitto,     (Verifier + quarantine,  (status, evidence,
  weather, faults;    each with its own    TLS, per-topic  digital twin, CUSUM,     cause + confidence,
  labels kept apart)  key, signed msgs)    ACLs)           AI diagnosis, trust)     EGP + litres saved)
                                              ▲
                     attacker client ─────────┘   experiment runner (systems A–E, 12 experiments)
```

Details: [`docs/architecture.md`](docs/architecture.md).

## Quickstart

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv installs the right Python
version on its own.

```bash
git clone https://github.com/AmmarAmgad/trust-aware-solar-twin.git
cd trust-aware-solar-twin
uv sync                     # creates .venv with every dependency, pinned by uv.lock
git config core.hooksPath .githooks   # once: blocks direct pushes to main, runs ruff before push
uv run pytest               # run the tests
uv run ruff check .         # lint
uv run streamlit run src/trusttwin/dashboard/app.py   # dashboard placeholder
```

Adding a dependency: `uv add <package>` (or `uv add --dev <package>` for tools), then commit both
`pyproject.toml` and `uv.lock`.

## Repository layout

```
src/trusttwin/
  common/       shared contracts: message format, signing, KeyProvider, Sensor and Clock interfaces
  simulator/    plant simulator: panels, weather, battery, load, injected faults
  devices/      virtual ESP32 devices (main panel + reference panel)
  gateway/      Verifier, quarantine log, digital twin, CUSUM, AI diagnosis, trust score
  dashboard/    Streamlit dashboard
  attacker/     attacker client (isolated network only, see SECURITY.md)
broker/         Mosquitto config and the written ACL policy
experiments/    seeded configs and the scripts that produce every reported number
data/           datasets (downloaded, never committed)
labels/         ground-truth labels — never read by detectors
tests/          pytest suite, run by CI on every pull request
docs/           plan, architecture, specs, gates, handovers, decisions, meetings
```

## How we work

- One branch per feature, merged by a pull request reviewed by **one other student**, ideally from the
  other field. See [`CONTRIBUTING.md`](CONTRIBUTING.md).
- Labels never sit in files a detector reads. Every experiment has a fixed seed and a saved config.
- Attacks run only on an isolated network with a rate cap, a kill switch and a supervising student. See
  [`SECURITY.md`](SECURITY.md).
- No real key, certificate or `.env` file is ever committed.

## Team

Repo and documentation: Ammar ([@AmmarAmgad](https://github.com/AmmarAmgad)).
Team members and seat assignments: [`docs/seats-and-rotation.md`](docs/seats-and-rotation.md).

## License

No license yet: all rights reserved by the project team until one is chosen.
