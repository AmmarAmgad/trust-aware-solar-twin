"""Tests for the dashboard inbox in scripts/plan_board.py.

A message is a GitHub issue labelled `inbox`. These tests never reach GitHub: `_gh` is replaced by a
fake that records the commands and returns canned `gh` JSON, so they run offline (AGENTS.md).
"""

from __future__ import annotations

import importlib.util
import io
import json
import re
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if "plan_board" in sys.modules:
    pb = sys.modules["plan_board"]
else:
    _spec = importlib.util.spec_from_file_location("plan_board", ROOT / "scripts" / "plan_board.py")
    pb = importlib.util.module_from_spec(_spec)
    sys.modules["plan_board"] = pb
    _spec.loader.exec_module(pb)

TEAM = ["Ammar", "Megz", "Bondok", "Omar", "Asseel", "Tuqa", "Tasbih", "Mohamed"]
HANDLES = {"Ammar": "AmmarAmgad", "Tasbih": "taspiihalazap", "Tuqa": "tuqamohamed5"}


def issue(number: int, title: str, author: str, to: list[str], **extra: object) -> dict:
    base = {
        "number": number,
        "title": title,
        "body": "Please fix it. See docs/gates/P0.md and https://example.org/x",
        "author": {"login": author},
        "assignees": [{"login": a} for a in to],
        "state": "OPEN",
        "stateReason": "",
        "createdAt": "2026-12-16T10:00:00Z",
        "closedAt": None,
        "url": f"https://github.com/o/r/issues/{number}",
        "closedByPullRequestsReferences": [],
    }
    base.update(extra)
    return base


ISSUES = [
    issue(71, "[P1.5] Fix SR-04", "AmmarAmgad", ["taspiihalazap"]),
    issue(
        72,
        "Silence the warnings",
        "AmmarAmgad",
        ["tuqamohamed5"],
        state="CLOSED",
        stateReason="COMPLETED",
        closedAt="2026-12-17T10:00:00Z",
        closedByPullRequestsReferences=[{"number": 80, "url": "https://github.com/o/r/pull/80"}],
    ),
    issue(73, "Question for Ammar", "taspiihalazap", ["AmmarAmgad"]),
    issue(74, "Hello from a stranger", "someone-else", ["AmmarAmgad"]),  # not a teammate
]


class FakeGh:
    """Stands in for the GitHub CLI: records each call and answers like `gh` would."""

    def __init__(self, issues: list[dict] | None = None, login: str = "AmmarAmgad") -> None:
        self.issues = ISSUES if issues is None else issues
        self.login = login
        self.calls: list[tuple[list[str], str | None]] = []

    def __call__(self, args: list[str], stdin: str | None = None) -> str:
        self.calls.append((args, stdin))
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.issues)
        if args[:2] == ["api", "user"]:
            return self.login + "\n"
        if args[:2] == ["issue", "view"]:
            found = next(i for i in self.issues if i["number"] == int(args[2]))
            return json.dumps({**found, "labels": [{"name": "inbox"}], "comments": []})
        if args[:2] == ["issue", "create"]:
            return "https://github.com/o/r/issues/99\n"
        raise AssertionError(f"unexpected gh call {args}")


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    fake = FakeGh()
    monkeypatch.setattr(pb, "_gh", fake)
    return fake


@pytest.fixture
def plan() -> dict:
    return pb.load_plan(pb.DATA_FILE)


# ---- who is who


def test_handles_come_from_the_workflow_team_table() -> None:
    handles = pb.team_handles(TEAM)
    assert handles["Ammar"] == "AmmarAmgad"
    assert set(handles) <= set(TEAM)
    assert all(re.fullmatch(r"[A-Za-z0-9-]+", h) for h in handles.values())


def test_a_name_not_on_the_team_is_ignored(tmp_path: Path) -> None:
    md = tmp_path / "workflow.md"
    md.write_text("| Ammar | [@AmmarAmgad](x) |\n| Eve | [@eve](x) |\n| Tuqa | — |\n", "utf-8")
    assert pb.team_handles(TEAM, md) == {"Ammar": "AmmarAmgad"}


