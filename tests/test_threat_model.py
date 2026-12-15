"""Keeps `docs/threat-model.md` complete and traceable (P0.4).

P0.4 is done when every attack maps to a security requirement and an experiment. These tests keep
that true when the threat model, the SRS, the experiments or the plan is edited later. They also
recompute each risk level from its impact and ease, so a ranking cannot be changed by feel, and
check that every way into the system is covered or says why not. They parse the markdown tables,
so keep the table layout when editing.
"""

import re
from pathlib import Path

import pytest

from trusttwin.common.message import REJECT_REASONS

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "docs" / "threat-model.md").read_text(encoding="utf-8")
SRS = (ROOT / "docs" / "design" / "srs.md").read_text(encoding="utf-8")
EXPERIMENTS = (ROOT / "docs" / "experiments.md").read_text(encoding="utf-8")
TASKS = (ROOT / "docs" / "plan-tasks.md").read_text(encoding="utf-8")

ATTACK_COLUMNS = [
    "id", "attack", "by", "entry", "stride", "impact", "ease", "risk", "srs", "exps", "left",
]  # fmt: skip
STRIDE = "STRIDE"
LEVELS = {1: "Low", 2: "Low", 3: "Medium", 4: "Medium", 6: "High", 9: "Critical"}
# The areas the task's description names; more are allowed.
REQUIRED_AREAS = {"NET", "BRK", "FRG", "DEV", "API", "AST", "FED"}


def section(title: str) -> str:
    """The text under the heading `title`, up to the next heading of the same level or higher."""
    level = title.split(" ")[0]
    match = re.search(rf"^{re.escape(title)}\n(.*?)(?=^#{{1,{len(level)}}} |\Z)", DOC, re.M | re.S)
    assert match, f"section {title!r} not found"
    return match.group(1)


def rows(pattern: str, text: str = DOC) -> list[list[str]]:
    """Cells of every table row of `text` whose first cell matches `pattern`."""
    lines = re.findall(rf"^\| {pattern} \|.*\|$", text, re.M)
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]


ATTACK_ID = r"T-[A-Z]{3}-\d\d"
ATTACK_ROWS = rows(ATTACK_ID, section("## Attack catalogue"))
ATTACKS = {r[0]: dict(zip(ATTACK_COLUMNS, r, strict=False)) for r in ATTACK_ROWS}
REQUIREMENT_ROWS = rows(r"SR-\d\d")
REQUIREMENTS = {r[0]: r for r in REQUIREMENT_ROWS}
ATTACKERS = {r[0] for r in rows(r"A\d+")}
ENTRY_POINTS = {r[0] for r in rows(r"X\d+") if len(r) == 4}
COVERAGE = {r[0]: r for r in rows(r"X\d+") if len(r) == 8}
FINDINGS = rows(r"D-\d\d")

SCENARIOS = {int(n) for n in re.findall(r"^\| (\d+) \|", EXPERIMENTS, re.M)}
SRS_IDS = set(re.findall(r"^\| ((?:N?FR)-[A-Z]{3}-\d\d) \|", SRS, re.M))
TASK_IDS = set(re.findall(r"^\| (P\d\.\d) \|", TASKS, re.M))


def test_tables_were_found() -> None:
    assert ATTACKS and REQUIREMENTS and ATTACKERS and ENTRY_POINTS and COVERAGE and FINDINGS
    assert SCENARIOS and SRS_IDS and TASK_IDS


def test_ids_are_unique() -> None:
    for table in (ATTACK_ROWS, REQUIREMENT_ROWS, FINDINGS):
        ids = [r[0] for r in table]
        assert len(ids) == len(set(ids))


def test_every_area_the_task_names_has_attacks() -> None:
    assert REQUIRED_AREAS <= {attack_id.split("-")[1] for attack_id in ATTACKS}


