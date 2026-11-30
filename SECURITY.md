# Security rules

This project builds attack tools and handles signing keys. These rules are not optional.

## Keys, certificates and secrets

- **Never commit** a key, certificate, private CA, password, token or `.env` file. `.gitignore` blocks the usual
  file types and CI fails if one gets through, but the rule is yours to keep.
- In the software stage every device uses a **development-only key**, loaded through its own `KeyProvider`
  instance. The main panel and the reference panel **never share a key** (split-key design, see
  [`docs/decisions/0003-split-key-reference-panel.md`](docs/decisions/0003-split-key-reference-panel.md)).
- Keys and secrets never appear in logs, test output, screenshots or the dashboard.
- Copy `.env.example` to `.env` for local settings. `.env` stays on your laptop.
- **If a secret is committed by mistake:** tell Ammar immediately. Treat it as leaked: rotate it. Deleting the
  file in a later commit does not remove it from Git history.

## Running attacks

Every attack, including the clock-shift, MQTT broker and stealthy-drift attacks, runs only when **all** of these hold:

1. **Isolated network**: a local broker on a laptop or an isolated lab network. Never the university network, never
   a public broker, never anyone else's device.
2. **Rate cap** set in the attacker config, and enforced in code.
3. **Kill switch** tested before the run.
4. **One student supervising** the run, named in the run log.
5. A **seeded config** saved in `experiments/configs/`, and the run logged.

## Hardware (Stage 5)

See [`docs/safety.md`](docs/safety.md). No wiring and no first power-up without an instructor or qualified person
reviewing and supervising. eFuse burning is permanent: try it on a spare board first, and burn a **separate** key
into each board.

## Reporting a problem

Found a leaked secret, an unsafe attack setup or a vulnerability in our own code? Tell Ammar directly (not in a
public channel), then open a private note or issue once it is contained.