def test_whoami_maps_the_gh_login_to_a_team_name(gh: FakeGh) -> None:
    gh.login = "ammaramgad"  # GitHub logins are case-insensitive
    assert pb.whoami(HANDLES) == "Ammar"
    gh.login = "stranger"
    with pytest.raises(pb.InboxError, match="not in the team table"):
        pb.whoami(HANDLES)


# ---- status: done only when the closing PR merged


@pytest.mark.parametrize(
    ("state", "reason", "prs", "expected"),
    [
        ("OPEN", "", [], "open"),
        ("OPEN", "", [{"number": 5, "url": "u"}], "in_review"),
        ("CLOSED", "COMPLETED", [{"number": 5, "url": "u"}], "done"),
        ("CLOSED", "COMPLETED", [], "closed"),  # closed by hand: not "done"
        ("CLOSED", "NOT_PLANNED", [{"number": 5, "url": "u"}], "closed"),
    ],
)
def test_message_status(state: str, reason: str, prs: list, expected: str) -> None:
    status, pr = pb.message_status(
        {"state": state, "stateReason": reason, "closedByPullRequestsReferences": prs}
    )
    assert status == expected
    assert (pr is not None) == bool(prs)


# ---- reading


def test_only_messages_between_teammates_are_shown(gh: FakeGh) -> None:
    msgs = pb.fetch_messages(HANDLES)
    assert [m["number"] for m in msgs] == [73, 72, 71]  # newest first, stranger's #74 dropped
    list_call = gh.calls[0][0]
    assert list_call[:2] == ["issue", "list"]
    assert list_call[list_call.index("--label") + 1] == "inbox"


def test_task_tag_and_sender_and_recipient(gh: FakeGh) -> None:
    m = next(m for m in pb.fetch_messages(HANDLES) if m["number"] == 71)
    assert (m["task"], m["title"], m["from"], m["to"]) == ("P1.5", "Fix SR-04", "Ammar", ["Tasbih"])


def test_received_and_sent(gh: FakeGh) -> None:
    box = pb.inbox_for(pb.fetch_messages(HANDLES), "Ammar")
    assert [m["number"] for m in box["received"]] == [73]
    assert [m["number"] for m in box["sent"]] == [72, 71]
    done = next(m for m in box["sent"] if m["number"] == 72)
    assert done["status"] == "done" and done["pr"]["number"] == 80


def test_read_lists_the_repo_files_and_links_it_names(gh: FakeGh) -> None:
    m = pb.read_message(71, HANDLES)
    assert m["files"] == ["docs/gates/P0.md"]
    assert m["links"] == ["https://example.org/x"]


def test_read_refuses_an_issue_that_is_not_a_message(gh: FakeGh, monkeypatch) -> None:
    plain = {**ISSUES[0], "labels": [{"name": "bug"}], "comments": []}
    monkeypatch.setattr(pb, "_gh", lambda args, stdin=None: json.dumps(plain))
    with pytest.raises(pb.InboxError, match="not an inbox message"):
        pb.read_message(71, HANDLES)


def test_read_refuses_a_strangers_issue(gh: FakeGh) -> None:
    with pytest.raises(pb.InboxError, match="between teammates"):
        pb.read_message(74, HANDLES)


# ---- sending


def test_send_opens_an_assigned_labelled_issue(gh: FakeGh, plan: dict) -> None:
    url = pb.send_message(plan, HANDLES, "Tasbih", "Fix SR-04", "The restart gap.", task="P1.5")
    assert url == "https://github.com/o/r/issues/99"
    args, stdin = gh.calls[-1]
    assert args[args.index("--title") + 1] == "[P1.5] Fix SR-04"
    assert args[args.index("--label") + 1] == "inbox"
    assert args[args.index("--assignee") + 1] == "taspiihalazap"
    assert stdin.startswith("The restart gap.") and "Closes #" in stdin


