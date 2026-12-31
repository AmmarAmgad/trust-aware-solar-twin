"""Tests for the dashboard inbox in scripts/plan_board.py.

Messages live in inbox.json on an `inbox` branch. These tests use real git against a bare repo in a
temporary folder (two clones stand for two laptops), and a fake `gh`, so they run offline.
"""

from __future__ import annotations

import http.client
import importlib.util
import io
import json
import sys
import threading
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

T0 = "2026-12-16T10:00:00Z"


def git(repo: Path, *args: str) -> str:
    return pb._git(list(args), repo)


@pytest.fixture
def laptops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Two clones of one bare origin, each on a `dev` branch with one commit."""
    empty = tmp_path / "gitconfig"
    empty.write_text("", encoding="utf-8")
    for key, value in {
        "GIT_CONFIG_GLOBAL": str(empty),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    origin = tmp_path / "origin.git"
    pb._git(["init", "-q", "--bare", str(origin)], tmp_path)
    clones = []
    for name in ("a", "b"):
        repo = tmp_path / name
        repo.mkdir()
        git(repo, "init", "-q", "-b", "dev")
        git(repo, "remote", "add", "origin", str(origin))
        (repo / "README.md").write_text(name, encoding="utf-8")
        git(repo, "add", "README.md")
        git(repo, "commit", "-q", "-m", "start")
        clones.append(repo)
    return clones[0], clones[1]


class FakeGh:
    """Stands in for the GitHub CLI: merged PRs and closed issues, and records each call."""

    def __init__(self) -> None:
        self.prs: list[dict] = []
        self.issues: list[dict] = []
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> str:
        self.calls.append(args)
        if args[:2] == ["pr", "list"]:
            return json.dumps(self.prs)
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.issues)
        if args[:2] == ["api", "user"]:
            return "AmmarAmgad\n"
        raise AssertionError(f"unexpected gh call {args}")


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    fake = FakeGh()
    monkeypatch.setattr(pb, "_gh", fake)
    return fake


@pytest.fixture
def plan() -> dict:
    return pb.load_plan(pb.DATA_FILE)


def send(repo: Path, plan: dict, sender: str, to: str, **kw: object) -> dict:
    out: dict = {}

    def add(box: dict) -> str:
        out.update(
            pb.add_message(
                box,
                plan,
                sender,
                to,
                kw.pop("title", "Fix SR-04"),
                kw.pop("body", "See docs/gates/P0.md"),
                now=T0,
                **kw,
            )
        )
        return "send"

    pb.change_box(add, repo)
    return out


# ---- who is who


def test_handles_come_from_the_workflow_team_table(plan: dict) -> None:
    handles = pb.team_handles(plan["meta"]["team"])
    assert handles["Ammar"] == "AmmarAmgad"
    assert set(handles) <= set(plan["meta"]["team"])


def test_whoami_maps_the_gh_login_to_a_team_name(gh: FakeGh) -> None:
    assert pb.whoami({"Ammar": "ammaramgad"}) == "Ammar"  # GitHub logins ignore case
    with pytest.raises(pb.InboxError, match="--me"):
        pb.whoami({"Tasbih": "taspiihalazap"})


# ---- storage on the inbox branch


def test_no_branch_yet_is_an_empty_inbox(laptops: tuple[Path, Path]) -> None:
    box, head = pb.fetch_box(laptops[0])
    assert box == {"version": 1, "messages": []} and head is None


def test_a_message_reaches_the_other_laptop(laptops: tuple[Path, Path], plan: dict) -> None:
    a, b = laptops
    sent = send(a, plan, "Ammar", "Tasbih", task="P1.5", issue=71)
    box, _ = pb.fetch_box(b)
    assert box["messages"] == [sent]
    assert sent["id"] == "m-1" and sent["task"] == "P1.5" and sent["read"] is None


def test_the_branch_holds_only_the_inbox_and_the_work_tree_is_untouched(
    laptops: tuple[Path, Path], plan: dict
) -> None:
    a, _ = laptops
    send(a, plan, "Ammar", "Tasbih")
    send(a, plan, "Tasbih", "Ammar", kind="note")
    assert git(a, "ls-tree", "--name-only", "origin/inbox").split() == ["inbox.json"]
    assert git(a, "rev-list", "--count", "origin/inbox").strip() == "2"
    assert git(a, "branch", "--show-current").strip() == "dev"
    assert git(a, "status", "--porcelain").strip() == ""
    assert "inbox" not in git(a, "log", "--format=%s", "dev")


def test_two_laptops_sending_at_once_lose_nothing(laptops: tuple[Path, Path], plan: dict) -> None:
    """B pushes between A's fetch and A's push: A's push is refused, A re-reads and retries."""
    a, b = laptops
    tries = []

    def add_from_a(box: dict) -> str:
        if not tries:
            send(b, plan, "Tasbih", "Ammar", title="from B")
        tries.append(1)
        pb.add_message(box, plan, "Ammar", "Tasbih", "from A", "text", now=T0)
        return "a"

    pb.change_box(add_from_a, a)
    box, _ = pb.fetch_box(b)
    assert len(tries) == 2
    assert [(m["id"], m["title"]) for m in box["messages"]] == [
        ("m-1", "from B"),
        ("m-2", "from A"),
    ]


