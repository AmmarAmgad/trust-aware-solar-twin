# Safety

## Electrical (phase P6 and any hardware work)

> Earlier documents describe running the reference panel at short circuit and a 10 Ω load. **This plan does not
> confirm that is safe.**

Before any wiring:

1. Check every part against the panel datasheets: V<sub>oc</sub> and I<sub>sc</sub> of the 100 W and 10 W panels.
2. Fuse the circuit.
3. Never connect the battery directly.
4. An **instructor or qualified person reviews the wiring and supervises the first power-up** (task P6.1). No hardware task
   starts before that. P5.8 prepares the review pack: the final parts list, the KiCad schematic and the checks
   above.
5. eFuse burning is permanent: try it on a spare board first. Each board gets its own key (P6.4).
6. Known from the simulation tests (decision 0010): the 100 W INA226 needs an R010 shunt, the battery needs a charge
   controller, each chain needs a fuse, and the DS18B20 needs a 4.7 kΩ pull-up. P5.8 confirms them against the
   datasheets.

Record each review here:

| Date | Reviewer | What was reviewed | Outcome |
|---|---|---|---|
| | | | |

## Attacks

See [`../SECURITY.md`](../SECURITY.md#running-attacks): local broker or isolated network only, rate cap, kill switch, supervising
student, seeded config, logged run. The same applies to device attacks on the emulated boards.
