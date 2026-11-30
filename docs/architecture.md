# Architecture

Living document. Update it in the same PR as any change to a component boundary or interface.

## Components

```
            ┌──────────────────────┐
            │   Plant simulator    │  100 W main + 10 W reference, weather, battery, load, faults
            │  (labels → labels/)  │
            └─────────┬────────────┘
                      │ simulated sensor values (via Sensor + Clock interfaces)
        ┌─────────────┴──────────────┐
        ▼                            ▼
┌───────────────┐            ┌────────────────────┐
│ device-main   │            │ device-reference   │   virtual ESP32s: sign (own KeyProvider each),
│ key: main     │            │ key: reference     │   sequence number, timestamp, buffer, resend
└──────┬────────┘            └─────────┬──────────┘
       │ MQTT (TLS from Stage 2)       │
       ▼                               ▼
┌──────────────────────────────────────────────┐        ┌──────────────────┐
│            Mosquitto broker                  │◄───────│ attacker client  │ isolated network,
│   per-device certificates, per-topic ACLs    │        │ rate cap, kill   │ seeded configs
└──────────────────────┬───────────────────────┘        │ switch           │
                       ▼                                └──────────────────┘
┌──────────────────────────────────────────────┐
│ Gateway                                      │
│  Verifier ─► quarantine log (rejects)        │
│     │ accepted                               │
│     ▼                                        │
│  digital twin (pvlib) ─► residual ─► CUSUM   │
│  reference-panel channel (Isc-normalised)    │
│  AI diagnosis (IF, RF/XGBoost + UNKNOWN)     │
│  trust score: normal / suspect / isolated    │
│  cleaning decision (EGP, litres, dust storm) │
└──────────────────────┬───────────────────────┘
                       ▼  SQLite
               ┌───────────────┐
               │  Dashboard    │  Streamlit
               └───────────────┘

experiment runner: drives simulator + attacker with seeded configs, joins labels only at evaluation time
```

## Code map

| Component | Package | Stage 1 owner |
|---|---|---|
| Shared contracts (message format, signing, KeyProvider, Sensor, Clock) | `trusttwin.common` | Seats 1, 7, 3 |
| Plant simulator | `trusttwin.simulator` | Seat 4 |
| Virtual devices | `trusttwin.devices` | Seat 3 |
| Broker config | `broker/` | Seat 3 |
| Verifier, twin, CUSUM, diagnosis, trust | `trusttwin.gateway` | Seats 2, 1, 5 |
| Dashboard | `trusttwin.dashboard` | Seat 6 |
| Attacker client | `trusttwin.attacker` | Seat 4 |
| Experiment runner and configs | `experiments/` | Seat 6 (Stage 3) |

## Interfaces that must not leak hardware details

- **KeyProvider**: one instance per device identity. Dev key in software, ESP32-S3 eFuse HMAC in Stage 5.
- **Sensor**: simulated values now, INA226 / BH1750 drivers in Stage 5.
- **Clock**: simulated or system clock now, NTP-synced ESP32 clock in Stage 5.

## Hard rules

- The gateway never reads `labels/`.
- Main and reference devices never share a key, certificate or topic scope.
- Every message uses message format v1 once it is frozen (Stage 2).
