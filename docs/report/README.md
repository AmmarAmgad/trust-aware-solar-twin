# Report chapters

The final report is written phase by phase ([decision 0009](../decisions/0009-plan-v2-eight-tasks-and-virtual-hardware.md)).
Each phase owns one chapter file here; every task in the phase adds a short section to it, and the phase gate checks
the chapter is complete. P5 updates the earlier chapters with the final numbers, and P6.8 assembles everything into
the final report in the university's format ([`../university/`](../university/README.md)).

| Phase | File | Chapter |
|---|---|---|
| P0 | `P0-foundations.md` | Introduction, requirements, design |
| P1 | `P1-walking-skeleton.md` | Implementation of the skeleton; the simulated hardware |
| P2 | `P2-security-and-detection.md` | Security design and the detection layer |
| P3 | `P3-ai-and-trust.md` | The AI and trust layer |
| P4 | `P4-decisions-federated-dashboard.md` | Decisions, federated learning, dashboard and assistant |
| P5 | `P5-experiments.md` | Experiments and results (including the HIL rows); limits |
| P6 | `P6-hardware.md` | Hardware and the final assembly |

The first task of a phase to finish creates the file. A task's section says, in plain words, what was built, why,
and the evidence (a test, a run or a results table), and links to the handoff for the details. Every number comes
from a script in `experiments/` (AGENTS.md hard rule 5); figures go in `report/figures/`.
