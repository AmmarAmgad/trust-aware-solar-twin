## What this changes

<!-- One or two sentences. -->

Closes #

**Task:** P?.? <title> (or "not a task": repo tooling, docs fix…)

## How to test it

```bash
uv run pytest
```

## Checklist

- [ ] Tests added or updated, and `uv run pytest` passes locally
- [ ] `uv run ruff check .` and `uv run ruff format --check .` pass
- [ ] Task PR: handoff written at `docs/handoff/P?/P?.?.md`, report section added in `docs/report/`, and `plan_board.py done` run (board + `plan-tasks.md` in this PR)
- [ ] The task's "done when" line is met (or the PR says what is left)
- [ ] No keys, certificates, passwords, API keys or `.env` files in the diff (simulator firmware: `SIM-ONLY` placeholders only)
- [ ] Labels are not readable by any detector (ground truth stays in `labels/` / evaluation only)
- [ ] New experiments have a fixed seed and a saved config in `experiments/configs/`
- [ ] Uses message format v1 and the shared interfaces (KeyProvider, Sensor, Clock); no hard-coded hardware
- [ ] Attack code respects the rate cap and kill switch, and targets the local broker only (if applicable)
- [ ] Docs updated if behaviour, an interface or the plan changed; contracts used by other tasks unchanged or flagged here

**Review:** optional. Merge once CI is green; merging marks the task done for everyone.
