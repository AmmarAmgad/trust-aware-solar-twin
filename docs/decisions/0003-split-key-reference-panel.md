# 0003 — Split-key reference panel

- **Date:** 2026-11-29
- **Status:** Accepted (COMMIT in the plan of record)
- **Deciders:** team (plan of record)

## Context

The 10 W reference panel is a security witness: it catches forged main-panel readings that disagree with real
sunlight. If both panels share one key, stealing that key lets an attacker fake both channels and the witness is
worthless.

## Decision

From Stage 1 the reference panel has its **own device identity, its own KeyProvider instance and its own topic
scope**. From Stage 2 it also has its own TLS certificate. In Stage 5 it becomes a separate ESP32 board with a
separate key burned into its eFuse.

## Consequences

- Costs almost nothing now (naming and interfaces); expensive to retrofit later.
- Stage 3 forgery experiments run under single-key and full-key compromise, reported separately.
- The main panel's board must never hold the reference panel's key.
