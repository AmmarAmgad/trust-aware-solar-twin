# 0004 — INA226 current sensor

- **Date:** 2026-11-29
- **Status:** Proposed. Confirm at Stage 5 against the panel datasheets.
- **Deciders:** team (plan recommendation R1)

## Context

The 100 W panel needs voltage and current measured accurately enough for the twin residual to be meaningful.

## Decision

Use the INA226: 16-bit converter, 0.1 % max gain error, bus voltage up to 36 V. The INA219 has a 12-bit converter,
0.3–0.5 % error and a 26 V limit.

## Consequences

- The sensor sits behind the Sensor interface, so changing it later costs little.
- Stage 5 (Seat 1): check range and shunt against the real panel's V<sub>oc</sub> and I<sub>sc</sub>.
