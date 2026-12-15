"""Read and update the team's plan board (docs/dashboard/plan-data.js).

The board is the one place where the team and AI agents see who owns which task, what is done and
which handoff to read. Everyone changes it through this script, so the rules are the same whether
a student uses the dashboard or tells an agent:

    uv run python scripts/plan_board.py serve --open       # dashboard with editable dropdowns
    uv run python scripts/plan_board.py ready              # tasks whose inputs are all done
    uv run python scripts/plan_board.py show P1.3          # one task, its inputs and handoffs
    uv run python scripts/plan_board.py affected P1.3      # finished work that affects P1.3
    uv run python scripts/plan_board.py assign P1.3 Ammar  # pick a task (use - to unassign)
    uv run python scripts/plan_board.py start P1.3 --owner Ammar
    uv run python scripts/plan_board.py done P1.3          # needs docs/handoff/P1/P1.3.md
    uv run python scripts/plan_board.py check              # plan valid, plan-tasks.md in sync
    uv run python scripts/plan_board.py export             # regenerate docs/plan-tasks.md
    uv run python scripts/plan_board.py inbox              # your messages: received and sent
    uv run python scripts/plan_board.py inbox read 71      # one message and the files it names

The data file is JSON wrapped as `window.PLAN = {...};` so the dashboard also opens straight
from disk (file://) in read-only mode. Changes are local until committed: put the board change
in the same PR as the work.

Two kinds of links between tasks (decision 0009):

- `deps`: tasks in an earlier phase whose output this task builds on. A task can start only
  when all of them are done, and their handoffs are what its owner reads first.
- `links`: tasks in the same phase. All tasks of a phase start together, so these are not
  waited for: the task works against the agreed contract or a fixture, and the owners join the
  real parts at the end of the phase.

Each person owns at most one task per phase, so the eight tasks of a phase go to eight people.

Finished work can matter to tasks that neither wait for it nor list it as an input. When a task is
marked done, the task and contract ids that start the lines of its handoff's "For the next tasks"
section are stored as `affects`. `show` and `affected` then list, for any task, the done tasks that
affect it (a same-phase link, a contract it owns or uses, or being named in the handoff), so the
owner reads those handoffs without anyone having to pass the message on.

Every save also regenerates docs/plan-tasks.md, the readable Markdown view of the same data, so the
written plan and the dashboard never disagree. CI runs `check` to catch a stale copy.

The inbox (`inbox` commands, the bell on the local dashboard) hands work from one teammate to
another. A message is a GitHub issue labelled `inbox` and assigned to its recipient, so it always
has a link, GitHub emails the recipient too, and it is done when the PR that says `Closes #<n>`
merges: nobody ticks it by hand. The repo is public, so a message is as public as any issue; the
online dashboard shows only that the inbox is for the project's developers. Only messages sent by
and to people in the team table of docs/workflow.md are shown.
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BOARD_DIR = ROOT / "docs" / "dashboard"
DATA_FILE = BOARD_DIR / "plan-data.js"
PLAN_MD = ROOT / "docs" / "plan-tasks.md"
PREFIX = "window.PLAN = "
HEADER = """\
// Team plan board: the single source of truth for docs/dashboard/index.html.
// Generated JSON. Change it through scripts/plan_board.py (CLI or `serve`), not by hand,
// so humans and agents follow the same rules. Dependencies change only via docs/decisions/.
"""
NEXT_TASKS = re.compile(r"^##\s+For the next tasks\s*$", re.IGNORECASE)
ITEM_ID = re.compile(r"\b(P\d+\.\d+|C\d+)\b")
STATUSES = ("todo", "doing", "done")
BRANCH_TYPES = ("feat", "fix", "docs", "test", "exp", "chore")
MAX_BODY = 16 * 1024


class PlanError(ValueError):
    """A requested board change breaks a rule; the message says which one."""


# ---------------------------------------------------------------- load / save


def load_plan(path: Path = DATA_FILE) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    start = text.find(PREFIX)
    if start < 0:
        raise PlanError(f"{path} does not contain '{PREFIX.strip()}'")
    body = text[start + len(PREFIX) :].strip().removesuffix(";")
    return json.loads(body)


def dump_plan(plan: dict[str, Any]) -> str:
    return HEADER + "\n" + PREFIX + json.dumps(plan, indent=2, ensure_ascii=False) + ";\n"


def save_plan(
    plan: dict[str, Any],
    path: Path = DATA_FILE,
    today: dt.date | None = None,
    md_path: Path | None = None,
) -> None:
    """Validate, stamp the date, write the board and (if given) its Markdown view."""
    errors = validate(plan)
    if errors:
        raise PlanError("plan is invalid, not saved:\n  " + "\n  ".join(errors))
    plan["meta"]["updated"] = (today or dt.date.today()).isoformat()
    _write(path, dump_plan(plan))
    if md_path is not None:
        _write(md_path, render_markdown(plan))


def _write(path: Path, text: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


# ---------------------------------------------------------------- Markdown view


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(plan: dict[str, Any]) -> str:
    """The plan as Markdown tables: phases, tasks, gates, features and contracts."""
    by_id = tasks_by_id(plan)
    tracks = plan["tracks"]
    status = {"done": "✅ done", "doing": "🔵 doing", "ready": "🟡 ready", "blocked": "⛔ blocked"}
    out = [
        "# Plan: tasks, dependencies, gates and contracts",
        "",
        "<!-- GENERATED by scripts/plan_board.py from docs/dashboard/plan-data.js.",
        "     Do not edit by hand: change the board (dashboard or CLI) and this file is",
        "     rewritten. CI checks it is in sync. -->",
        "",
        "The narrative plan is [plan.md](plan.md); how we work is [workflow.md](workflow.md).",
        "This file is the task list behind the [dev dashboard](dashboard/index.html). Every",
        "task's handoff goes to `docs/handoff/P<n>/P<n>.<m>.md` ([template](handoff/TEMPLATE.md)).",
        "",
        "*Continues from* lists earlier-phase tasks: the task starts when they are done, and",
        "their handoffs are read first. *Same phase* lists tasks that start at the same time:",
        "work against the shared contract or a fixture, and join the real parts at the end of",
        "the phase. Each person owns one task per phase.",
        "",
        f"Team: {', '.join(plan['meta']['team'])}.",
        "",
        "## Phases",
        "",
        "| Phase | Name | Goal | Tasks done |",
        "|---|---|---|---|",
    ]
    for p in plan["phases"]:
        ts = [t for t in plan["tasks"] if phase_of(t["id"]) == p["id"]]
        done = sum(t.get("status") == "done" for t in ts)
        out.append(f"| {p['id']} | {_cell(p['name'])} | {_cell(p['goal'])} | {done}/{len(ts)} |")
    for p in plan["phases"]:
        out += ["", f"## {p['id']} · {p['name']}", "", f"**Goal:** {p['goal']}", ""]
        if p.get("note"):
            out += [p["note"], ""]
        out += [
            "| ID | Task | Track | Continues from | Same phase | Output | Done when "
            "| Owner | Status |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for t in (t for t in plan["tasks"] if phase_of(t["id"]) == p["id"]):
            out.append(
                f"| {t['id']} | **{_cell(t['title'])}**<br>{_cell(t['summary'])} "
                f"| {tracks[t['track']]['name']} | {', '.join(t['deps']) or '—'} "
                f"| {', '.join(t.get('links', [])) or '—'} | {_cell(t.get('output', '—'))} "
                f"| {_cell(t['done'])} | {t.get('owner', '—')} | {status[state(plan, t['id'])]} |"
            )
        out += ["", f"**Gate {p['id']}:**", ""]
        out += [f"- [{'x' if g.get('done') else ' '}] {g['text']}" for g in p["gate"]]
        if p.get("chapter"):
            out += ["", f"**Report chapter:** {p['chapter']}"]
    out += ["", "## Required features (supervisor)", "", "| Feature | Tasks |", "|---|---|"]
    for f in plan["features"]:
        names = ", ".join(f"{x} {by_id[x]['title']}" for x in f["tasks"])
        out.append(f"| {_cell(f['name'])} | {names} |")
    out += [
        "",
        "## Cross-track contracts",
        "",
        "Frozen contracts change only through a record in [decisions/](decisions/).",
        "",
        "| ID | Contract | What it fixes | Owner tasks | Used by | File | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in plan["contracts"]:
        users = [t["id"] for t in plan["tasks"] if c["id"] in t.get("uses", [])]
        out.append(
            f"| {c['id']} | {_cell(c['name'])} | {_cell(c['what'])} | {c['owner']} "
            f"| {', '.join(users) or '—'} | `{c['file']}` | {c['status']} |"
        )
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- queries


def tasks_by_id(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {t["id"]: t for t in plan["tasks"]}


def phase_of(task_id: str) -> str:
    return task_id.split(".")[0]


def get_task(plan: dict[str, Any], task_id: str) -> dict[str, Any]:
    task = tasks_by_id(plan).get(task_id.upper())
    if task is None:
        raise PlanError(f"unknown task {task_id!r}")
    return task


def state(plan: dict[str, Any], task_id: str) -> str:
    """done / doing are stored; ready / blocked are computed from the dependencies."""
    by_id = tasks_by_id(plan)
    task = by_id[task_id]
    status = task.get("status", "todo")
    if status in ("done", "doing"):
        return status
    deps_done = all(by_id[d].get("status") == "done" for d in task["deps"])
    return "ready" if deps_done else "blocked"


def unlocks(plan: dict[str, Any], task_id: str) -> list[str]:
    return [t["id"] for t in plan["tasks"] if task_id in t["deps"]]


def linked(plan: dict[str, Any], task_id: str) -> list[str]:
    """Same-phase tasks connected to this one, in either direction."""
    task = tasks_by_id(plan)[task_id]
    back = [t["id"] for t in plan["tasks"] if task_id in t.get("links", [])]
    return sorted(set(task.get("links", [])) | set(back), key=_order)


def _order(task_id: str) -> tuple[int, int]:
    phase, num = task_id[1:].split(".")
    return int(phase), int(num)


def branch_type(task: dict[str, Any]) -> str:
    """Branch prefix from AGENTS.md: a task's `type` if set, else docs (P0), exp (EXP), feat."""
    if task.get("type"):
        return task["type"]
    if phase_of(task["id"]) == "P0":
        return "docs"
    return "exp" if task["track"] == "EXP" else "feat"