# ---- message rules


@pytest.mark.parametrize(
    ("args", "match"),
    [
        ({"sender": "Eve", "to": "Tasbih"}, "not on the team"),
        ({"sender": "Ammar", "to": "Eve"}, "not on the team"),
        ({"sender": "Ammar", "to": "Tasbih", "kind": "memo"}, "kind"),
        ({"sender": "Ammar", "to": "Tasbih", "task": "P9.9"}, "P9.9"),
        ({"sender": "Ammar", "to": "Tasbih", "issue": 0}, "positive"),
        ({"sender": "Ammar", "to": "Tasbih", "title": " "}, "title and a text"),
    ],
)
def test_add_refuses_a_bad_message(plan: dict, args: dict, match: str) -> None:
    kw = {"title": "t", "body": "b", **args}
    box = {"version": 1, "messages": []}
    with pytest.raises((pb.InboxError, pb.PlanError), match=match):
        pb.add_message(
            box, plan, kw.pop("sender"), kw.pop("to"), kw.pop("title"), kw.pop("body"), **kw
        )
    assert box["messages"] == []


def box_with(plan: dict, kind: str = "request") -> dict:
    box = {"version": 1, "messages": []}
    pb.add_message(box, plan, "Ammar", "Tasbih", "t", "b", kind=kind, now=T0)
    return box


def test_mark_read_by_the_recipient_and_seen_by_the_sender(plan: dict) -> None:
    box = box_with(plan)
    pb.mark_read(box, "m-1", "Tasbih", now="r")
    pb.mark_read(box, "m-1", "Ammar", now="s")
    m = box["messages"][0]
    assert (m["read"], m["done_seen"]) == ("r", "s")
    with pytest.raises(pb.InboxError, match="not Tuqa"):
        pb.mark_read(box, "m-1", "Tuqa")
    with pytest.raises(pb.InboxError, match="no message"):
        pb.mark_read(box, "m-9", "Tasbih")


def test_only_the_recipient_marks_a_request_done(plan: dict) -> None:
    box = box_with(plan)
    with pytest.raises(pb.InboxError, match="only Tasbih"):
        pb.mark_done(box, "m-1", "Ammar")
    pb.mark_done(box, "m-1", "Tasbih", now="d")
    assert box["messages"][0]["done"] == {"by": "Tasbih", "at": "d"}
    assert box["messages"][0]["read"] == "d"
    with pytest.raises(pb.InboxError, match="note"):
        pb.mark_done(box_with(plan, "note"), "m-1", "Tasbih")


# ---- done by a merged PR


def test_a_merged_pr_with_the_inbox_line_resolves_requests(gh: FakeGh, plan: dict) -> None:
    box = {"version": 1, "messages": []}
    for _ in range(3):
        pb.add_message(box, plan, "Ammar", "Tasbih", "t", "b", now=T0)
    gh.prs = [
        {"number": 80, "url": "u80", "mergedAt": "x", "body": "Fixes it.\n\nInbox: m-1, m-3\n"},
        {"number": 81, "url": "u81", "mergedAt": "y", "body": "mentions the Inbox: but no id"},
    ]
    found = pb.resolved_on_github(box["messages"])
    assert set(found) == {"m-1", "m-3"} and found["m-3"]["pr"] == 80