@pytest.mark.parametrize(
    ("to", "title", "body", "task", "match"),
    [
        ("Eve", "t", "b", None, "not on the team"),
        ("Mohamed", "t", "b", None, "no GitHub account"),  # on the team, no handle in HANDLES
        ("Tasbih", "t", "b", "P9.9", "P9.9"),
        ("Tasbih", " ", "b", None, "title and a body"),
    ],
)
def test_send_refuses_what_it_cannot_deliver(
    gh: FakeGh, plan: dict, to: str, title: str, body: str, task: str | None, match: str
) -> None:
    with pytest.raises((pb.InboxError, pb.PlanError), match=match):
        pb.send_message(plan, HANDLES, to, title, body, task)
    assert not any(a[:2] == ["issue", "create"] for a, _ in gh.calls)


def test_missing_gh_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pb.shutil, "which", lambda name: None)
    with pytest.raises(pb.InboxError, match="not installed"):
        pb._gh(["issue", "list"])


# ---- command line


def test_cli_lists_received_and_sent(gh: FakeGh, monkeypatch, capsys) -> None:
    monkeypatch.setattr(pb, "team_handles", lambda team, path=None: HANDLES)
    assert pb.main(["inbox", "--me", "Ammar"]) == 0
    out = capsys.readouterr().out
    assert "Received (1)" in out and "Sent (2)" in out and "#72" in out and "PR #80" in out


def test_cli_send_reads_the_body_from_stdin(gh: FakeGh, monkeypatch, capsys) -> None:
    monkeypatch.setattr(pb, "team_handles", lambda team, path=None: HANDLES)
    monkeypatch.setattr(sys, "stdin", io.StringIO("Body text"))
    code = pb.main(["inbox", "send", "Tasbih", "--title", "Fix it", "--body-file", "-"])
    assert code == 0 and "issues/99" in capsys.readouterr().out


def test_cli_send_without_a_title_is_refused(gh: FakeGh, monkeypatch, capsys) -> None:
    monkeypatch.setattr(pb, "team_handles", lambda team, path=None: HANDLES)
    assert pb.main(["inbox", "send", "Tasbih", "--body-file", "-"]) == 2
    assert "send needs" in capsys.readouterr().err


# ---- the local board server


@pytest.fixture
def server(gh: FakeGh, tmp_path: Path) -> Iterator[str]:
    md = tmp_path / "workflow.md"
    md.write_text("".join(f"| {n} | [@{h}](x) |\n" for n, h in HANDLES.items()), "utf-8")

    class Handler(pb.BoardHandler):
        workflow_md = md
        inbox = pb.InboxCache()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:  # noqa: S310 - local test server
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_api_inbox_serves_one_teammates_messages(server: str, gh: FakeGh) -> None:
    status, box = get(f"{server}/api/inbox?me=Ammar")
    assert status == 200
    assert [m["number"] for m in box["received"]] == [73]
    assert [m["number"] for m in box["sent"]] == [72, 71]


def test_api_inbox_asks_github_at_most_every_30_seconds(server: str, gh: FakeGh) -> None:
    get(f"{server}/api/inbox?me=Ammar")
    get(f"{server}/api/inbox?me=Tasbih")
    assert sum(1 for a, _ in gh.calls if a[:2] == ["issue", "list"]) == 1


def test_api_inbox_needs_a_team_name(server: str) -> None:
    assert get(f"{server}/api/inbox?me=Eve")[0] == 400
    assert get(f"{server}/api/inbox")[0] == 400


def test_api_inbox_reports_a_github_failure(server: str, monkeypatch) -> None:
    def broken(args, stdin=None):
        raise pb.InboxError("gh issue failed: not logged in")

    monkeypatch.setattr(pb, "_gh", broken)
    status, body = get(f"{server}/api/inbox?me=Ammar")
    assert status == 502 and "not logged in" in body["error"]


# ---- the public copy of the dashboard


def test_the_online_dashboard_never_asks_for_messages() -> None:
    """The repo is public and so is its GitHub Pages copy: only the local page fetches messages."""
    html = (ROOT / "docs" / "dashboard" / "index.html").read_text(encoding="utf-8")
    assert html.count("api/inbox") == 1
    fetch_fn = html[html.index("async function fetchInbox") :]
    assert fetch_fn.index("if (!LOCAL || !me) return;") < fetch_fn.index("api/inbox")
    assert "For this project's developers only." in html
    assert 'const LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);' in html
