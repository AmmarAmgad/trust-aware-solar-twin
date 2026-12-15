"""The run's labels file (contract C5, `labels/README.md`): ground truth, kept apart from readings.

A clean day injects nothing, and in C5 "no label means clean", so the file holds only the run record
that says which experiment, config, seed and commit the (empty) ground truth belongs to. P2.4 adds
event records for faults in the same file. Detectors never open it (hard rule 1); only the
experiment runner joins it with detector output, at evaluation time.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

C5_VERSION = "draft-2"
_COMMIT = re.compile(r"[0-9a-f]{40}")


def labels_path(out_dir: Path, experiment: str) -> Path:
    """`<out_dir>/<experiment>.labels.jsonl`: the C5 file name, in the run's folder (C5 O5)."""
    return Path(out_dir) / f"{experiment}.labels.jsonl"


def run_record(experiment: str, config: str, seed: int, git_commit: str) -> dict[str, object]:
    if not _COMMIT.fullmatch(git_commit):
        raise ValueError("git_commit must be a full 40-character lowercase hex commit")
    return {
        "record": "run",
        "c5": C5_VERSION,
        "experiment": experiment,
        "config": config,
        "seed": seed,
        "git_commit": git_commit,
    }


def write_labels(path: Path, run: dict[str, object], events: list[dict[str, object]]) -> None:
    """Canonical compact JSON, run record first, events sorted by start then id (C5 rules)."""
    ordered = sorted(events, key=lambda ev: (ev["start"], ev["event_id"]))
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in [run, *ordered]]
    Path(path).write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
