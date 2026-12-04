---
applyTo: "src/trusttwin/attacker/**,broker/**"
---

# Attacker client and broker: path-specific rules

Narrows `AGENTS.md` hard rules 2, 3 and 6, and [`SECURITY.md`](../../SECURITY.md).

## Attacker

- **Target:** `localhost` or an explicitly configured isolated broker only. No default host other than
  `localhost`, and never a public broker. Refuse to start if the target isn't on the allow list in the config.
- **Rate cap:** every attack has a hard messages-per-second cap from config, enforced in code (not just a sleep
  that a config can set to zero).
- **Kill switch:** a stop that works mid-run (Ctrl+C plus a stop file or flag) and a maximum run duration.
- **Seeded and logged:** each run takes a seeded config and writes a run log (config, seed, start/stop, messages
  sent) to `experiments/runs/`.
- Agents do not run attacker code unless the user explicitly asks, and then only against the local broker.
- Forgery scenarios that use a valid key take the key through KeyProvider like a compromised device would;
  single-key (main only) and full-key compromise are separate configs.

## Broker

- Mosquitto listens on localhost only until mutual TLS lands in P2.1.
- Per-topic ACLs follow the written policy in `broker/acl-policy.md`; a change to one changes the other in the
  same PR. The ACL audit script checks live ACLs against the policy.
- The reference panel has its own certificate and topic scope; no wildcard grant covers both panels.
- Certificates, private keys and password files never enter Git (`broker/certs/` is gitignored except its README).
