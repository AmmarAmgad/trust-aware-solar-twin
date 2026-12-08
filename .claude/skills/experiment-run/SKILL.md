---
name: experiment-run
description: Add or run an experiment reproducibly — seeded config in experiments/configs, a script that writes experiments/results, labels joined only at evaluation time, no hand-edited numbers. Use when creating a scenario config, running one of the experiments in docs/experiments.md or systems A–E, producing a table or figure for the report, or checking a reported number.
---

# Experiment run

Every number in the report comes from a script in `experiments/` and a seeded config saved in
`experiments/configs/` (contract C14). Gate P5 checks that every table reproduces from a clean checkout. See
`experiments/README.md` and `docs/experiments.md`.

## 1. Config

- One YAML per scenario in `experiments/configs/`, copied from `_example.yaml`. Name it
  `expNN-<short-name>.yaml` (for example `exp01-dust-slow.yaml`).
- It must have `seed`, `experiment`, `system` (A–E), duration and timestep, and the run path (Python devices or
  the emulated firmware, HIL). Faults and attacks are listed in the config, not hard-coded in the script.
- Attack entries carry a rate cap. Attack runs follow `SECURITY.md`: localhost or the isolated broker only, kill
  switch, supervising student. Do not run attacker code unless the user explicitly asks.

## 2. Script

- Lives in `experiments/`, takes the config path as its argument, and is runnable as
  `uv run python experiments/<script>.py experiments/configs/<config>.yaml`.
- Seeds every RNG from the config (`numpy.random.default_rng(seed)`, model `random_state=seed`). Uses the
  simulator's Clock, not wall-clock time.
- Raw output and logs go to `experiments/runs/` (gitignored). Final tables and figures go to
  `experiments/results/` with a name that includes the experiment number.
- The output records the config file name, seed, git commit (`git rev-parse --short HEAD`) and system, so any
  number can be traced back.

## 3. Labels: evaluation only

- The detector pipeline (gateway, twin, CUSUM, classifiers, trust score) runs **without** labels.
- Only after detector output is written does the evaluation step load `labels/` and join on time and device.
- If the script passes a label, a fault type or a "true cause" into anything under `src/trusttwin/gateway/`, that
  is a hard-rule violation. Stop and fix the design.

## 4. Splits (classifier work)

Split train/test **by day**, never by row, so readings from one day never leak into both sides. Report the split
and the held-out days.

## 5. Results

- Never hand-edit anything in `experiments/results/`. To change a number, change the config or the code and
  re-run.
- Update the results table in `docs/experiments.md` with the new numbers and the config used for each.
- Before reporting a number, re-run the script and confirm it reproduces. If it wasn't re-run this session, say
  `NOT_VERIFIED: reproduced <table>`.

## Report

```
Experiment: #NN <name> · system(s): A–E · config: experiments/configs/<file> · seed: <n> · commit: <sha>
Command: uv run python experiments/<script>.py <config>
Output: experiments/results/<files>
Reproduced from clean run: YES | NOT_VERIFIED: <why>
Labels joined only at evaluation: YES (where: <file:line>)
```
