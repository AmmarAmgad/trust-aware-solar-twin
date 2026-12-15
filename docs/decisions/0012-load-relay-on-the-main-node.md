# 0012 — A load relay on the main node is the system's one actuator

- **Date:** 2026-12-15
- **Status:** Accepted
- **Deciders:** Ammar (repo owner and reviewer), in the gate P0 review of P0.2

## Context

Several committed parts of the project need something the system can switch on command:

- the SRS requires that relay commands not coming from the gateway are refused (FR-BRK-04) and that the relay goes to
  a safe state by itself when it loses the gateway (NFR-SEC-22, threat model SR-49);
- experiment 10 measures injected commands that take effect, and the plan's attacker includes command injection
  (P3.6, P5.2);
- smart energy management (plan §2.2, P4.2) schedules the load, which only means something if a schedule can act.

Yet no design document said what is switched, who sends the command or how it travels: not `plan.md`, the
architecture, the message spec, the ACL policy or the parts list. The threat model (P0.4) recorded this as design
finding **D-05** (High). Without a decision, P3.6 would build an attack on a channel nobody designed, and E-10 would
measure nothing.

## Decision

1. **One load relay per site, on the main node**, switches the site's load. It is the only actuator in the system.
2. **The energy scheduler (P4.2) commands it** through the broker, with a signed command. Only the gateway may command
   it (FR-BRK-04); the attacker's command injection targets this path.
3. **It fails safe:** when it loses contact with the gateway it goes to a safe state by itself (NFR-SEC-22).
4. **In Python runs the plant simulator models the relay** as part of the load model, so the energy experiments
   (E-16) and the command-injection experiment (E-10) run without hardware. The main node's firmware switches it in
   emulation and, from P6, on the real board (P4.8).
5. **The details are left to the tasks that own them**, and recorded in the architecture's "Open design questions":
   the command topic and its ACL (P0.3 for C16, P2.1), the signed command format (P0.3 for C1; adding it to a frozen
   C1 needs its own record), the safe state and the relay part (P4.2, P4.8, parts list).

Rejected: **a simulated command channel only** (commands go to the simulator's load model, no relay), because
NFR-SEC-22 and the P4.8 and P6 hardware work would then have nothing physical to test; **leaving it open** until P4,
because P2.1 (ACLs) and P3.6 (command injection) need the channel earlier.

## Consequences

- `plan.md` §2.2 (smart energy management), `docs/architecture.md` (component, diagrams, open questions) and the SRS
  (FR-BRK-04, NFR-SEC-22) now describe the same relay. Threat model D-05 is settled by this record.
- New work, inside existing tasks: the command topic and format (P0.3 or the task that next edits C1/C16), the broker
  rule that only the gateway publishes commands (P2.1), the relay model in the simulator (P2.4 or P4.2), the command
  sender (P4.2), the firmware switching and the live view (P4.8), and the part on the parts list (P5.8).
- The relay is a mains- or battery-side switch: it falls under `docs/safety.md` like every other part, and is wired
  only after the recorded review (NFR-SAF-01, NFR-SAF-02).
