# Broker

Mosquitto on the gateway laptop.

| Task | What |
|---|---|
| P1.4 | Plain local broker used by the virtual devices (mocked in unit tests) |
| P1.8 | The emulated ESP32 nodes publish to the same local broker (Wokwi reaches it as `host.wokwi.internal`, esp32sim as `10.0.2.2`) |
| P2.1 | Self-signed CA, one certificate per device, mutual TLS, per-topic ACLs; the reference panel gets its own certificate and topic scope; ACL audit script that checks live permissions against `acl-policy.md` |
| P2.8 | The emulated ESP32 nodes connect over mutual TLS with their own certificates |
| P3.5 | Autonomous response isolates a device by blocking its topic |
| P5.2 | Broker behaviour under capped DoS and the broker attacks (experiments 9, 11) |

Files:
- `mosquitto.conf`: the broker config (starts with a plain local listener).
- `acl-policy.md`: the **written** policy (contract C16). The ACL file and the audit script must match it.
- `certs/`: generated certificates. **Never committed** (see `.gitignore` and `SECURITY.md`).

Run locally (after installing Mosquitto):

```bash
mosquitto -c broker/mosquitto.conf -v
```