def _owner_clash(plan: dict[str, Any], task_id: str, owner: str) -> str | None:
    """The other task this owner already holds in the same phase, if any."""
    phase = phase_of(task_id)
    for t in plan["tasks"]:
        if t["id"] != task_id and t.get("owner") == owner and phase_of(t["id"]) == phase:
            return t["id"]
    return None


def handoff_path(task_id: str) -> str:
    return f"docs/handoff/{phase_of(task_id)}/{task_id}.md"


def parse_affects(text: str, plan: dict[str, Any]) -> list[str]:
    """Task and contract ids a handoff's "For the next tasks" section is addressed to.

    Only the lead of each list item counts (`- **P2.3, C14 (attacker):** ...` or `- P0.7: ...`),
    so ids mentioned in passing further along a line do not notify anyone. Lenient on purpose: a
    handoff without the section or without ids simply affects nobody, and unknown ids are dropped.
    """
    known_tasks = set(tasks_by_id(plan))
    known_contracts = {c["id"] for c in plan["contracts"]}
    found: set[str] = set()
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_section = bool(NEXT_TASKS.match(line))
            continue
        item = line.strip()
        if not in_section or not item.startswith(("- ", "* ")):
            continue
        item = item[2:].strip()
        if item.startswith("**"):
            lead = item[2:].split("**", 1)[0]
        else:
            lead = item.split(":", 1)[0] if ":" in item else ""
        found |= {x for x in ITEM_ID.findall(lead) if x in known_tasks | known_contracts}
    tasks = sorted((x for x in found if x in known_tasks), key=_order)
    contracts = sorted((x for x in found if x in known_contracts), key=lambda c: int(c[1:]))
    return tasks + contracts


