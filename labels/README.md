# Labels (contract C5, draft)

Ground truth for injected faults and attacks.

**Detectors never read labels.** The gateway, twin, CUSUM, classifiers and trust score must not open anything here
or any labels file (hard rule 1, NFR-DAT-01). Labels are joined with detector output only at evaluation time, in
`experiments/`. The simulator writes faults to its output and the ground truth to a separate labels file, never
into device data (FR-SIM-04).

- **Contract:** C5 Labels format · **owner** P0.5 → P1.3 · **used by** P2.4, P3.1, P3.8, P4.7 · **status: draft**.
- Draft: it may change with a note to the tasks above. Items marked **OPEN** belong to other tasks and are decided
  at the end-of-phase join or by their owners, not here. Names marked *provisional* hold a place until then.

## Format: JSON Lines

One labels file per run, JSON Lines (one JSON object per line), UTF-8, `\n` line endings. File name
`<experiment>.labels.jsonl`, where `<experiment>` is the run's C14 `experiment` id. Where the file is written is
**OPEN (O5)**.

**Line 1 is the run record**: which run these labels belong to (NFR-REP-02).

| Field | Type | Meaning |
|---|---|---|
| `record` | `"run"` | Record type. |
| `c5` | string | Version of this format; `"draft-1"` for this draft. |
| `experiment` | string | C14 `experiment` id. |
| `config` | string | Path of the config file, relative to the repo root (for example `experiments/configs/exp01-dust.yaml`). |
| `seed` | integer | C14 `seed`. |
| `git_commit` | string | Full 40-character commit the run was made from. |

**Every other line is an event record**: one injected fault or attack.

| Field | Type | Meaning |
|---|---|---|
| `record` | `"event"` | Record type. |
| `event_id` | string | Unique within the file. |
| `kind` | `"fault"` or `"attack"` | Which C14 list the event comes from (`faults` or `attacks`). |
| `type` | string | The C14 entry's `type`, unchanged (faults: `dust`, `shading`, `series_resistance`, `sensor`; attack type names are fixed by P2.3). |
| `site_id` | string | `cairo`, `aswan` or `alexandria` (C14 `sites`, the C1 draft's `site_id` values). |
| `device_id` | string | *Provisional name* (**OPEN O2**): which node is affected, `main` or `reference`. |
| `start` | number | *Provisional unit* (**OPEN O1**): seconds from the start of the run, like C14 `start_s`. |
| `end` | number or `null` | Same unit as `start`. `null` = lasts until the end of the run (for example dust). |
| `params` | object | Every other key of the C14 entry, copied unchanged (**OPEN O3**: the names are fixed by P2.4 and P2.3). |

**Rules**

- **No label means clean.** For each `site_id` and node, any time of the run not covered by an event of that
  node is clean (no fault, no attack). False-positive rates count clean windows this way, so a run must label every
  fault and attack it injects.
- **Byte-for-byte reproducible.** The same config, seed and commit give the same file: fields in the order of the
  tables above, compact JSON (Python: `json.dumps(record, ensure_ascii=False, separators=(",", ":"))`), the run
  record first, then events sorted by `start`, then `event_id`.
- Labels hold ground truth only: never keys, readings or detector output.

### Example

A run with dust on Cairo's main panel from the start, a 30-minute shading of Aswan's main panel at noon, and a
replay attack on Cairo's main node (the entries of `experiments/configs/_example.yaml`):

```jsonl
{"record":"run","c5":"draft-1","experiment":"example","config":"experiments/configs/_example.yaml","seed":42,"git_commit":"0123456789abcdef0123456789abcdef01234567"}
{"record":"event","event_id":"f1","kind":"fault","type":"dust","site_id":"cairo","device_id":"main","start":0,"end":null,"params":{"rate_per_day":0.005}}
{"record":"event","event_id":"a1","kind":"attack","type":"replay","site_id":"cairo","device_id":"main","start":3600,"end":4200,"params":{"delay_s":10,"rate_cap_per_s":1}}
{"record":"event","event_id":"f2","kind":"fault","type":"shading","site_id":"aswan","device_id":"main","start":43200,"end":45000,"params":{"loss":0.4,"reference_also":false}}
```

`tests/test_labels_format.py` checks this example against the tables and rules above; update both together.

Reading a file at evaluation time, in `experiments/` only:

```python
import json
from pathlib import Path

lines = Path(path).read_text(encoding="utf-8").splitlines()
run, events = json.loads(lines[0]), [json.loads(line) for line in lines[1:]]
```

## OPEN: decided by other tasks

| # | Question | Why it is open | Decided by |
|---|---|---|---|
| O1 | Time basis of `start` / `end`: seconds from run start (as C14) or absolute simulated timestamps | Labels must join with detector output, whose time follows the C1 `ts` rule and the Clock interface, both still TBD | P0.3 (C1), P0.7 (C3 Clock); checked at the P0 join, built by P1.3 |
| O2 | Name of the node field: C1's `device_id` or C14's `panel` (faults) / `node` (attacks) | C1 and C14 use different names for the same thing; labels must match what detector output carries | P0.3 (C1) and P0.1 (C14) |
| O3 | Names inside `params` | C14 says its fault and attack parameter names are examples | P2.4 (faults), P2.3 (attacks) |
| O4 | Per-message ground truth for attacks | Attack detection rate, reject-cause accuracy and forgery miss rate count attack *messages*; an event interval does not say which messages were the attacker's. Either C5 gets message-level records, or the attacker's run log (FR-ATK-03: every message sent) is joined at evaluation. Also open: who writes attack events | P2.3 (attacker), P4.7 (runner) |
| O5 | Where labels files are written: `labels/` (wording of `experiments/README.md`) or `experiments/runs/<run>/` (gitignored, next to the run's output) | Generated files in `labels/` would be committable; run output belongs with the run | P1.3, P4.7 |
| O6 | Shading with `reference_also: true`: one event, or one per affected node | One event keeps the config's shape; one per node makes "no label means clean" per node literal | P2.4 |
