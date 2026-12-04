# Architecture

Living document. Update it in the same PR as any change to a component boundary or interface. Task P0.2 turns
this into component and deployment diagrams in `docs/design/`; the contracts (C1–C16) are listed in
[`plan-tasks.md`](plan-tasks.md#cross-track-contracts).

## Components

```
   PVGIS weather (Cairo · Aswan · Alexandria = 3 sites)
            │
            ▼
┌───────────────────────┐   labels ──► labels/ (never read by the gateway)
│    Plant simulator    │   100 W main + 10 W reference per site, battery, load, injected faults
└──────────┬────────────┘
           │ Sensor + Clock interfaces (C3)
   ┌───────┴────────┐
   ▼                ▼
┌──────────────┐ ┌────────────────────┐
│ device-main  │ │ device-reference   │   own identity, KeyProvider (C2), certificate, topic scope;
└──────┬───────┘ └─────────┬──────────┘   signed message v1 with site_id (C1)
       │ MQTT over mutual TLS          │
       ▼                               ▼
┌───────────────────────────────────────────┐      ┌──────────────────┐
│ Mosquitto broker: per-topic ACLs (C16)    │◄─────│ attacker client  │ localhost only, rate cap,
└────────────────────┬──────────────────────┘      │ kill switch      │ seeded configs (C14)
                     ▼                              └──────────────────┘
┌───────────────────────────────────────────────────────────────────────┐
│ Gateway (src/trusttwin/gateway)                                        │
│  Verifier ─► quarantine log (rejects with cause)                       │
│     │ accepted ─► reading store, SQLite (C4)                           │
│     ▼                                                                  │
│  digital twin (pvlib) ─► residual ─► CUSUM          (C6)               │
│  reference witness: Isc-normalised + V/I/P check   (C6)               │
│  features per window (C7) ─► classifier + UNKNOWN, conformal set,      │
│                             SHAP (C8)                                  │
│  trust score + gate (C9) ─► autonomous response: down-weight, isolate, │
│                             twin estimates, recover; key rotation      │
│                             needs approval (C10)                       │
│  soiling forecast (C11) ─► decisions: cleaning (EGP, litres,           │
│                             Open-Meteo dust storm) + energy scheduler  │
└──────────────────────────┬────────────────────────────────────────────┘
                           ▼
┌──────────────────────────────┐   ┌────────────────────────────────┐
│ API: FastAPI, auth + roles   │──►│ web/: React + Vite + TS        │
│ src/trusttwin/api (C12)      │   │ status, evidence, XAI, sites,  │
│                              │   │ cleaning, energy, approvals    │
│ assistant: numbers-only      │◄──│ assistant chat panel           │
│ snapshot (C13) ─► Gemini     │   └────────────────────────────────┘
└──────────────────────────────┘

Federated learning: one client per site trains on its own feature windows; Flower FedAvg server with median and
trust-weighted aggregation (C15). Raw data never leaves a site.

Experiment runner (experiments/): drives simulator + attacker from seeded configs, runs systems A–E, joins labels
only at evaluation time.
```

## Code map

| Component | Package / folder | First built in |
|---|---|---|
| Shared contracts: message format, signing, KeyProvider, Sensor, Clock | `trusttwin.common` | P1.1, P1.2 |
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
| ESP32-S3 firmware | `firmware/` | P6.2, P6.3 |

Packages that do not exist yet are created by the task that first builds them.

## Interfaces that must not leak hardware details

- **KeyProvider (C2):** one instance per device identity. Development key from an environment variable now, ESP32-S3
  eFuse HMAC in P6.
- **Sensor (C3):** simulated values now, INA226 and DS18B20 drivers in P6.
- **Clock (C3):** simulated or system clock now, NTP-synced ESP32 clock in P6.

## Hard rules

- The gateway never reads `labels/`.
- Main and reference devices never share a key, certificate or topic scope.
- Every message uses message format v1 once it is frozen.
- Only trusted diagnoses become decisions; the assistant is read-only and never sees keys.
- API keys (Gemini) stay on the server; the browser never receives them.