def affected_by(plan: dict[str, Any], task_id: str) -> list[tuple[str, list[str]]]:
    """Done tasks that affect this one, each with why, in task order.

    Earlier-phase inputs (`deps`) are left out: their handoffs are already required reading.
    """
    task = get_task(plan, task_id)
    tid = task["id"]
    uses, owns = set(task.get("uses", [])), set(task.get("owns", []))
    same = set(linked(plan, tid))
    out: list[tuple[str, list[str]]] = []
    for other in sorted(plan["tasks"], key=lambda t: _order(t["id"])):
        oid = other["id"]
        if oid == tid or oid in task["deps"] or other.get("status") != "done":
            continue
        reasons: list[str] = []
        if oid in same:
            reasons.append("same-phase link")
        for c in other.get("owns", []):
            if c in uses:
                reasons.append(f"owns {c}, which you use")
            elif c in owns:
                reasons.append(f"owns {c}, which you also own")
        named = other.get("affects", [])
        if tid in named:
            reasons.append("its handoff names you")
        for c in named:
            if c in other.get("owns", []):
                continue
            if c in uses:
                reasons.append(f"its handoff names {c}, which you use")
            elif c in owns:
                reasons.append(f"its handoff names {c}, which you own")
        if reasons:
            out.append((oid, reasons))
    return out


