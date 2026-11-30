# Broker

Mosquitto on a team laptop.

| Stage | What | Seat |
|---|---|---|
| 1 | Plain broker, publisher + subscriber test | 3 |
| 2 | TLS with a self-signed CA, one certificate per virtual device, per-topic ACLs; the reference panel gets its own certificate and topic scope; ACL audit script that checks live permissions against `acl-policy.md` | 3 |
| 3 | Mutual TLS tested against the no-credentials attacker | 3 |
| 4 | Broker behaviour under capped DoS | 3 |

Files:
- `mosquitto.conf`: the broker config (Stage 1 starts with a plain local listener).
- `acl-policy.md`: the **written** policy. The ACL file and the audit script must match it.
- `certs/`: generated certificates. **Never committed** (see `.gitignore` and `SECURITY.md`).

Run locally (after installing Mosquitto):

```bash
mosquitto -c broker/mosquitto.conf -v
```
