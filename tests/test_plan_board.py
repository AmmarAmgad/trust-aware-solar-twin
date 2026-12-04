"""Tests for scripts/plan_board.py: the rules shared by the dashboard and AI agents."""

from __future__ import annotations

import datetime as dt
import importlib.util
import shutil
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
    data = tmp_path / "plan-data.js"
    shutil.copy(pb.DATA_FILE, data)
    return data, pb.load_plan(data)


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
    assert len(plan["tasks"]) == 49
    assert plan["meta"]["team"] == ["Ammar", "Megz", "Bondok", "Omar", "Asseel", "Tuqa", "Tasbih"]


def test_every_phase_has_seven_tasks() -> None:
    plan = pb.load_plan()
    for phase in plan["phases"]:
        assert sum(pb.phase_of(t["id"]) == phase["id"] for t in plan["tasks"]) == 7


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
        pb.set_status(plan, "P0.1", "doing", tmp_path)
    pb.assign(plan, "P0.2", "Omar")
    with pytest.raises(pb.PlanError, match="waiting on P0.1"):
        pb.set_status(plan, "P0.2", "doing", tmp_path)
    _finish(plan, tmp_path, "P0.1")
    pb.set_status(plan, "P0.2", "doing", tmp_path)
    assert pb.state(plan, "P0.2") == "doing"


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
    assert pb.state(plan, "P0.1") == "ready"
    assert pb.state(plan, "P0.2") == "blocked"
    _finish(plan, tmp_path, "P0.1")
    assert pb.state(plan, "P0.2") == "ready"
    assert "P0.2" in pb.unlocks(plan, "P0.1")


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
    pb.get_task(plan, "P0.1")["deps"] = ["P0.2"]
    pb.get_task(plan, "P0.5")["deps"] = ["P1.1"]
    errors = pb.validate(plan)
    assert any("cycle" in e for e in errors)
    assert any("P0.5: depends on later task P1.1" in e for e in errors)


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


def test_pr_link_set_and_cleared(board: tuple[Path, dict], tmp_path: Path) -> None:
    _, plan = board
    pb.apply_update(plan, {"kind": "task", "id": "P0.1", "pr": 15}, tmp_path)
    assert pb.get_task(plan, "P0.1")["pr"] == 15
    pb.apply_update(plan, {"kind": "task", "id": "P0.1", "pr": ""}, tmp_path)
    assert "pr" not in pb.get_task(plan, "P0.1")
    with pytest.raises(pb.PlanError, match="positive"):
        pb.set_pr(plan, "P0.1", 0)


def test_validate_rejects_bad_issue_or_pr(board: tuple[Path, dict]) -> None:
    _, plan = board
    pb.get_task(plan, "P0.1")["pr"] = "15"
    pb.get_task(plan, "P0.2")["issue"] = -3
    errors = pb.validate(plan)
    assert "P0.1: pr must be a positive number, not '15'" in errors
    assert "P0.2: issue must be a positive number, not -3" in errors


def test_cli_pr_links_and_clears(
    board: tuple[Path, dict], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point the CLI at the temporary copy so the committed board is never touched.
    path, _ = board
    real_load, real_save = pb.load_plan, pb.save_plan
    md = tmp_path / "plan-tasks.md"
    monkeypatch.setattr(pb, "load_plan", lambda p=path: real_load(p))
    monkeypatch.setattr(pb, "save_plan", lambda plan, **_: real_save(plan, path, DAY, md))
    assert pb.main(["pr", "P0.1", "15"]) == 0
    assert pb.get_task(real_load(path), "P0.1")["pr"] == 15
    assert pb.main(["pr", "P0.1", "abc"]) == 2
    assert pb.main(["pr", "P0.1", "-"]) == 0
    assert "pr" not in pb.get_task(real_load(path), "P0.1")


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
    assert "docs/handoff/P1/P1.3.md" in out and "unlocks: P2.1, P2.3" in out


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
    assert "| P0.6 | **Physics spec**" in text and "| Tasbih | 🟡 ready |" in text
