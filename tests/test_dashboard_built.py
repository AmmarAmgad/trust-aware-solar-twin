"""Keeps the dashboard section "What we built" in step with the plan and the repo.

docs/dashboard/built-data.js holds only what the plan does not know: the diagram and what each
finished task did. These tests fail when an id in it does not exist, when a finished task has no
entry, or when a file it points at is gone.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
BUILT_PATH = "docs/dashboard/built-data.js"
TASK_FIELDS = ("result", "did", "proof", "files")


def load(path: str, name: str) -> dict[str, Any]:
    """The JSON object assigned to `window.<name>` in a dashboard data file."""
    text = (ROOT / path).read_text(encoding="utf-8")
    body = text.split(f"\nwindow.{name} =", 1)[1].strip().removesuffix(";")
    return json.loads(body)


def missing_details(plan: dict[str, Any], built: dict[str, Any]) -> list[str]:
    """One message per finished task whose entry is absent or incomplete."""
    problems = []
    for task in plan["tasks"]:
        if task.get("status") != "done":
            continue
        entry = built["tasks"].get(task["id"], {})
        absent = [field for field in TASK_FIELDS if not entry.get(field)]
        if absent:
            problems.append(
                f'{task["id"]} "{task["title"]}" is done but has no {", ".join(absent)}: '
                f'edit {BUILT_PATH} and complete its entry under "tasks" '
                f"(copy the shape of P1.5's, take the facts from the task's handoff)"
            )
    return problems


PLAN = load("docs/dashboard/plan-data.js", "PLAN")
BUILT = load(BUILT_PATH, "BUILT")
TASK_IDS = {task["id"] for task in PLAN["tasks"]}
COMPONENTS = {c["id"]: c for c in BUILT["components"]}


def test_every_done_task_has_its_details() -> None:
    problems = missing_details(PLAN, BUILT)
    assert not problems, "\n" + "\n".join(problems)


def test_the_message_names_the_task_and_the_file_to_edit() -> None:
    plan = {"tasks": [{"id": "P9.9", "title": "Example", "status": "done"}]}
    (message,) = missing_details(plan, {"tasks": {}})
    assert "P9.9" in message
    assert BUILT_PATH in message
    assert not missing_details({"tasks": [{"id": "P9.9", "title": "Example"}]}, {"tasks": {}})


def test_every_task_id_exists() -> None:
    used = set(BUILT["tasks"]) | set(BUILT["wholeSystem"])
    for component in BUILT["components"]:
        used |= set(component["builtBy"]) | set(component["alsoFrom"])
    used |= {arrow["needs"] for arrow in BUILT["arrows"] if "needs" in arrow}
    for phase in BUILT["phases"].values():
        texts = phase.get("before", []) + phase.get("after", [])
        used |= {text["until"] for text in texts if isinstance(text, dict)}
    assert not used - TASK_IDS, f"{BUILT_PATH} names tasks that are not in the plan"
    assert set(BUILT["phases"]) <= {phase["id"] for phase in PLAN["phases"]}


def test_every_component_and_arrow_id_exists() -> None:
    assert len(COMPONENTS) == len(BUILT["components"]), "two components share an id"
    arrows = {arrow["id"] for arrow in BUILT["arrows"]}
    assert len(arrows) == len(BUILT["arrows"]), "two arrows share an id"
    for arrow in BUILT["arrows"]:
        assert {arrow["from"], arrow["to"]} <= set(COMPONENTS), arrow["id"]
    assert {step["arrow"] for step in BUILT["steps"]} <= arrows


def test_every_component_is_complete() -> None:
    places = {(c["col"], c["row"]) for c in BUILT["components"]}
    assert len(places) == len(COMPONENTS), "two components sit in the same place"
    for component in BUILT["components"]:
        assert component["builtBy"], component["id"]
        assert not set(component["builtBy"]) & set(component["alsoFrom"]), component["id"]
        for field in ("name", "what", "gets", "gives", "icon"):
            assert component[field], f"{component['id']}: {field}"


def test_whole_system_tasks_have_no_box() -> None:
    boxed = {t for c in BUILT["components"] for t in c["builtBy"] + c["alsoFrom"]}
    assert not boxed & set(BUILT["wholeSystem"])


def test_the_broker_reaches_the_verifier_only_with_p2_2() -> None:
    # The verifier has no MQTT subscriber (docs/handoff/P1/P1.5.md), though both ends exist.
    (arrow,) = [a for a in BUILT["arrows"] if a["id"] == "brk-ver"]
    assert arrow["needs"] == "P2.2"


@pytest.mark.parametrize("owner", [*BUILT["tasks"], *COMPONENTS])
def test_files_exist(owner: str) -> None:
    files = (BUILT["tasks"].get(owner) or COMPONENTS[owner])["files"]
    for path in files:
        assert (ROOT / path).exists(), f"{owner} in {BUILT_PATH} points at {path}"


def test_nothing_from_the_plan_is_copied() -> None:
    # Titles, owners, status and dependencies must keep coming from plan-data.js.
    for task_id, entry in BUILT["tasks"].items():
        assert set(entry) == set(TASK_FIELDS), task_id


def test_the_page_loads_the_data_after_the_plan() -> None:
    html = (ROOT / "docs" / "dashboard" / "index.html").read_text(encoding="utf-8")
    plan, built = '<script src="plan-data.js">', '<script src="built-data.js">'
    assert html.index(plan) < html.index(built)
    assert '["flow", "Phase flow"], ["built", "What we built"]' in html
