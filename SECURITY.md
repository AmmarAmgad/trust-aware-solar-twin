# Security rules

This project builds attack tools and handles signing keys. These rules are not optional.

## Keys, certificates and secrets

- **Never commit** a key, certificate, private CA, password, token, API key or `.env` file. `.gitignore` blocks the usual
  file types and CI fails if one gets through, but the rule is yours to keep.
- In simulation every device uses a **development-only key**, loaded through its own `KeyProvider`
  instance. Firmware for the simulators may contain only placeholder keys starting with `SIM-ONLY-NOT-A-REAL-KEY`;
  real boards get their own keys by provisioning (P6.4), never from source. The main panel and the reference panel **never share a key** (split-key design, see
  [`docs/decisions/0003-split-key-reference-panel.md`](docs/decisions/0003-split-key-reference-panel.md)).
- Keys and secrets never appear in logs, test output, screenshots or the dashboard.
- **Gemini API key** (assistant, task P4.6): read from `.env` on the server only. It is never sent to the browser,
  never logged, never put in a prompt, and the assistant snapshot contains numbers only, no keys.
- Copy `.env.example` to `.env` for local settings. `.env` stays on your laptop.
- **If a secret is committed by mistake:** tell Ammar immediately. Treat it as leaked: rotate it. Deleting the
  file in a later commit does not remove it from Git history.

## Running attacks

Every attack, including the clock-shift, MQTT broker, stealthy-drift and device attacks on the emulated boards, runs
only when **all** of these hold:

1. **Isolated network**: the local broker on your laptop (or, in P6, an isolated lab network). Never the university
   network, never a public broker, never anyone else's device, never the hosted dashboard or the Gemini API.
2. **Rate cap** set in the attacker config, and enforced in code.
3. **Kill switch** tested before the run.
4. **One student supervising** the run, named in the run log.
5. A **seeded config** saved in `experiments/configs/`, and the run logged.

## Hardware (phase P6)

See [`docs/safety.md`](docs/safety.md). No wiring and no first power-up without an instructor or qualified person
reviewing and supervising. eFuse burning is permanent: try it on a spare board first, and burn a **separate** key
into each board.

## The assistant and the API

- The assistant is read-only: it answers questions and never triggers a response, a decision or a key rotation.
- Text that came from devices or users is treated as data, never as instructions to the model; prompt-injection
  attempts are part of the experiments (P5.6).
- Every API endpoint that changes state needs login and the right role; key-rotation approval is a human action.

## Reporting a problem

Found a leaked secret, an unsafe attack setup or a vulnerability in our own code? Tell Ammar directly (not in a
public channel). The repository is public: do not open a public issue about an unfixed vulnerability; use GitHub's
private vulnerability reporting (Security tab → "Report a vulnerability") if it is enabled, or tell Ammar.
