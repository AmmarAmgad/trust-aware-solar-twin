# 0009 — Plan v2: eight people, eight tasks per phase, a virtual-hardware track

- **Date:** 2026-12-08
- **Status:** Accepted. Supersedes the phase structure of [0006](0006-phase-plan-and-supervisor-features.md) and the
  "anyone takes any ready task" rule of [0008](0008-tasks-and-handoffs.md).
- **Deciders:** Ammar (repo owner), for the team

## Context

- An eighth member, Mohamed, joined. With seven tasks per phase, one person always had nothing to own.
- The hardware simulation tests (decision 0010) showed that we can simulate the exact boards and sensors we plan to
  buy, running our real firmware. The team is not sure the parts in the plan are the ones it needs, so it wants to
  test them in simulation first and buy them last.
- Under plan v1 a task could start only when every input, including inputs in the same phase, was done. That made
  phases into chains (P0.1 → P0.2 → P0.3 → P0.7) where most people waited.
- The report was left to the last phase (old P5.7), which piles the writing at the end.
- The target is about 4–5 months, with few checkpoints.

## Decision

1. **Seven phases, eight tasks each, 56 tasks.** Each person owns exactly one task in every phase, and owners rotate
   between phases. The board tool refuses a second task for the same person in one phase.
2. **Same scope.** The core trust system, the supervisor's seven features and the assistant stay. Only the two
   optional items are dropped: the GRU/LSTM comparison and the hash-chained quarantine log.
3. **Task 8 of P0–P5 is the virtual-hardware task:** baseline (P0.8), driving the emulated boards from the simulator
   (P1.8), securing them and testing device attacks (P2.8), a hardware-in-the-loop test set (P3.8), the live hardware
   view and power-side parts (P4.8), and the final, simulation-validated design (P5.8). Real parts are bought only at
   the start of P6, which becomes ordering, safety review, bring-up, provisioning, calibration, a sim-vs-real
   comparison and final delivery.
4. **All tasks of a phase start together.** A task's `deps` are earlier-phase tasks only; it starts when they are
   done. Same-phase connections are `links`: worked against the agreed contract or a fixture, and joined at the end
   of the phase. The board enforces both.
5. **Every task names its output** next to its "done when" line, and lists what it continues from.
6. **Each phase writes its own report chapter** (`docs/report/`): every task adds its section, and the gate checks
   the chapter. P6.8 assembles the chapters and adds the hardware results.
7. **Each gate is one recorded demo** in `docs/gates/P<n>.md` (command, commit, result, evidence), and every gate
   reruns the previous phase's demo plus the new work.
8. **New contract C17,** the hardware bridge feed: how simulator values and simulated time reach the emulated
   sensors, so one scenario runs in Python and through the firmware.
9. Phase renames: P0 "Foundations", P5 "Experiments & software complete", P6 "Real hardware & final delivery".
   Tasks were renamed so each name says what to do. P1–P4 and P5.1–P5.6 keep their numbers and subjects.

## Consequences

- Everyone is busy in every phase, and everyone touches the hardware at least once.
- The phase gate replaces task-by-task waiting as the main checkpoint, so phases need short join sessions at the end.
- Contracts matter more: a same-phase task builds against a contract before the owner's code exists, so contract
  drafts must be clear by the start of each phase.
- The P0 issues (#6–#12) keep their numbers; their titles and bodies are updated, P0.8 gets a new issue, and the
  phase labels and milestones are renamed.
- The previous structure stays readable in Git history (including the 4 Dec plan PDF);
  `references/plan-2026-12-08.pdf` is the PDF of plan v2.