def test_a_closed_issue_resolves_its_request_only_if_a_pr_closed_it(gh: FakeGh, plan: dict) -> None:
    box = {"version": 1, "messages": []}
    pb.add_message(box, plan, "Ammar", "Tasbih", "t", "b", issue=71, now=T0)
    pb.add_message(box, plan, "Ammar", "Tuqa", "t", "b", issue=72, now=T0)
    gh.issues = [
        {
            "number": 71,
            "stateReason": "COMPLETED",
            "closedAt": "c",
            "closedByPullRequestsReferences": [{"number": 90, "url": "u90"}],
        },
        {
            "number": 72,
            "stateReason": "COMPLETED",
            "closedAt": "c",
            "closedByPullRequestsReferences": [],
        },  # closed by hand
    ]
    assert set(pb.resolved_on_github(box["messages"])) == {"m-1"}


def test_github_is_not_asked_when_nothing_waits(gh: FakeGh, plan: dict) -> None:
    box = box_with(plan, "note")
    assert pb.resolved_on_github(box["messages"]) == {}
    assert gh.calls == []


# ---- one teammate's view


def test_received_sent_and_what_is_new(plan: dict) -> None:
    box = {"version": 1, "messages": []}
    pb.add_message(box, plan, "Ammar", "Tasbih", "fix", "b", task="P1.5", issue=71, now=T0)
    pb.add_message(box, plan, "Tasbih", "Ammar", "what I changed", "b", kind="note", now=T0)
    resolved = {"m-1": {"pr": 80, "url": "u80", "at": "x"}}
    mine = pb.inbox_for(box, "Ammar", resolved, "https://github.com/o/r")
    assert [m["id"] for m in mine["received"]] == ["m-2"] and mine["received"][0]["new"]
    done = mine["sent"][0]
    assert done["done"]["pr"] == 80 and done["new"]  # done, and Ammar has not seen it yet
    assert done["issue_url"] == "https://github.com/o/r/issues/71"
    pb.mark_read(box, "m-1", "Ammar")
    assert not pb.inbox_for(box, "Ammar", resolved)["sent"][0]["new"]
    hers = pb.inbox_for(box, "Tasbih", resolved)
    assert hers["received"][0]["new"] and not hers["sent"][0]["new"]


def test_copy_text_tells_the_agent_how_to_close_it(plan: dict) -> None:
    box = {"version": 1, "messages": []}
    req = pb.add_message(
        box, plan, "Ammar", "Tasbih", "Fix SR-04", "Details.", task="P1.5", issue=71, now=T0
    )
    note = pb.add_message(box, plan, "Tasbih", "Ammar", "FYI", "I renamed it.", kind="note", now=T0)
    text = pb.copy_text(req, "https://github.com/o/r")
    assert "from Ammar to Tasbih, task P1.5" in text and "Details." in text
    assert "https://github.com/o/r/issues/71" in text
    assert "Inbox: m-1" in text and "Closes #71" in text
    assert "Inbox:" not in pb.copy_text(note, "")


# ---- command line


def test_cli_send_list_read_and_done(
    laptops: tuple[Path, Path], gh: FakeGh, monkeypatch, capsys
) -> None:
    a, b = laptops
    monkeypatch.setattr(pb, "ROOT", a)
    monkeypatch.setattr(sys, "stdin", io.StringIO("Look at docs/gates/P0.md"))
    assert (
        pb.main(
            [
                "inbox",
                "send",
                "Tasbih",
                "--me",
                "Ammar",
                "--task",
                "P1.5",
                "--title",
                "Fix SR-04",
                "--body-file",
                "-",
                "--issue",
                "71",
            ]
        )
        == 0
    )
    assert "sent m-1 to Tasbih" in capsys.readouterr().out
    monkeypatch.setattr(pb, "ROOT", b)
    assert pb.main(["inbox", "--me", "Tasbih"]) == 0
    assert "*m-1" in capsys.readouterr().out
    assert pb.main(["inbox", "read", "m-1", "--me", "Tasbih"]) == 0
    assert "Inbox: m-1" in capsys.readouterr().out
    assert pb.main(["inbox", "done", "m-1", "--me", "Tasbih"]) == 0
    monkeypatch.setattr(pb, "ROOT", a)
    capsys.readouterr()
    assert pb.main(["inbox", "--me", "Ammar"]) == 0
    assert "done (by hand)" in capsys.readouterr().out


def test_cli_refuses_a_bad_id_and_a_missing_title(gh: FakeGh, capsys) -> None:
    assert pb.main(["inbox", "read", "71", "--me", "Ammar"]) == 2
    assert pb.main(["inbox", "send", "Tasbih", "--me", "Ammar", "--body-file", "-"]) == 2
    err = capsys.readouterr().err
    assert "m-12" in err and "send needs" in err