def validate(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    by_id = tasks_by_id(plan)
    phase_order = [p["id"] for p in plan["phases"]]
    team = set(plan["meta"]["team"])
    contracts = {c["id"] for c in plan["contracts"]}
    if len(by_id) != len(plan["tasks"]):
        errors.append("duplicate task ids")
    for t in plan["tasks"]:
        tid = t["id"]
        if phase_of(tid) not in phase_order:
            errors.append(f"{tid}: unknown phase")
            continue
        if t["track"] not in plan["tracks"]:
            errors.append(f"{tid}: unknown track {t['track']}")
        if t.get("status", "todo") not in STATUSES:
            errors.append(f"{tid}: bad status {t.get('status')!r}")
        if t.get("owner") and t["owner"] not in team:
            errors.append(f"{tid}: owner {t['owner']!r} is not on the team")
        if t.get("status") == "done" and not t.get("handoff"):
            errors.append(f"{tid}: done without a handoff")
        for c in t.get("owns", []) + t.get("uses", []):
            if c not in contracts:
                errors.append(f"{tid}: unknown contract {c}")
        for x in t.get("affects", []):
            if x not in by_id and x not in contracts:
                errors.append(f"{tid}: affects unknown {x}")
        if t.get("type") and t["type"] not in BRANCH_TYPES:
            errors.append(f"{tid}: bad branch type {t['type']!r}")
        here = phase_order.index(phase_of(tid))
        for d in t["deps"]:
            if d not in by_id:
                errors.append(f"{tid}: unknown dependency {d}")
            elif phase_order.index(phase_of(d)) > here:
                errors.append(f"{tid}: depends on later task {d}")
            elif phase_of(d) == phase_of(tid):
                errors.append(f"{tid}: {d} is in the same phase; list it under links, not deps")
        for x in t.get("links", []):
            if x not in by_id:
                errors.append(f"{tid}: unknown link {x}")
            elif x == tid or phase_of(x) != phase_of(tid):
                errors.append(f"{tid}: link {x} must be another task in the same phase")
        if t.get("owner") and _owner_clash(plan, tid, t["owner"]):
            errors.append(f"{tid}: {t['owner']} already owns another task in {phase_of(tid)}")
    for f in plan["features"]:
        errors += [f"feature {f['id']}: unknown task {x}" for x in f["tasks"] if x not in by_id]
    errors += _cycles(by_id)
    return errors


def _cycles(by_id: dict[str, dict[str, Any]]) -> list[str]:
    seen: set[str] = set()
    stack: set[str] = set()

    def visit(tid: str) -> bool:
        if tid in stack:
            return True
        if tid in seen or tid not in by_id:
            return False
        seen.add(tid)
        stack.add(tid)
        found = any(visit(d) for d in by_id[tid]["deps"])
        stack.discard(tid)
        return found

    return [f"dependency cycle through {t}" for t in sorted(by_id) if t not in seen and visit(t)]


# ---------------------------------------------------------------- changes


def assign(plan: dict[str, Any], task_id: str, owner: str | None) -> dict[str, Any]:
    """Pick (or drop) a task. Allowed before its inputs are done, so people can plan ahead."""
    task = get_task(plan, task_id)
    if owner in (None, "", "-"):
        if task.get("status") == "doing":
            raise PlanError(f"{task['id']} is in progress; set it back to todo before unassigning")
        task.pop("owner", None)
        return task
    if owner not in plan["meta"]["team"]:
        raise PlanError(f"{owner!r} is not on the team: {', '.join(plan['meta']['team'])}")
    clash = _owner_clash(plan, task["id"], owner)
    if clash:
        raise PlanError(
            f"{owner} already owns {clash} in {phase_of(task['id'])}; one task per person per "
            "phase (unassign it first)"
        )
    task["owner"] = owner
    return task


def set_status(
    plan: dict[str, Any], task_id: str, status: str, root: Path = ROOT
) -> dict[str, Any]:
    task = get_task(plan, task_id)
    tid = task["id"]
    if status not in STATUSES:
        raise PlanError(f"status must be one of {', '.join(STATUSES)}")
    if status in ("doing", "done"):
        if not task.get("owner"):
            raise PlanError(f"{tid} has no owner; assign someone first")
        by_id = tasks_by_id(plan)
        waiting = [d for d in task["deps"] if by_id[d].get("status") != "done"]
        if waiting:
            raise PlanError(f"{tid} is blocked: waiting on {', '.join(waiting)}")
    if status == "done":
        rel = task.get("handoff") or handoff_path(tid)
        if not (root / rel).is_file():
            raise PlanError(
                f"{tid} needs its handoff first: write {rel} (template: "
                f"{plan['meta'].get('handoffTemplate', 'docs/handoff/TEMPLATE.md')})"
            )
        task["handoff"] = rel
        affects = parse_affects((root / rel).read_text(encoding="utf-8"), plan)
        if affects:
            task["affects"] = affects
        else:
            task.pop("affects", None)
    if status == "todo":
        task.pop("status", None)
        task.pop("handoff", None)
        task.pop("affects", None)
    else:
        task["status"] = status
    return task


def set_issue(plan: dict[str, Any], task_id: str, issue: int | None) -> dict[str, Any]:
    task = get_task(plan, task_id)
    if issue is None:
        task.pop("issue", None)
    elif issue <= 0:
        raise PlanError("issue must be a positive number")
    else:
        task["issue"] = issue
    return task


def set_gate(plan: dict[str, Any], phase: str, index: int, done: bool) -> None:
    ph = next((p for p in plan["phases"] if p["id"] == phase.upper()), None)
    if ph is None or not 0 <= index < len(ph["gate"]):
        raise PlanError(f"no gate item {phase} #{index + 1}")
    ph["gate"][index]["done"] = done


def set_contract(plan: dict[str, Any], contract_id: str, status: str) -> None:
    c = next((c for c in plan["contracts"] if c["id"] == contract_id.upper()), None)
    if c is None:
        raise PlanError(f"unknown contract {contract_id!r}")
    if status not in ("draft", "frozen"):
        raise PlanError("contract status must be draft or frozen")
    c["status"] = status


def apply_update(plan: dict[str, Any], change: dict[str, Any], root: Path = ROOT) -> None:
    """One change from the dashboard. Only whitelisted keys; each goes through the rules above."""
    kind = change.get("kind")
    if kind == "task":
        tid = str(change.get("id", ""))
        if "owner" in change:
            assign(plan, tid, change["owner"])
        if "issue" in change:
            issue = change["issue"]
            set_issue(plan, tid, int(issue) if issue not in (None, "") else None)
        if "status" in change:
            set_status(plan, tid, str(change["status"]), root)
    elif kind == "gate":
        set_gate(
            plan,
            str(change.get("phase", "")),
            int(change.get("index", -1)),
            bool(change.get("done")),
        )
    elif kind == "contract":
        set_contract(plan, str(change.get("id", "")), str(change.get("status", "")))
    else:
        raise PlanError("unknown change kind")


# ---------------------------------------------------------------- inbox

WORKFLOW_MD = ROOT / "docs" / "workflow.md"
INBOX_LABEL = "inbox"
INBOX_LIMIT = 200
INBOX_CACHE_S = 30.0
INBOX_FIELDS = (
    "number,title,body,author,assignees,state,stateReason,createdAt,closedAt,url,"
    "closedByPullRequestsReferences"
)
_HANDLE_ROW = re.compile(r"^\|\s*([A-Za-z]+)\s*\|\s*\[@([A-Za-z0-9-]+)\]")
_TASK_TAG = re.compile(r"^\[(P\d+\.\d+)\]\s*")
# Repo files a message points at (docs/gates/P0.md, src/.../verifier.py): listed by `inbox read`
# so the reader's agent opens them.
_REPO_PATH = re.compile(
    r"(?<![\w/.-])((?:docs|src|tests|scripts|hardware|experiments|broker|tasks|memory)"
    r"/[\w./-]+\.\w+)"
)
_URL = re.compile(r"https?://[^\s)>\]]+")


class InboxError(RuntimeError):
    """The inbox could not reach GitHub, or a message cannot be sent as asked."""


def team_handles(team: list[str], path: Path = WORKFLOW_MD) -> dict[str, str]:
    """Team name -> GitHub login, from the team table in docs/workflow.md (the one place for it)."""
    handles: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _HANDLE_ROW.match(line)
        if m and m.group(1) in team:
            handles[m.group(1)] = m.group(2)
    return handles


def _gh(args: list[str], stdin: str | None = None) -> str:
    """Run the GitHub CLI; tests replace this function. Only `gh` itself is ever run."""
    gh = shutil.which("gh")
    if gh is None:
        raise InboxError(
            "the GitHub CLI `gh` is not installed (https://cli.github.com), or not on PATH"
        )
    done = subprocess.run(  # noqa: S603 - fixed program, argument list, no shell
        [gh, *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        check=False,
    )
    if done.returncode != 0:
        raise InboxError(f"gh {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def message_status(issue: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    """What happened to a message: open, in_review (a PR will close it), done (PR merged), closed.

    A PR that says `Closes #<n>` is listed by GitHub while it is open and closes the issue when it
    merges, so "done" never needs a tick.
    """
    prs = issue.get("closedByPullRequestsReferences") or []
    pr = {"number": prs[-1]["number"], "url": prs[-1].get("url", "")} if prs else None
    if issue.get("state") == "OPEN":
        return ("in_review" if pr else "open"), pr
    if pr and issue.get("stateReason") in (None, "", "COMPLETED"):
        return "done", pr
    return "closed", pr


def to_message(issue: dict[str, Any], by_login: dict[str, str]) -> dict[str, Any] | None:
    """An `inbox` issue as a message, or None if it is not between two teammates.

    Anyone can open an issue on a public repo; a message counts only if a teammate sent it to a
    teammate, so a stranger's issue never shows up in anyone's inbox.
    """
    sender = by_login.get((issue.get("author") or {}).get("login", "").lower())
    to = [
        by_login[a["login"].lower()]
        for a in issue.get("assignees") or []
        if a.get("login", "").lower() in by_login
    ]
    if not sender or not to:
        return None
    title = issue.get("title", "")
    tag = _TASK_TAG.match(title)
    status, pr = message_status(issue)
    return {
        "number": issue["number"],
        "url": issue.get("url", ""),
        "task": tag.group(1) if tag else None,
        "title": title[tag.end() :] if tag else title,
        "body": issue.get("body", ""),
        "from": sender,
        "to": to,
        "created": issue.get("createdAt", ""),
        "closed": issue.get("closedAt") or "",
        "status": status,
        "pr": pr,
    }


def fetch_messages(handles: dict[str, str]) -> list[dict[str, Any]]:
    """Every message between teammates, newest first."""
    out = _gh(
        [
            "issue",
            "list",
            "--label",
            INBOX_LABEL,
            "--state",
            "all",
            "--limit",
            str(INBOX_LIMIT),
            "--json",
            INBOX_FIELDS,
        ]
    )
    by_login = {login.lower(): name for name, login in handles.items()}
    msgs = [m for m in (to_message(i, by_login) for i in json.loads(out or "[]")) if m]
    return sorted(msgs, key=lambda m: m["number"], reverse=True)


def inbox_for(messages: list[dict[str, Any]], me: str) -> dict[str, Any]:
    return {
        "me": me,
        "received": [m for m in messages if me in m["to"]],
        "sent": [m for m in messages if m["from"] == me],
    }


def whoami(handles: dict[str, str]) -> str:
    """The team name of the GitHub account `gh` is logged in as."""
    login = _gh(["api", "user", "--jq", ".login"]).strip().lower()
    for name, handle in handles.items():
        if handle.lower() == login:
            return name
    raise InboxError(f"GitHub account {login!r} is not in the team table of docs/workflow.md")


def send_message(
    plan: dict[str, Any],
    handles: dict[str, str],
    to: str,
    title: str,
    body: str,
    task: str | None = None,
) -> str:
    """Open the message as an issue assigned to `to`; return its URL. Asks GitHub, so ask first."""
    if to not in plan["meta"]["team"]:
        raise InboxError(f"{to!r} is not on the team: {', '.join(plan['meta']['team'])}")
    if to not in handles:
        raise InboxError(f"no GitHub account for {to} in the team table of docs/workflow.md")
    if task is not None:
        get_task(plan, task)
    if not title.strip() or not body.strip():
        raise InboxError("a message needs a title and a body")
    full = f"[{task}] {title.strip()}" if task else title.strip()
    note = (
        "\n\n---\n*Sent through the dev dashboard inbox. It is done when the PR that fixes it "
        "says `Closes #<this issue>` and merges.*"
    )
    url = _gh(
        [
            "issue",
            "create",
            "--title",
            full,
            "--body-file",
            "-",
            "--label",
            INBOX_LABEL,
            "--assignee",
            handles[to],
        ],
        stdin=body.rstrip() + note,
    )
    return url.strip().splitlines()[-1] if url.strip() else ""


def read_message(number: int, handles: dict[str, str]) -> dict[str, Any]:
    """One message with its comments and the repo files and links it names."""
    issue = json.loads(
        _gh(["issue", "view", str(number), "--json", INBOX_FIELDS + ",comments,labels"])
    )
    if INBOX_LABEL not in {lb.get("name") for lb in issue.get("labels") or []}:
        raise InboxError(f"#{number} is not an inbox message (no `{INBOX_LABEL}` label)")
    msg = to_message(issue, {login.lower(): name for name, login in handles.items()})
    if msg is None:
        raise InboxError(f"#{number} is not a message between teammates")
    text = msg["body"] + "\n" + "\n".join(c.get("body", "") for c in issue.get("comments") or [])
    msg["comments"] = [
        {"author": (c.get("author") or {}).get("login", ""), "body": c.get("body", "")}
        for c in issue.get("comments") or []
    ]
    msg["files"] = sorted({f for f in _REPO_PATH.findall(text) if (ROOT / f).exists()})
    msg["links"] = sorted(set(_URL.findall(text)))
    return msg


class InboxCache:
    """Messages fetched at most every INBOX_CACHE_S seconds, so every open dashboard tab polling
    the local server does not each call GitHub."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._at = -1e9
        self._msgs: list[dict[str, Any]] = []

    def get(self, handles: dict[str, str]) -> list[dict[str, Any]]:
        with self._lock:
            if time.monotonic() - self._at > INBOX_CACHE_S:
                self._msgs = fetch_messages(handles)
                self._at = time.monotonic()
            return self._msgs


STATUS_TEXT = {"open": "open", "in_review": "PR open", "done": "done", "closed": "closed"}


def _message_line(m: dict[str, Any], who: str) -> str:
    pr = f" (PR #{m['pr']['number']})" if m["pr"] else ""
    task = f"[{m['task']}] " if m["task"] else ""
    return f"  #{m['number']:<5} {STATUS_TEXT[m['status']] + pr:<20} {who:<14} {task}{m['title']}"


# ---------------------------------------------------------------- server


class BoardHandler(SimpleHTTPRequestHandler):
    """Serves docs/dashboard and a tiny JSON API on localhost. Writes go through apply_update."""

    data_file = DATA_FILE
    md_file: Path | None = PLAN_MD
    root = ROOT
    workflow_md = WORKFLOW_MD
    inbox = InboxCache()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(BOARD_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        # Only log API traffic; static file hits would drown the useful lines.
        if args and str(args[0]).startswith(("POST", "GET /api")):
            super().log_message(format, *args)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, status: HTTPStatus, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        if path == "/api/plan":
            self._json(HTTPStatus.OK, load_plan(self.data_file))
            return
        if path == "/api/inbox":
            self._inbox(query)
            return
        super().do_GET()

    def _inbox(self, query: str) -> None:
        """Messages for one teammate, read with this laptop's own `gh` login (read-only)."""
        me = dict(p.split("=", 1) for p in query.split("&") if "=" in p).get("me", "")
        team = load_plan(self.data_file)["meta"]["team"]
        if me not in team:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "pick your name in the sidebar"})
            return
        try:
            handles = team_handles(team, self.workflow_md)
            self._json(HTTPStatus.OK, inbox_for(self.inbox.get(handles), me))
        except (InboxError, ValueError) as exc:
            self._json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})

    def do_POST(self) -> None:
        if self.path != "/api/update":
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        if not same_origin(self.headers.get("Origin"), self.headers.get("Host")):
            self._json(HTTPStatus.FORBIDDEN, {"error": "cross-origin request refused"})
            return
        if "application/json" not in self.headers.get("Content-Type", ""):
            self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "send JSON"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BODY:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "bad body size"})
            return
        try:
            change = json.loads(self.rfile.read(length))
            plan = load_plan(self.data_file)
            apply_update(plan, change, self.root)
            save_plan(plan, self.data_file, md_path=self.md_file)
        except (PlanError, ValueError, TypeError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        self._json(HTTPStatus.OK, plan)


def same_origin(origin: str | None, host: str | None) -> bool:
    """Block other websites in the same browser from editing the board (simple CSRF guard)."""
    if not host:
        return False
    return origin is None or origin in (f"http://{host}", f"https://{host}")


def already_serving(port: int) -> bool:
    """True if something already listens on the port.

    Checked by connecting rather than by binding: on Windows a second server can bind the same port
    (SO_REUSEADDR), and two board servers writing one file would race.
    """
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def serve(port: int, open_browser: bool = False) -> None:
    url = f"http://localhost:{port}"
    if already_serving(port):
        print(f"Plan board already running: {url}")
        if open_browser:
            webbrowser.open(url)
        return
    server = ThreadingHTTPServer(("127.0.0.1", port), BoardHandler)
    print(f"Plan board: {url}  (Ctrl+C to stop)")
    print(f"Edits are written to {DATA_FILE.relative_to(ROOT)}; commit them in your PR.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


# ---------------------------------------------------------------- CLI


def _row(plan: dict[str, Any], t: dict[str, Any]) -> str:
    return (
        f"{t['id']:<5} {state(plan, t['id']):<8} {t.get('owner', '-'):<8} "
        f"{t['title']}  (after: {', '.join(t['deps']) or '-'})"
    )


def _affected_lines(plan: dict[str, Any], task_id: str) -> list[str]:
    by_id = tasks_by_id(plan)
    lines = [
        f"{oid} {by_id[oid]['title']}: {by_id[oid]['handoff']}  ({'; '.join(reasons)})"
        for oid, reasons in affected_by(plan, task_id)
    ]
    return lines or ["none"]


def _show(plan: dict[str, Any], t: dict[str, Any]) -> str:
    by_id = tasks_by_id(plan)
    lines = [
        f"{t['id']} {t['title']}  [{state(plan, t['id'])}]  owner: {t.get('owner', '-')}",
        f"  {t['summary']}",
        f"  done when: {t['done']}",
        "  read these handoffs first (earlier phases):",
    ]
    for d in t["deps"]:
        dt_ = by_id[d]
        where = dt_.get("handoff") or f"{handoff_path(d)} (not written yet)"
        lines.append(f"    {d} {dt_['title']}: {where}")
    if not t["deps"]:
        lines.append("    none: starts from the plan")
    lines.append("  already done and affects this task (read their handoffs):")
    lines += [f"    {x}" for x in _affected_lines(plan, t["id"])]
    same = linked(plan, t["id"])
    lines.append(
        f"  same phase (work against the contract, join at the end): {', '.join(same) or '-'}"
    )
    lines.append(f"  unlocks: {', '.join(unlocks(plan, t['id'])) or '-'}")
    lines.append(
        f"  owns: {', '.join(t.get('owns', [])) or '-'}   uses: "
        f"{', '.join(t.get('uses', [])) or '-'}"
    )
    lines.append(f"  output: {t.get('output', '-')}")
    lines.append(f"  handoff to write: {t.get('handoff') or handoff_path(t['id'])}")
    slug = "".join(c if c.isalnum() else "-" for c in t["title"].lower().replace("&", "and"))
    slug = "-".join(x for x in slug.split("-") if x)
    lines.append(f"  branch: {branch_type(t)}/{t['id'].lower()}-{slug}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the dashboard with editing on localhost")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--open", action="store_true", help="open the dashboard in the browser")
    ls = sub.add_parser("list", help="list tasks")
    ls.add_argument("--owner")
    ls.add_argument("--phase")
    ls.add_argument("--state", choices=("done", "doing", "ready", "blocked"))
    sub.add_parser("ready", help="tasks whose inputs are all done")
    sub.add_parser("check", help="validate the plan and that docs/plan-tasks.md is in sync")
    sub.add_parser("export", help="regenerate docs/plan-tasks.md")
    sh = sub.add_parser("show", help="one task with its handoffs")
    sh.add_argument("task")
    af = sub.add_parser("affected", help="done tasks that affect a task, and why")
    af.add_argument("task")
    a = sub.add_parser("assign", help="set a task's owner (- to unassign)")
    a.add_argument("task")
    a.add_argument("owner")
    st = sub.add_parser("start", help="mark a task in progress")
    st.add_argument("task")
    st.add_argument("--owner")
    st.add_argument("--issue", type=int)
    d = sub.add_parser("done", help="mark a task done (its handoff file must exist)")
    d.add_argument("task")
    r = sub.add_parser("reopen", help="set a task back to todo")
    r.add_argument("task")
    g = sub.add_parser("gate", help="tick a phase gate item (1-based)")
    g.add_argument("phase")
    g.add_argument("item", type=int)
    g.add_argument("--undo", action="store_true")
    ib = sub.add_parser(
        "inbox", help="messages to and from teammates (GitHub issues labelled inbox)"
    )
    ib.add_argument("action", nargs="?", default="list", choices=("list", "read", "send"))
    ib.add_argument("target", nargs="?", help="read: issue number; send: teammate's name")
    ib.add_argument("--me", help="your team name (default: the account gh is logged in as)")
    ib.add_argument("--title", help="send: one line saying what is needed")
    ib.add_argument("--body-file", help="send: file with the message, or - for standard input")
    ib.add_argument("--task", help="send: the task the message is about, for example P1.5")
    c = sub.add_parser("contract", help="set a contract draft or frozen")
    c.add_argument("contract")
    c.add_argument("status", choices=("draft", "frozen"))
    args = ap.parse_args(argv)
    # The board holds non-ASCII text (P0.6's "10 W ↔ 100 W"). A Windows console or pipe defaults to
    # cp1252, which cannot encode it and made `show` crash; write UTF-8 whatever the default is.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")

    if args.cmd == "serve":
        serve(args.port, open_browser=args.open)
        return 0
    # The paths are looked up at call time, not taken from the functions' defaults, so tests can
    # point the CLI at a copy of the board without ever writing to the real one.
    plan = load_plan(DATA_FILE)
    try:
        if args.cmd == "check":
            errors = validate(plan)
            md = PLAN_MD.read_text(encoding="utf-8") if PLAN_MD.is_file() else ""
            if md != render_markdown(plan):
                errors.append(f"{PLAN_MD.relative_to(ROOT)} is stale: run plan_board.py export")
            print("\n".join(errors) or f"plan OK: {len(plan['tasks'])} tasks")
            return 1 if errors else 0
        if args.cmd == "export":
            _write(PLAN_MD, render_markdown(plan))
            print(f"wrote {PLAN_MD.relative_to(ROOT)}")
            return 0
        if args.cmd in ("list", "ready"):
            want = "ready" if args.cmd == "ready" else getattr(args, "state", None)
            for t in plan["tasks"]:
                if want and state(plan, t["id"]) != want:
                    continue
                if args.cmd == "list" and args.owner and t.get("owner") != args.owner:
                    continue
                if args.cmd == "list" and args.phase and phase_of(t["id"]) != args.phase.upper():
                    continue
                print(_row(plan, t))
            return 0
        if args.cmd == "show":
            print(_show(plan, get_task(plan, args.task)))
            return 0
        if args.cmd == "affected":
            print("\n".join(_affected_lines(plan, get_task(plan, args.task)["id"])))
            return 0
        if args.cmd == "inbox":
            return _inbox_cli(plan, args)
        if args.cmd == "assign":
            assign(plan, args.task, args.owner)
        elif args.cmd == "start":
            if args.owner:
                assign(plan, args.task, args.owner)
            if args.issue:
                set_issue(plan, args.task, args.issue)
            set_status(plan, args.task, "doing", ROOT)
        elif args.cmd == "done":
            set_status(plan, args.task, "done", ROOT)
        elif args.cmd == "reopen":
            set_status(plan, args.task, "todo", ROOT)
        elif args.cmd == "gate":
            set_gate(plan, args.phase, args.item - 1, not args.undo)
        elif args.cmd == "contract":
            set_contract(plan, args.contract, args.status)
        save_plan(plan, DATA_FILE, md_path=PLAN_MD)
    except (PlanError, InboxError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    target = getattr(args, "task", None)
    print(_row(plan, get_task(plan, target)) if target else "saved")
    if args.cmd == "done":
        named = get_task(plan, target).get("affects", [])
        print(
            f"  affects (from the handoff's 'For the next tasks'): {', '.join(named)}"
            if named
            else "  affects: none found (start each 'For the next tasks' line with **ids:**)"
        )
    return 0


def _inbox_cli(plan: dict[str, Any], args: argparse.Namespace) -> int:
    handles = team_handles(plan["meta"]["team"], WORKFLOW_MD)
    if args.action == "send":
        if not (args.target and args.title and args.body_file):
            raise InboxError("send needs: inbox send <name> --title ... --body-file <file or ->")
        body = (
            sys.stdin.read()
            if args.body_file == "-"
            else Path(args.body_file).read_text(encoding="utf-8")
        )
        print(f"sent: {send_message(plan, handles, args.target, args.title, body, args.task)}")
        return 0
    if args.action == "read":
        if not (args.target and args.target.lstrip("#").isdigit()):
            raise InboxError("read needs an issue number: inbox read 71")
        m = read_message(int(args.target.lstrip("#")), handles)
        pr = f" (PR #{m['pr']['number']} {m['pr']['url']})" if m["pr"] else ""
        task = f"Task: {m['task']}\n" if m["task"] else ""
        print(
            f"#{m['number']} {m['title']}\nFrom {m['from']} to {', '.join(m['to'])} · "
            f"{STATUS_TEXT[m['status']]}{pr} · {m['url']}\n{task}\n{m['body'].strip()}"
        )
        for c in m["comments"]:
            print(f"\n--- comment by {c['author']}\n{c['body'].strip()}")
        if m["files"]:
            print("\nFiles it names (read them):\n" + "\n".join(f"  {f}" for f in m["files"]))
        if m["links"]:
            print("\nLinks:\n" + "\n".join(f"  {u}" for u in m["links"]))
        return 0
    me = args.me or whoami(handles)
    if me not in plan["meta"]["team"]:
        raise InboxError(f"{me!r} is not on the team")
    box = inbox_for(fetch_messages(handles), me)
    print(f"Inbox of {me}")
    for key, who in (("received", "from"), ("sent", "to")):
        print(f"\n{key.capitalize()} ({len(box[key])}):")
        for m in box[key]:
            name = m["from"] if who == "from" else ", ".join(m["to"])
            print(_message_line(m, f"{who} {name}"))
        if not box[key]:
            print("  none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