@pytest.mark.parametrize("attack_id", sorted(ATTACKS))
def test_attack_maps_to_a_requirement_and_an_experiment(attack_id: str) -> None:
    attack = ATTACKS[attack_id]
    assert list(attack) == ATTACK_COLUMNS and all(attack.values()), f"{attack_id}: empty cell"
    needed = set(attack["srs"].split(", "))
    assert needed <= set(REQUIREMENTS), f"{attack_id}: unknown {needed - set(REQUIREMENTS)}"
    experiments = attack["exps"].split(", ")
    assert all(re.fullmatch(r"E-\d\d", e) for e in experiments), f"{attack_id}: no experiment"
    assert {int(e[2:]) for e in experiments} <= SCENARIOS
    assert set(attack["by"].split(", ")) <= ATTACKERS
    assert set(attack["entry"].split(", ")) <= ENTRY_POINTS
    assert set(attack["stride"]) <= set(STRIDE)


@pytest.mark.parametrize("attack_id", sorted(ATTACKS))
def test_risk_follows_from_impact_and_ease(attack_id: str) -> None:
    attack = ATTACKS[attack_id]
    assert {attack["impact"], attack["ease"]} <= {"1", "2", "3"}
    assert attack["risk"] == LEVELS[int(attack["impact"]) * int(attack["ease"])]
    assert attack["left"].split(":")[0] in {"Low", "Medium", "High"}


@pytest.mark.parametrize("requirement_id", sorted(REQUIREMENTS))
def test_requirement_is_owned_linked_and_used(requirement_id: str) -> None:
    _, statement, built_by, srs = REQUIREMENTS[requirement_id]
    assert statement
    assert set(built_by.split(", ")) <= TASK_IDS
    assert srs == "new" or set(srs.split(", ")) <= SRS_IDS
    used = {s for a in ATTACKS.values() for s in a["srs"].split(", ")}
    assert requirement_id in used, f"{requirement_id} answers no attack"


def test_coverage_table_matches_the_catalogue() -> None:
    """Each cell counts the attacks on that entry point; an empty one is explained in the text."""
    assert set(COVERAGE) == ENTRY_POINTS
    for entry, row in COVERAGE.items():
        here = [a for a in ATTACKS.values() if entry in a["entry"].split(", ")]
        assert here, f"{entry} has no attack"
        counts = [sum(letter in a["stride"] for a in here) for letter in "STRIDE"]
        assert row[2:] == [str(n) if n else "–" for n in counts], entry
        for letter, n in zip("STRIDE", counts, strict=True):
            assert n or f"**{entry} {letter}:**" in DOC, f"{entry} {letter}: empty, no reason"


def test_findings_name_their_attacks_and_owners() -> None:
    for finding in FINDINGS:
        assert len(finding) == 6 and all(finding)
        assert set(re.findall(ATTACK_ID, finding[3])) <= set(ATTACKS)
        assert set(finding[5].split(", ")) <= TASK_IDS


def test_summaries_match_the_catalogue() -> None:
    critical = {r[0] for r in rows(ATTACK_ID, section("### Build these defences first"))}
    assert critical == {i for i, a in ATTACKS.items() if a["risk"] == "Critical"}
    dangerous = {r[0] for r in rows(ATTACK_ID, section("## What stays dangerous"))}
    assert dangerous == {i for i, a in ATTACKS.items() if a["left"].startswith("High")}

    summary = " ".join(section("## Summary").split())
    count = {level: sum(a["risk"] == level for a in ATTACKS.values()) for level in LEVELS.values()}
    assert (
        f"**{len(ATTACKS)} attacks in {len({i.split('-')[1] for i in ATTACKS})} areas**" in summary
    )
    assert (
        f"{count['Critical']} are critical, {count['High']} high, "
        f"{count['Medium']} medium and {count['Low']} low risk"
    ) in summary
    assert f"**{len(REQUIREMENTS)} security requirements**" in summary
    assert f"**{len(FINDINGS)} problems in the current design**" in summary


def test_reject_reasons_named_in_the_requirements_are_the_real_ones() -> None:
    """A requirement that says "rejected as `x`" must name a reason the Verifier can give (C1).

    SR-05 once said `timestamp_out_of_window`, a name P1.5 had already replaced with `stale` and
    `future`; a requirement naming a reason nobody raises cannot be tested.
    """
    named = re.findall(r"rejected as ((?:`[a-z_]+`(?: or )?)+)", DOC)
    reasons = {r for group in named for r in re.findall(r"`([a-z_]+)`", group)}
    assert reasons, "no 'rejected as `reason`' found: did the wording change?"
    assert reasons <= set(REJECT_REASONS), sorted(reasons - set(REJECT_REASONS))
