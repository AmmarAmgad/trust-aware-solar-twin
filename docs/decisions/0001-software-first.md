# 0001 — Software first, hardware last

- **Date:** 2026-11-29
- **Status:** Accepted
- **Deciders:** team (plan of record)

## Context

Seven students, a tight calendar (Gate 1 on 12 Dec 2026), and hardware that is slow to get, risky to wire and
hard to share between seven laptops.

## Decision

Build the full system as software with simulated hardware through Stage 4 (the finished software prototype).
Add the real ESP32-S3 boards, sensors and panels in Stage 5. The gateway runs on a team laptop; no Raspberry Pi yet.

## Consequences

- Everyone can work in parallel from day one.
- Hardware, sensors, clocks and keys must sit behind interfaces so Stage 5 swaps implementations, not the pipeline.
- Plant parameters are placeholders until the panel datasheets are in hand.
