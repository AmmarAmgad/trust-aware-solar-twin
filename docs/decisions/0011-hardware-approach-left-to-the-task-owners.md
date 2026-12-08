# 0011 — Hardware approach left to the task owners

- **Date:** 2026-12-08
- **Status:** Accepted. Supersedes decisions 2, 4 and 6 of [0010](0010-public-repo-and-hardware-simulation-tools.md),
  its test findings, and its parts of decision 3 that name a method. Decisions 1 (public repo, MIT) and 5 (keys in
  simulation) of 0010 stand.
- **Deciders:** Ammar (repo owner), for the team

## Context

Decision 0010 turned the results of our tool-selection tests into rules: how esp32sim is set up, an Arduino-ESP32
version pin, firmware details, a `boot_id` field in the message format and parts fixes. The tests were quick, done
by one person, and may be wrong. The people who take the hardware tasks (P0.8 onward) should find their own way, and
may find a better one or a better tool.

## Decision

1. **Tools are a starting point, not a rule.** Wokwi for VS Code (live, visual work) and esp32sim (scripted runs) are
   the tools we start from. A hardware task may set them up however it likes, or switch to or add another tool, as
   long as the plan still holds:
   - the same firmware runs in emulation and, in P6, on the real ESP32-S3 boards;
   - emulated runs can be scripted and seeded (the HIL test set, P3.8, and experiments 19–20 need this);
   - CI can build the firmware;
   - every member can use the tool without paying;
   - the emulated boards talk only to the local broker, and their firmware holds only `SIM-ONLY` placeholder keys
     (0010, decision 5).
   Switching or adding a tool is recorded in a new decision record by the task that does it.
2. **The tool tests do not shape the work.** Their findings (in 0010's Context) are history, not requirements. Nobody
   is expected to read them or the test code, which stays outside the repo. Each task finds out for itself what its
   tools, firmware and parts need, and records it in its handoff.
3. **No version pins or firmware details are set in advance.** P0.8 chooses the toolchain and versions and writes
   them in `hardware/README.md`; changing them later needs a note in the handoff of the task that does it.
4. **The message format is P0.3's to design.** The `boot_id` field and the drift rule that 0010 added are removed
   from the draft spec. P0.3's task keeps only a hint to think about device restarts and clock drift; how the format
   handles them, if at all, is P0.3's decision.
5. **Parts are chosen by the hardware tasks** (P4.8, P5.8) from their own simulations and the datasheets, not from
   the tests.

## Consequences

- P0.8's task is written as outcomes only: what must work, not how.
- The P0.8 owner may take longer than someone reusing the tests, and may run into problems the tests already hit.
  That is accepted: the result is their own and is checked by the task's "done when".
- `hardware/` still holds the firmware, the simulator setup and the parts lists; what is inside is up to the tasks.
