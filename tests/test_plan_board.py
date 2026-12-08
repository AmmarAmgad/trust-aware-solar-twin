"""Tests for scripts/plan_board.py: the rules shared by the dashboard and AI agents."""

from __future__ import annotations

import datetime as dt
import importlib.util
import shutil
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("plan_board", ROOT / "scripts" / "plan_board.py")
pb = importlib.util.module_from_spec(_spec)
sys.modules["plan_board"] = pb
_spec.loader.exec_module(pb)

DAY = dt.date(2026, 1, 2)


@pytest.fixture
def board(tmp_path: Path) -> tuple[Path, dict]:
    """A copy of the committed plan with all progress cleared.

    The live board fills up as students claim and finish tasks, so tests must not depend on its
    owners, statuses or gate ticks: they start from a blank board and set up what they need.
    """
    data = tmp_path / "plan-data.js"
    shutil.copy(pb.DATA_FILE, data)
    plan = pb.load_plan(data)
    for task in plan["tasks"]:
        for key in ("owner", "status", "handoff"):
            task.pop(key, None)
    for phase in plan["phases"]:
        for item in phase.get("gate", []):
            item["done"] = False
    pb.save_plan(plan, data, today=DAY)
    return data, pb.load_plan(data)


def test_board_fixture_starts_blank(board: tuple[Path, dict]) -> None:
    _, plan = board
    assert not any(t.get(k) for t in plan["tasks"] for k in ("owner", "status", "handoff"))
    assert not any(item["done"] for p in plan["phases"] for item in p.get("gate", []))


def _finish(plan: dict, root: Path, task_id: str, owner: str = "Ammar") -> None:
    """Mark a task done the legal way: owner, handoff file, then done."""
    pb.assign(plan, task_id, owner)
    rel = pb.handoff_path(task_id)
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text("# handoff\n", encoding="utf-8")
    pb.set_status(plan, task_id, "done", root)


def test_committed_plan_is_valid() -> None:
    plan = pb.load_plan()
    assert pb.validate(plan) == []
    assert len(plan["tasks"]) == 56
    assert plan["meta"]["team"] == [
        "Ammar",
        "Megz",
        "Bondok",
        "Omar",
        "Asseel",
        "Tuqa",
        "Tasbih",
        "Mohamed",
    ]


def test_every_phase_has_one_task_per_person() -> None:
    """Decision 0009: one task per member in every phase; in P0–P5 task 8 is the hardware task."""
    plan = pb.load_plan()
    team = len(plan["meta"]["team"])
    for phase in plan["phases"]:
        ids = [t["id"] for t in plan["tasks"] if pb.phase_of(t["id"]) == phase["id"]]
        assert len(ids) == team
        if phase["id"] != "P6":  # P6 is all real hardware; its task 8 is the final report
            assert pb.get_task(plan, f"{phase['id']}.8")["track"] == "HW"


def test_every_task_has_an_output_and_feeds_the_plan() -> None:
    """Every task names its output, and every task before P6 is continued by a later task."""
    plan = pb.load_plan()
    for t in plan["tasks"]:
        assert t.get("output"), t["id"]
        if pb.phase_of(t["id"]) != "P6":
            assert pb.unlocks(plan, t["id"]), f"{t['id']} feeds no later task"


def test_round_trip_keeps_data_and_sets_date(board: tuple[Path, dict]) -> None:
    path, plan = board
    pb.save_plan(plan, path, today=DAY)
    again = pb.load_plan(path)
    assert again["meta"]["updated"] == "2026-01-02"
    assert again["tasks"] == plan["tasks"]
    assert path.read_text(encoding="utf-8").startswith("// Team plan board")


def test_assign_rejects_people_not_on_the_team(board: tuple[Path, dict]) -> None:
    _, plan = board
    with pytest.raises(pb.PlanError, match="not on the team"):
        pb.assign(plan, "P0.1", "Mallory")
    pb.assign(plan, "P0.1", "Tuqa")
    assert pb.get_task(plan, "p0.1")["owner"] == "Tuqa"
    pb.assign(plan, "P0.1", "-")
    assert "owner" not in pb.get_task(plan, "P0.1")