# ---- the local board server


@pytest.fixture
def server(laptops: tuple[Path, Path], gh: FakeGh, plan: dict) -> Iterator[str]:
    a, _ = laptops
    send(a, plan, "Ammar", "Tasbih", task="P1.5")

    class Handler(pb.BoardHandler):
        root = a
        inbox = pb.InboxCache()

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def call(url: str, body: dict | None = None, origin: str | None = None) -> tuple[int, dict]:
    base, _, path = url.partition("/api")
    conn = http.client.HTTPConnection(base.removeprefix("http://"), timeout=10)
    headers = {}
    if body is not None:
        headers = {"Content-Type": "application/json", "Origin": origin or base}
    conn.request(
        "GET" if body is None else "POST",
        "/api" + path,
        body=None if body is None else json.dumps(body),
        headers=headers,
    )
    resp = conn.getresponse()
    try:
        return resp.status, json.loads(resp.read())
    finally:
        conn.close()


def test_api_shows_the_inbox_and_marks_it_read(server: str) -> None:
    status, box = call(f"{server}/api/inbox?me=Tasbih")
    assert status == 200 and box["received"][0]["new"] and box["received"][0]["copy"]
    assert call(f"{server}/api/inbox/read", {"me": "Tasbih", "id": "m-1"})[0] == 200
    _, box = call(f"{server}/api/inbox?me=Tasbih")
    assert not box["received"][0]["new"]


def test_api_marks_done_only_for_the_recipient(server: str) -> None:
    assert call(f"{server}/api/inbox/done", {"me": "Ammar", "id": "m-1"})[0] == 409
    assert call(f"{server}/api/inbox/done", {"me": "Tasbih", "id": "m-1"})[0] == 200
    _, box = call(f"{server}/api/inbox?me=Ammar")
    assert box["sent"][0]["done"]["by"] == "Tasbih" and box["sent"][0]["new"]


def test_api_refuses_other_sites_and_unknown_names(server: str) -> None:
    body = {"me": "Tasbih", "id": "m-1"}
    assert call(f"{server}/api/inbox/read", body, origin="https://evil.example")[0] == 403
    assert call(f"{server}/api/inbox/read", {"me": "Eve", "id": "m-1"})[0] == 409
    assert call(f"{server}/api/inbox?me=Eve")[0] == 400


# ---- the public copy of the dashboard


def test_the_online_dashboard_never_asks_for_messages() -> None:
    """The repo is public and so is its GitHub Pages copy: only the local page fetches messages."""
    html = (ROOT / "docs" / "dashboard" / "index.html").read_text(encoding="utf-8")
    fetch_fn = html[html.index("async function fetchInbox") :]
    assert fetch_fn.index("if (!LOCAL || !me)") < fetch_fn.index("api/inbox")
    assert "For this project's developers only." in html
    assert 'const LOCAL = ["localhost", "127.0.0.1"].includes(location.hostname);' in html
    assert 'id="inboxBtn"' in html  # the icon is there online too, with only that notice


# ---- messages to everyone


def to_everyone(plan: dict, kind: str = "request") -> tuple[dict, list[str]]:
    box = {"version": 1, "messages": []}
    pb.add_message(box, plan, "Ammar", "everyone", "Set up esp32sim", "b", kind=kind, now=T0)
    return box, [t for t in plan["meta"]["team"] if t != "Ammar"]


def test_everyone_but_the_sender_receives_it(plan: dict) -> None:
    box, others = to_everyone(plan)
    assert box["messages"][0]["to"] == "Everyone"
    for name in others:
        assert [m["new"] for m in pb.inbox_for(box, name, {})["received"]] == [True]
    mine = pb.inbox_for(box, "Ammar", {})
    assert mine["received"] == [] and len(mine["sent"]) == 1


def test_each_person_has_their_own_marks_and_the_sender_sees_progress(plan: dict) -> None:
    box, others = to_everyone(plan)
    first, second, *rest = others
    pb.mark_read(box, "m-1", first, now="r")
    pb.mark_done(box, "m-1", second, now="d")
    seen = {n: pb.inbox_for(box, n, {})["received"][0] for n in (first, second, rest[0])}
    assert (seen[first]["read"], seen[first]["done"]) == ("r", None)
    assert seen[second]["done"] == {"by": second, "at": "d"} and not seen[second]["new"]
    assert seen[rest[0]]["new"] and seen[rest[0]]["done"] is None
    sent = pb.inbox_for(box, "Ammar", {})["sent"][0]
    assert sent["progress"] == {"read": 2, "done": 1, "of": len(others), "waiting": [first, *rest]}
    assert sent["done"] is None and not sent["new"]


