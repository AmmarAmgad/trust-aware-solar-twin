## What this changes

<!-- One or two sentences. -->

Closes #

**Seat / field:** seat-? · cyber / iot-ai

## How to test it

```bash
uv run pytest
```

## Checklist

- [ ] Tests added or updated, and `uv run pytest` passes locally
- [ ] `uv run ruff check .` and `uv run ruff format --check .` pass
- [ ] No keys, certificates, passwords or `.env` files in the diff
- [ ] Labels are not readable by any detector (ground truth stays in `labels/` / evaluation only)
- [ ] New experiments have a fixed seed and a saved config in `experiments/configs/`
- [ ] Uses message format v1 and the shared interfaces (KeyProvider, Sensor, Clock); no hard-coded hardware
- [ ] Attack code respects the rate cap and kill switch (if applicable)
- [ ] Docs updated if behaviour, an interface or the plan changed

**Review:** optional. Merge once CI is green. If this changes another seat's contract, tag that seat's holder.