def test_start_needs_owner_and_finished_inputs(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    with pytest.raises(pb.PlanError, match="no owner"):
        pb.set_status(plan, "P0.3", "doing", tmp_path)
    pb.assign(plan, "P1.1", "Omar")
    with pytest.raises(pb.PlanError, match="waiting on P0.3"):
        pb.set_status(plan, "P1.1", "doing", tmp_path)
    _finish(plan, tmp_path, "P0.3")
    pb.set_status(plan, "P1.1", "doing", tmp_path)
    assert pb.state(plan, "P1.1") == "doing"


def test_same_phase_links_do_not_block(board: tuple[Path, dict], tmp_path: Path) -> None:
    """All tasks of a phase start together: a same-phase link is never waited for."""
    _, plan = board
    p14 = pb.get_task(plan, "P1.4")
    assert "P1.1" in p14["links"] and "P1.1" not in p14["deps"]
    _finish(plan, tmp_path, "P0.2")
    assert pb.state(plan, "P1.4") == "ready"
    assert "P1.4" in pb.linked(plan, "P1.1")


def test_one_task_per_person_per_phase(board: tuple[Path, dict]) -> None:
    _, plan = board
    pb.assign(plan, "P0.1", "Tuqa")
    with pytest.raises(pb.PlanError, match="already owns P0.1"):
        pb.assign(plan, "P0.2", "Tuqa")
    pb.assign(plan, "P1.1", "Tuqa")  # another phase is fine
    pb.assign(plan, "P0.1", "Tuqa")  # re-assigning the same task is fine
    pb.get_task(plan, "P0.2")["owner"] = "Tuqa"  # a hand edit is caught by validate
    assert any("already owns another task in P0" in e for e in pb.validate(plan))


def test_done_needs_the_handoff_file(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    pb.assign(plan, "P0.5", "Megz")
    with pytest.raises(pb.PlanError, match="docs/handoff/P0/P0.5.md"):
        pb.set_status(plan, "P0.5", "done", tmp_path)
    _finish(plan, tmp_path, "P0.5", "Megz")
    task = pb.get_task(plan, "P0.5")
    assert task["status"] == "done"
    assert task["handoff"] == "docs/handoff/P0/P0.5.md"


def test_ready_and_blocked_are_computed(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    assert pb.state(plan, "P0.3") == "ready"
    assert pb.state(plan, "P1.1") == "blocked"
    _finish(plan, tmp_path, "P0.3")
    assert pb.state(plan, "P1.1") == "ready"
    assert "P1.1" in pb.unlocks(plan, "P0.3")


def test_reopen_clears_status_and_handoff(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    _finish(plan, tmp_path, "P0.6")
    pb.set_status(plan, "P0.6", "todo", tmp_path)
    task = pb.get_task(plan, "P0.6")
    assert "status" not in task and "handoff" not in task


def test_cannot_unassign_a_task_in_progress(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    pb.assign(plan, "P0.1", "Asseel")
    pb.set_status(plan, "P0.1", "doing", tmp_path)
    with pytest.raises(pb.PlanError, match="in progress"):
        pb.assign(plan, "P0.1", None)


def test_validate_catches_cycles_and_forward_deps(board: tuple[Path, dict]) -> None:
    _, plan = board
    pb.get_task(plan, "P1.1")["deps"] = ["P1.2"]
    pb.get_task(plan, "P1.2")["deps"] = ["P1.1"]
    pb.get_task(plan, "P0.5")["deps"] = ["P1.1"]
    errors = pb.validate(plan)
    assert any("cycle" in e for e in errors)
    assert any("P0.5: depends on later task P1.1" in e for e in errors)
    assert any("P1.1: P1.2 is in the same phase; list it under links" in e for e in errors)


def test_validate_checks_links_and_branch_type(board: tuple[Path, dict]) -> None:
    _, plan = board
    pb.get_task(plan, "P1.4")["links"] = ["P0.2", "P1.4"]
    pb.get_task(plan, "P1.5")["type"] = "wip"
    errors = pb.validate(plan)
    assert any("P1.4: link P0.2 must be another task in the same phase" in e for e in errors)
    assert any("P1.4: link P1.4 must be another task in the same phase" in e for e in errors)
    assert any("P1.5: bad branch type 'wip'" in e for e in errors)


def test_branch_type() -> None:
    plan = pb.load_plan()
    assert pb.branch_type(pb.get_task(plan, "P0.4")) == "docs"
    assert pb.branch_type(pb.get_task(plan, "P0.8")) == "feat"
    assert pb.branch_type(pb.get_task(plan, "P5.2")) == "exp"
    assert pb.branch_type(pb.get_task(plan, "P2.6")) == "feat"


def test_save_refuses_an_invalid_plan(board: tuple[Path, dict]) -> None:
    path, plan = board
    before = path.read_text(encoding="utf-8")
    pb.get_task(plan, "P0.1")["owner"] = "Mallory"
    with pytest.raises(pb.PlanError, match="not saved"):
        pb.save_plan(plan, path, today=DAY)
    assert path.read_text(encoding="utf-8") == before


def test_apply_update_from_dashboard(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    pb.apply_update(plan, {"kind": "task", "id": "P0.1", "owner": "Bondok", "issue": 12}, tmp_path)
    pb.apply_update(plan, {"kind": "task", "id": "P0.1", "status": "doing"}, tmp_path)
    pb.apply_update(plan, {"kind": "gate", "phase": "P0", "index": 0, "done": True}, tmp_path)
    pb.apply_update(plan, {"kind": "contract", "id": "C1", "status": "frozen"}, tmp_path)
    task = pb.get_task(plan, "P0.1")
    assert (task["owner"], task["issue"], task["status"]) == ("Bondok", 12, "doing")
    assert plan["phases"][0]["gate"][0]["done"] is True
    assert plan["contracts"][0]["status"] == "frozen"
    with pytest.raises(pb.PlanError):
        pb.apply_update(plan, {"kind": "deps", "id": "P0.1"}, tmp_path)


def test_serve_reuses_a_running_board(monkeypatch: pytest.MonkeyPatch) -> None:
    """A second `serve --open` must open the running board, not start a rival server."""
    opened: list[str] = []
    monkeypatch.setattr(pb.webbrowser, "open", opened.append)
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert pb.already_serving(port)
        pb.serve(port, open_browser=True)  # returns at once instead of serving forever
    assert opened == [f"http://localhost:{port}"]
    assert not pb.already_serving(port)


@pytest.mark.parametrize(
    ("origin", "host", "ok"),
    [
        (None, "localhost:8765", True),
        ("http://localhost:8765", "localhost:8765", True),
        ("https://evil.example", "localhost:8765", False),
        ("http://localhost:9999", "localhost:8765", False),
        ("http://localhost:8765", None, False),
    ],
)
def test_same_origin_guard(origin: str | None, host: str | None, ok: bool) -> None:
    assert pb.same_origin(origin, host) is ok


def test_cli_check_and_show(capsys: pytest.CaptureFixture[str]) -> None:
    assert pb.main(["check"]) == 0
    assert "plan OK" in capsys.readouterr().out
    assert pb.main(["show", "P1.4"]) == 0
    out = capsys.readouterr().out
    assert "docs/handoff/P0/P0.2.md" in out and "unlocks: P2.1, P2.3" in out
    assert "same phase (work against the contract, join at the end): P1.1, P1.2, P1.3" in out
    assert "branch: feat/p1.4-" in out


def test_committed_markdown_view_is_in_sync() -> None:
    """docs/plan-tasks.md must match the board; CI fails otherwise (run plan_board.py export)."""
    assert pb.PLAN_MD.read_text(encoding="utf-8") == pb.render_markdown(pb.load_plan())


def test_save_rewrites_the_markdown_view(board: tuple[Path, dict], tmp_path: Path) -> None:
    path, plan = board
    md = tmp_path / "plan-tasks.md"
    pb.assign(plan, "P0.6", "Tasbih")
    pb.save_plan(plan, path, today=DAY, md_path=md)
    text = md.read_text(encoding="utf-8")
    assert "GENERATED" in text
    assert "| P0.6 | **Write the physics spec**" in text and "| Tasbih | 🟡 ready |" in text
