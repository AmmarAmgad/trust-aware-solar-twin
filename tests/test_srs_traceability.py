"""Keeps the SRS traceable to the components, contracts and experiments (P0.1, gate P0).

P0.1 is done when every feature of plan §2 has a requirement and every requirement has a metric
and an experiment; gate P0 asks for requirement -> component -> contract -> experiment with no
gaps. These tests keep that true when `docs/design/srs.md`, `docs/experiments.md` or the contract
list in `docs/plan-tasks.md` is edited later: a requirement pointing at an experiment that does not
exist, an experiment nobody needs, a traceability row that no longer matches its requirements, its
feature's component or the contract list, or a contract no feature uses fails CI. They parse the
markdown tables, so keep the table layout when editing.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRS = (ROOT / "docs" / "design" / "srs.md").read_text(encoding="utf-8")
EXPERIMENTS = (ROOT / "docs" / "experiments.md").read_text(encoding="utf-8")
TASKS = (ROOT / "docs" / "plan-tasks.md").read_text(encoding="utf-8")

REQ_ROW = re.compile(r"^\| ((?:N?FR)-[A-Z]{3}-\d\d) \|(.*)$", re.M)
FEATURE_ROW = re.compile(r"^\| F-(\d\d) \| .*?\| `([A-Z]{3})` \|", re.M)
# Experiments are the last cell; §7.1 has component and contracts between, §7.2 only the metrics.
TRACE_ROW = re.compile(
    r"^\| [^|]+ \| ((?:N?FR)-[A-Z]{3})-\d\d–\d\d \|(?: [^|]+ \|){1,3} ([^|]+) \|$", re.M
)
# §3: | F-01 | description | `SIM` | component | tasks |
INVENTORY_ROW = re.compile(r"^\| (F-\d\d) \| [^|]+ \| `[A-Z]{3}` \| ([^|]+) \| [^|]+ \|$", re.M)
# §7.1: | F-01 name | FR-SIM-01–05 | component | contracts | metrics | experiments |
FEATURE_TRACE_ROW = re.compile(
    r"^\| (F-\d\d) [^|]+ \| FR-[A-Z]{3}-\d\d–\d\d \| ([^|]+) \| ([^|]+) \| [^|]+ \| [^|]+ \|$", re.M
)
CONTRACT_ROW = re.compile(
    r"^\| (C\d+) \| [^|]+ \| [^|]+ \| [^|]+ \| [^|]+ \| [^|]+ \| [^|]+ \|$", re.M
)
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


CONTRACTS = set(CONTRACT_ROW.findall(TASKS))
FEATURE_TRACE = {
    fid: (component.strip(), cell.strip())
    for fid, component, cell in FEATURE_TRACE_ROW.findall(
        SRS.split("### 7.1", 1)[1].split("###")[0]
    )
}


def contracts_in(cell: str) -> set[str]:
    """`C1, C2, C16` -> {"C1", "C2", "C16"}; `—` (no contract) -> an empty set."""
    return set(re.findall(r"\bC\d+\b", cell))


def test_every_feature_is_in_the_feature_trace_table() -> None:
    assert len(CONTRACTS) >= 17
    features = {fid for fid, _ in INVENTORY_ROW.findall(SRS)}
    assert sorted(features - set(FEATURE_TRACE)) == []


def test_feature_trace_component_matches_the_inventory() -> None:
    inventory = {fid: component.strip() for fid, component in INVENTORY_ROW.findall(SRS)}
    assert [f for f, (component, _) in FEATURE_TRACE.items() if component != inventory[f]] == []


def test_feature_trace_names_only_existing_contracts() -> None:
    for fid, (_, cell) in FEATURE_TRACE.items():
        assert cell == "—" or contracts_in(cell), f"{fid}: write the contracts or —"
        assert contracts_in(cell) <= CONTRACTS, f"{fid}: {sorted(contracts_in(cell) - CONTRACTS)}"


def test_every_contract_serves_a_feature() -> None:
    used = set().union(*(contracts_in(cell) for _, cell in FEATURE_TRACE.values()))
    assert sorted(CONTRACTS - used, key=lambda c: int(c[1:])) == []


THREAT_MODEL = (ROOT / "docs" / "threat-model.md").read_text(encoding="utf-8")
# | SR-07 | requirement | built by | NFR-SEC-08 |
SR_ROW = re.compile(r"^\| (SR-\d\d) \| [^|]+ \| [^|]+ \| ([^|]+) \|$", re.M)


def test_every_threat_model_requirement_has_an_srs_requirement() -> None:
    """The threat model's security requirements are part of the SRS (gate P0: no gaps)."""
    rows = dict(SR_ROW.findall(THREAT_MODEL))
    assert rows
    assert sorted(sr for sr, srs in rows.items() if srs.strip() == "new") == []


def test_srs_rows_from_the_threat_model_point_back_to_it() -> None:
    """An SRS row whose Source is `threat model SR-nn` is the one that SR names, and vice versa."""
    named = {sr: srs.strip() for sr, srs in SR_ROW.findall(THREAT_MODEL)}
    for rid, cells in REQS.items():
        for sr in re.findall(r"threat model (SR-\d\d)", cells[4]):
            assert rid in named[sr].split(", "), f"{rid} says it is {sr}, which names {named[sr]}"
