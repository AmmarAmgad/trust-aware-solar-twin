# Gates

A stage is done when its gate passes **with evidence** (test output or a recorded run linked below) and every
seat's handover note is written. Tick a box only with a link to the evidence.

## Gate 1 — 12 Dec 2026 — Contracts and walking skeleton

> A clean simulated day goes from plant simulator to dashboard through a signed message, and a README lets every
> student run it.

- [ ] Plant simulator produces a clean day (100 W main + 10 W reference), labels in a separate file
- [ ] Virtual device(s) sign and publish over MQTT; main and reference have separate key identities
- [ ] Verifier accepts the signed messages; unit tests for each reject case pass
- [ ] Twin computes a residual for the clean day
- [ ] Dashboard shows the day
- [ ] README run instructions tested by at least one student who did not write them
- [ ] Handover notes in `handover/stage-1/` (7)
- Evidence: _link_

## Gate 2 — 30 Dec 2026 — Detection layers

> Every base attack is rejected and logged with the right cause, clean traffic passes, CUSUM raises an alarm on
> simulated dust and not on clean days.

- [ ] No-credentials, tampered-value and replay attacks each rejected and logged with the right cause
- [ ] Clean traffic passes (false-rejection count reported)
- [ ] CUSUM alarms on simulated dust, not on clean days
- [ ] TLS + per-topic ACLs; reference panel has its own certificate and topic scope; ACL audit script passes
- [ ] Handover notes in `handover/stage-2/` (7)
- Evidence: _link_

## Gate 3 — 20 Jan 2027 — AI and trust

> The classifier reports cause and confidence on held-out days, and the trust response triggers on the forgery
> scenarios the physics and the reference panel can contradict. A forgery consistent with the physics on every path
> may go undetected: it is tested, and the miss rate is recorded as a limit.

- [ ] Classifier (RF/XGBoost with UNKNOWN) reports cause + confidence on held-out days (split by day)
- [ ] Trust response triggers on contradictable forgeries
- [ ] Physics-consistent forgery miss rate recorded, single-key and full-key separately
- [ ] Handover notes in `handover/stage-3/` (7)
- Evidence: _link_

## Gate 4 — 6 Feb 2027 — Experiments and report (finished software prototype)

> A-to-E tables are complete, every number comes from a script in `experiments/`, and the full demo runs from a
> clean checkout.

- [ ] 12 experiments × systems A–E tables complete
- [ ] Every number reproducible from a script in `experiments/` with a saved seeded config
- [ ] Full demo runs from a fresh `git clone` + `uv sync`
- [ ] Report includes a limits section
- [ ] Handover notes in `handover/stage-4/` (7)
- Evidence: _link_

## Gate 5 — ~6 Mar 2027 (estimate) — Hardware integration

> Signed real readings reach the same Verifier, and the twin residual on clean real days is within a measured
> noise band.

- [ ] Wiring reviewed and first power-up supervised by an instructor / qualified person (**before anything else**)
- [ ] Two boards, separate keys in eFuse
- [ ] Signed real readings from both boards reach the same Verifier
- [ ] Twin residual on clean real days within a measured noise band
- [ ] Handover notes in `handover/stage-5/` (7)
- Evidence: _link_
