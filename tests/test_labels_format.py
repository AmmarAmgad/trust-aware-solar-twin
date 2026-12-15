"""Checks the C5 labels draft: the example in labels/README.md follows the format it documents.

The README is the contract (C5, owner P0.5); P1.3 writes files in this format. Keeping the example
under test means the documented fields, order and serialisation cannot drift apart silently.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "labels" / "README.md"

RUN_FIELDS = ["record", "c5", "experiment", "config", "seed", "git_commit"]
EVENT_FIELDS = [
    "record",
    "event_id",
    "kind",
    "type",
    "site_id",
    "device_id",
    "start",
    "end",
    "params",
]
SITES = {"cairo", "aswan", "alexandria"}
FAULT_TYPES = {"dust", "shading", "series_resistance", "sensor"}  # C14 faults
NODES = {"main", "reference"}


def _example_lines() -> list[str]:
    blocks = re.findall(r"```jsonl\n(.*?)```", README.read_text(encoding="utf-8"), re.S)
    assert len(blocks) == 1, "labels/README.md must hold exactly one ```jsonl example"
    return blocks[0].splitlines()


def _table_fields(heading: str) -> list[str]:
    """Field names of the table that follows the paragraph starting with `heading`."""
    text = README.read_text(encoding="utf-8")
    section = text.split(heading, 1)[1]
    rows = re.findall(r"^\| `([a-z_0-9]+)` \|", section.split("\n\n", 2)[1], re.M)
    return rows


@pytest.fixture(scope="module")
def records() -> list[dict]:
    return [json.loads(line) for line in _example_lines()]


def test_documented_tables_match_the_checked_fields():
    assert _table_fields("**Line 1 is the run record**") == RUN_FIELDS
    assert _table_fields("**Every other line is an event record**") == EVENT_FIELDS


def test_every_line_is_canonical_compact_json():
    for line in _example_lines():
        record = json.loads(line)
        assert line == json.dumps(record, ensure_ascii=False, separators=(",", ":"))


def test_first_line_is_the_run_record(records):
    run = records[0]
    assert list(run) == RUN_FIELDS
    assert run["record"] == "run"
    assert run["c5"] == "draft-2"
    assert isinstance(run["seed"], int)
    assert re.fullmatch(r"[0-9a-f]{40}", run["git_commit"])
    assert all(r["record"] == "event" for r in records[1:])


def test_events_have_the_documented_fields_and_values(records):
    events = records[1:]
    assert events
    for ev in events:
        assert list(ev) == EVENT_FIELDS
        assert ev["kind"] in {"fault", "attack"}
        if ev["kind"] == "fault":
            assert ev["type"] in FAULT_TYPES
        assert ev["site_id"] in SITES
        assert ev["device_id"] in NODES
        assert isinstance(ev["start"], int)  # ms UTC (O1)
        assert ev["end"] is None or ev["end"] >= ev["start"]
        assert isinstance(ev["params"], dict)
    assert len({ev["event_id"] for ev in events}) == len(events)


def test_events_are_sorted_by_start_then_id(records):
    events = records[1:]
    assert events == sorted(events, key=lambda ev: (ev["start"], ev["event_id"]))
