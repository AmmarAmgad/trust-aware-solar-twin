# Experiments

**Every number in the report comes from a script in this folder.** Every run uses a seeded config saved in
`configs/`, and produces its tables in `results/`.

- `configs/`: one YAML file per scenario. Must include `seed`. Committed.
- `results/`: final tables and figures used in the report. Committed.
- `runs/`: raw run output and logs. Not committed.

The 12 experiments and systems A–E are listed in [`docs/experiments.md`](../docs/experiments.md).

Rules:
- Labels come from `labels/` and are joined **only** at evaluation time, never passed to a detector.
- Attack runs follow [`SECURITY.md`](../SECURITY.md): isolated network, rate cap, kill switch, supervisor.
- Gate 4: the full demo and every table reproduce from a clean checkout.
