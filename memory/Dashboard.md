---
updated: 2026-12-31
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
- **Phase P0 is closed (16 Dec 2026):** all four gate items met, record in [`docs/gates/P0.md`](../docs/gates/P0.md).
  Ammar reviewed every P0 task against the code built on it (PRs #55–#66). From P1 on, **each owner reviews their
  own finished task** at the gate ([0013](../docs/decisions/0013-task-owners-review-their-tasks.md)).
- **Hardware bridge (P1.8, 31 Dec 2026):** the simulator drives two emulated boards into the Verifier
  (`hardware/bridge/`, C17). Everyone who uses esp32sim runs `sim.py setup` once more (patch 0004, about 5 min).
- **Phase P1** is in progress: P1.1–P1.6 and P1.8 done; P1.7 is open. Next: Ammar's code review of
  P1.1–P1.5 (SR-04 restart gap, F4–F7), see the gate record's open points.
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
  the firmware reproduces all three C1 vectors. A missing sensor is now sent as an **empty signed value** (#60);
  decimals round half away from zero (in the spec). The fresh-clone check passed on Ammar's laptop (16 Dec, gate
  record). Every run writes to its **own new store**: runs repeat byte for byte (#66). P1.8 adds a firmware outbox.
- **Plant simulator (P1.3):** `uv run python -m trusttwin.simulator --config experiments/configs/p1.3-clean-day.yaml`
  gives a clean day (2023-06-20, set in `src/trusttwin/simulator/plant.yaml`) for all three sites; labels in
  `experiments/runs/<experiment>/` (C5 `draft-2`, times in ms UTC). G1–G9 are now physics rules; G10 waits for P4.8.
  Battery settled at 480 Wh; C14 `energy.battery_wh` must equal it (#64) ([handoff](../docs/handoff/P1/P1.3.md)). PVGIS has zero-irradiance
  data gaps (P1.3 handoff, Known limits).
- **Message signing (P1.1):** `trusttwin.common.message` signs, parses and verifies C1 (stateless; the ts window and
  replay stay in P1.5); rounds like the firmware (rule now in the spec); rejects raise `MessageError(reason)` only.
  `sim.py` verifies through it ([handoff](../docs/handoff/P1/P1.1.md)).
- **Verifier and store (P1.5):** `Verifier.handle(topic, payload)` stores a reading or quarantines it with one of
  the spec's nine reasons (hash and size only). Equal `seq` = `duplicate`; lower or a past boot = `replay`; **gaps
  are accepted and reported, not rejected** (a proposal for C1's owner to write into the spec). Window from C14
  `timestamp_window_s`. Read the store through `trusttwin.store.records` ([handoff](../docs/handoff/P1/P1.5.md)). Readings resent after a
  link loss are stored with `late=1` (#61). Store schema **v4**: approvals, response actions and decisions are an
  audit trail the schema protects; an old store is deleted and recreated (#65).
- **Threat model (P0.4):** [`docs/threat-model.md`](../docs/threat-model.md). Find your task in its "Built by" column: each
  `SR-nn` is a test to write. Of the ten design findings (`D-nn`) only D-09 is still open (P2.1, P3.5).
- **Virtual devices (P1.4):** `trusttwin.devices.build_devices(...)` makes main and reference per site; call `step()` once
  per reading. QoS 0, not retained; a NaN value means missing and is sent as an empty signed value (#60). After a link drop
  old readings are resent and stored `late` up to 15 min (#61) ([handoff](../docs/handoff/P1/P1.4.md)).
- **Digital twin (P1.6, PR #79):** `Twin(params, weather).evaluate(readings)` gives one residual record (C6,
  [`docs/design/residual.md`](../docs/design/residual.md)) per main-panel reading: measured minus predicted current
  (PWM) or power (MPPT), and `residual / Isc`. **Filter on `status`**: a `not_checked` step (no_weather > weather_gap >
  low_sun > missing_value > controller_limited) never counts as passed (SR-22), though its numbers are filled in.
  Parameters in `gateway/twin.yaml`, which must match `simulator/plant.yaml` (tested). C14 gains `twin.noise_band_isc`.
  The real clean day passed in CI; its results table is owed because **PVGIS was offline until 4 Jan 2027**
  ([handoff](../docs/handoff/P1/P1.6.md)).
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

- [[2026-12-16-gate-p0-review]]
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
