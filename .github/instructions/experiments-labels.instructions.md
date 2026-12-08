---
applyTo: "experiments/**,labels/**,data/**"
---

# Experiments, labels and data: path-specific rules

Narrows `AGENTS.md` hard rules 1 and 5. The full workflow is the `experiment-run` skill.

- **Every number in the report comes from a script here**, run from a seeded config in `experiments/configs/`.
- **Never hand-edit `experiments/results/`.** Change the config or code and re-run.
- Configs (contract C14) include `seed`, `experiment`, `system` (A–E), duration and timestep, and whether the run
  goes through the Python devices or the emulated firmware (HIL); faults, attacks and sites are listed in the
  config, not hard-coded.
- Results record the config file, seed and git commit that produced them.
- Raw runs and logs go to `experiments/runs/` (gitignored).
- **Labels** are joined with detector output only at evaluation time, here. Detectors run without them.
- Classifier train/test splits are **by day**, never by row.
- `data/` holds downloaded datasets (PVGIS weather, GPVS-Faults) and is gitignored except its README. Document the
  source URL and how to download in `data/README.md`; never commit the data.
- Attack configs carry a rate cap and target the local broker only (`SECURITY.md`).
