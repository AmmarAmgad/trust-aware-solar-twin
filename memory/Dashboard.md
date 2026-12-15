---
updated: 2026-12-15
---

# Dashboard

The one "where are we now" note. Keep it under a screen; link rather than copy. Sources of truth:
[`docs/plan.md`](../docs/plan.md) · [`docs/plan-tasks.md`](../docs/plan-tasks.md) · the dev dashboard
(`uv run python scripts/plan_board.py serve`) · [`docs/workflow.md`](../docs/workflow.md) ·
[`docs/decisions/`](../docs/decisions/README.md).

## Current state

- **Plan v2 in force (8 Dec 2026):** 8 people, phases P0–P6, eight tasks each, one per person, owners rotate; task 8
  of P0–P5 is the virtual-hardware task; each phase writes its report chapter and records its gate
  ([0009](../docs/decisions/0009-plan-v2-eight-tasks-and-virtual-hardware.md)). Scope unchanged from the
  supervisor-approved plan; GRU/LSTM and the hash-chained log are dropped.
- **Hardware simulation:** Wokwi for VS Code (live, visual) + esp32sim (scripted, CI), one firmware in `hardware/`,
  `SIM-ONLY` keys only ([0010](../docs/decisions/0010-public-repo-and-hardware-simulation-tools.md)). The tools are a
  starting point and the approach is the task owners' ([0011](../docs/decisions/0011-hardware-approach-left-to-the-task-owners.md));
  the earlier tool tests count as nothing done and don't shape the work.
- **Phase P0 (Foundations)** is next. All eight P0 tasks start together; none has an earlier-phase input.
- No product code yet beyond package stubs and a smoke test; `scripts/plan_board.py` and the dev dashboard exist.
- **Architecture (P0.2):** one gateway laptop runs every process; one gateway process serves all three sites
  (state per `site_id`); the gateway may import only `trusttwin.common` (tested). Find your component's package
  and process in [`docs/architecture.md`](../docs/architecture.md); `hardware/` layout awaits P0.8.
- **Shared contracts (P0.7, PR #37):** KeyProvider (C2), Sensor and Clock (C3, time is int ms UTC; samples carry
  the INA226's `power_w` since Q12) and the trust
  gate (C9, passes only `normal`) in `trusttwin.common`; the store schema (C4) in `trusttwin.store`, which
  enforces hard rule 9 and admin-approved key rotation itself; API roles viewer < operator < admin (C12). Design
  docs in [`docs/design/`](../docs/design/).
- **Physics (P0.6):** [`docs/design/physics.md`](../docs/design/physics.md). The 10 W reference panel is
  short-circuited through its shunt (current ≈ Isc); PWM charge controller by default, so the twin compares
  **current**, not power, and skips steps when the battery is full. All part values are placeholders until P4.8 / P5.8.
- **Message format (P0.3):** C1 [`docs/message-spec.md`](../docs/message-spec.md) and C16
  [`broker/acl-policy.md`](../broker/acl-policy.md) are drafted: topic `twin/v1/{site_id}/{device_id}/reading`,
  HMAC-SHA256 over fixed-order lines, a per-boot `boot_id` with `seq` from 1, a 5 s `ts` window, and two test
  vectors recomputed by [`scripts/message_vector.py`](../scripts/message_vector.py). The `readings` unique key
  now includes `boot_id` (P1.5).
- **Keys, clock, sensor (P1.2):** `trusttwin.common` has `EnvKeyProvider` (one variable
  `TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>` per device, see `.env.example`), `SteppedClock`, `SystemClock` and
  `SimulatedSensor`. CI runs `scripts/check_secrets.py`.
- **Hardware simulation (P0.8, PR #44):** firmware, Wokwi and esp32sim in [`hardware/`](../hardware/README.md);
  the firmware reproduces both C1 vectors. Rules decided there for C1: a reading with a missing sensor is
  **skipped**, decimals round **half away from zero** (P1.1, P1.4 must match). Waiting on a teammate's fresh-clone
  check: P0.8 marked done before it (15 Dec), the check is still owed.
- **Plant simulator (P1.3):** `uv run python -m trusttwin.simulator --config experiments/configs/p1.3-clean-day.yaml`
  gives a clean day (2023-06-20, set in `src/trusttwin/simulator/plant.yaml`) for all three sites; labels in
  `experiments/runs/<experiment>/` (C5 `draft-2`, times in ms UTC). Ten physics assumptions (G1–G10) and the battery
  size (40 Ah vs 1200 Wh) await Tuqa / Ammar ([handoff](../docs/handoff/P1/P1.3.md)). PVGIS has zero-irradiance
  data gaps (P1.3 handoff, Known limits).
- **Message signing (P1.1):** `trusttwin.common.message` signs, parses and verifies C1 (stateless; the ts window and
  replay stay in P1.5); rounds like the firmware (rule now in the spec); rejects raise `MessageError(reason)` only.
  `sim.py` verifies through it ([handoff](../docs/handoff/P1/P1.1.md)).
- **Verifier and store (P1.5):** `Verifier.handle(topic, payload)` stores a reading or quarantines it with one of
  the spec's nine reasons (hash and size only). Equal `seq` = `duplicate`; lower or a past boot = `replay`; **gaps
  are accepted and reported, not rejected** (a proposal for C1's owner to write into the spec). Window from C14
  `timestamp_window_s`. Read the store through `trusttwin.store.records` ([handoff](../docs/handoff/P1/P1.5.md)).
- **Threat model (P0.4):** [`docs/threat-model.md`](../docs/threat-model.md). Find your task in its "Built by" column: each
  `SR-nn` is a test to write. Ten design findings (`D-nn`) wait for their owners; D-01 to D-03 get around the trust check.
- **Virtual devices (P1.4):** `trusttwin.devices.build_devices(...)` makes main and reference per site; call `step()` once
  per reading. QoS 0, not retained; a NaN value means missing and the reading is skipped. After a long link drop old
  readings are resent but quarantined as `stale` (D-06 / SR-07 open) ([handoff](../docs/handoff/P1/P1.4.md)).
- GitHub: repo `AmmarAmgad/trust-aware-solar-twin`, MIT license, going public (decision 0010); working branch `dev`
  ([[2026-11-30-dev-working-branch]]). Reviews optional ([0005](../docs/decisions/0005-no-required-pr-review.md)).

## In flight

| Task | Owner | Where |
|---|---|---|
| _see the dashboard_ | | |

## Open questions

- Mohamed's GitHub handle and invite; then add it to `docs/workflow.md`.
- Panel datasheets (Voc, Isc, Pmax, coefficients): placeholders until P5.8.
- University deliverables and dates.
- Before switching the repo to public: rerun the history secret scan; commit author emails become public.

## Recent notes

- [[2026-12-15-p1.4-virtual-devices]]
- [[2026-12-15-p1.2-keys-clock-sensor]]
- [[2026-12-15-p1.5-verifier-and-store]]
- [[2026-12-15-p1.1-message-signing]]
- [[2026-12-15-p1.3-plant-simulator]]
- [[2026-12-14-p0.3-message-format]]
- [[2026-12-12-p0.4-threat-model]]
- [[2026-12-12-p0.7-interfaces]]
- [[2026-12-12-p0.6-physics-spec]]
- [[2026-12-11-p0.2-architecture]]
- [[2026-12-08-plan-v2-and-audit]]
- [[2026-12-04-replan-phases]]
- [[2026-11-30-dev-working-branch]]
