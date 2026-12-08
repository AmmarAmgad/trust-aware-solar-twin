"""Keeps the SRS traceable to the experiments (P0.1).

P0.1 is done when every feature of plan §2 has a requirement and every requirement has a metric
and an experiment. These tests keep that true when `docs/design/srs.md` or `docs/experiments.md`
is edited later: a requirement pointing at an experiment that does not exist, an experiment nobody
needs, or a traceability row that no longer matches its requirements fails CI. They parse the
markdown tables, so keep the table layout when editing.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRS = (ROOT / "docs" / "design" / "srs.md").read_text(encoding="utf-8")
EXPERIMENTS = (ROOT / "docs" / "experiments.md").read_text(encoding="utf-8")

REQ_ROW = re.compile(r"^\| ((?:N?FR)-[A-Z]{3}-\d\d) \|(.*)$", re.M)
FEATURE_ROW = re.compile(r"^\| F-(\d\d) \| .*?\| `([A-Z]{3})` \|", re.M)
TRACE_ROW = re.compile(r"^\| [^|]+ \| ((?:N?FR)-[A-Z]{3})-\d\d–\d\d \| [^|]+ \| ([^|]+) \|$", re.M)
SCENARIO_ROW = re.compile(r"^\| (\d+) \| [^|]+ \| [a-zA-Z]+ \|", re.M)


def experiments_in(cell: str) -> set[int]:
    """Expand `E-05–E-12, E-23` into {5, ..., 12, 23}."""
    found: set[int] = set()
    for first, last in re.findall(r"E-(\d+)(?:–E-(\d+))?", cell):
        found |= set(range(int(first), int(last or first) + 1))
    return found


def requirements() -> dict[str, list[str]]:
    """Requirement id -> its cells: requirement, verification, metric, experiments, source."""
    return {rid: [c.strip() for c in rest.split("|")][:5] for rid, rest in REQ_ROW.findall(SRS)}


SCENARIOS = {int(n) for n in SCENARIO_ROW.findall(EXPERIMENTS)}
REQS = requirements()


def test_tables_were_found() -> None:
    assert len(REQS) > 0
    assert len(SCENARIOS) > 0


def test_requirement_ids_are_unique() -> None:
    ids = [rid for rid, _ in REQ_ROW.findall(SRS)]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("rid", sorted(REQS))
def test_requirement_has_every_field(rid: str) -> None:
    text, verification, metric, experiments, source = REQS[rid]
    assert text and verification and metric and source
    assert experiments_in(experiments), f"{rid} has no experiment"


@pytest.mark.parametrize("rid", sorted(REQS))
def test_requirement_points_at_existing_experiments(rid: str) -> None:
    assert experiments_in(REQS[rid][3]) <= SCENARIOS


def test_every_feature_has_functional_requirements() -> None:
    areas = {rid.split("-")[1] for rid in REQS if rid.startswith("FR-")}
    features = FEATURE_ROW.findall(SRS)
    assert features
    assert [f"F-{n}" for n, area in features if area not in areas] == []


def test_every_experiment_answers_a_requirement() -> None:
    used = set().union(*(experiments_in(cells[3]) for cells in REQS.values()))
    assert sorted(SCENARIOS - used) == []


def test_traceability_table_matches_the_requirements() -> None:
    by_group: dict[str, set[int]] = {}
    for rid, cells in REQS.items():
        by_group.setdefault(rid.rsplit("-", 1)[0], set()).update(experiments_in(cells[3]))
    table = TRACE_ROW.findall(SRS.split("## 7. Traceability", 1)[1])
    assert {group for group, _ in table} == set(by_group)
    mismatched = [g for g, cell in table if experiments_in(cell) != by_group[g]]
    assert mismatched == []