def test_a_request_to_everyone_is_done_when_all_have_done_it(plan: dict) -> None:
    box, others = to_everyone(plan)
    for name in others:
        pb.mark_done(box, "m-1", name, now="d")
    sent = pb.inbox_for(box, "Ammar", {})["sent"][0]
    assert sent["done"]["by"] == "Everyone" and sent["new"] and sent["progress"]["waiting"] == []
    pb.mark_read(box, "m-1", "Ammar")
    assert not pb.inbox_for(box, "Ammar", {})["sent"][0]["new"]


def test_everyone_rules(plan: dict) -> None:
    box, others = to_everyone(plan)
    with pytest.raises(pb.InboxError, match="only the people who received"):
        pb.mark_done(box, "m-1", "Ammar")
    with pytest.raises(pb.InboxError, match="not on the team"):
        pb.add_message(box, plan, "Everyone", "Everyone", "t", "b")
    box["messages"][0]["recipients"].remove(others[0])  # joined after it was sent
    assert pb.inbox_for(box, others[0], {})["received"] == []
    with pytest.raises(pb.InboxError, match="joined"):
        pb.mark_read(box, "m-1", others[0])
    note, _ = to_everyone(plan, "note")
    with pytest.raises(pb.InboxError, match="note"):
        pb.mark_done(note, "m-1", others[1])


def test_one_persons_pr_does_not_finish_a_request_to_everyone(gh: FakeGh, plan: dict) -> None:
    box, _ = to_everyone(plan)
    gh.prs = [{"number": 9, "url": "u", "body": "Inbox: m-1", "mergedAt": "x"}]
    assert pb.resolved_on_github(box["messages"]) == {}
    text = pb.copy_text(box["messages"][0], "")
    assert "Inbox: m-1" not in text and "inbox done m-1" in text


def test_marks_from_two_laptops_are_both_kept(laptops: tuple[Path, Path], plan: dict) -> None:
    a, b = laptops
    send(a, plan, "Ammar", "Everyone")
    pb.change_box(lambda box: pb.mark_done(box, "m-1", "Tuqa"), a)
    pb.change_box(lambda box: pb.mark_done(box, "m-1", "Omar"), b)
    box, _ = pb.fetch_box(a)
    assert set(box["messages"][0]["done_by"]) == {"Tuqa", "Omar"}


def test_cli_sends_to_everyone_and_lists_who_is_left(
    laptops: tuple[Path, Path], gh: FakeGh, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(pb, "ROOT", laptops[0])
    monkeypatch.setattr(sys, "stdin", io.StringIO("Run setup."))
    args = ["inbox", "send", "everyone", "--me", "Ammar", "--title", "t", "--body-file", "-"]
    assert pb.main(args) == 0
    assert "sent m-1 to Everyone" in capsys.readouterr().out
    assert pb.main(["inbox", "done", "m-1", "--me", "Tuqa"]) == 0
    capsys.readouterr()
    assert pb.main(["inbox", "--me", "Ammar"]) == 0
    assert "done 1/7" in capsys.readouterr().out
    assert pb.main(["inbox", "read", "m-1", "--me", "Ammar"]) == 0
    waiting = capsys.readouterr().out.split("Still waiting for: ")[1]
    assert "Omar" in waiting and "Tuqa" not in waiting


def test_api_sends_a_message(server: str) -> None:
    msg = {"me": "Tuqa", "to": "Everyone", "kind": "note", "title": "Hi", "body": "Hello"}
    status, sent = call(f"{server}/api/inbox/send", msg | {"task": ""})
    assert (status, sent["id"], sent["to"]) == (200, "m-2", "Everyone")
    _, box = call(f"{server}/api/inbox?me=Tasbih")
    assert [m["id"] for m in box["received"]] == ["m-2", "m-1"]
    assert call(f"{server}/api/inbox/send", msg, origin="https://evil.example")[0] == 403
    assert call(f"{server}/api/inbox/send", msg | {"me": "Eve"})[0] == 409
    assert call(f"{server}/api/inbox/send", msg | {"title": " "})[0] == 409
    assert call(f"{server}/api/inbox/send", {"me": "Tuqa"})[0] == 400
