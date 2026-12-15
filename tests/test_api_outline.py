"""Contract C12 outline: `docs/design/api.md` (P0.7).

The FastAPI code comes in P1.7 and P2.7; until then the endpoint list is the contract. These tests
parse its tables so the rules hold when the document is edited: every endpoint names a known
minimum role, only logging in is public, deciding an approval and managing users are admin-only
(FR-RSP-04, FR-API-02), and every right the SRS names (P0.1 handoff) is mapped to a role.
Keep the table layout when editing.
"""

import re
from pathlib import Path

import pytest

from trusttwin.store import ROLES

API_DOC = (Path(__file__).resolve().parents[1] / "docs" / "design" / "api.md").read_text(
    encoding="utf-8"
)
METHODS = {"GET", "POST", "PATCH", "DELETE"}
PUBLIC = "public"
SRS_RIGHTS = {
    "view the plant",
    "inspect diagnoses",
    "approve a key rotation",
    "ask the assistant",
    "start federated training",
    "run experiments",
}


def table(header_first_cell: str) -> list[dict[str, str]]:
    """Rows of the Markdown table whose first header cell is `header_first_cell`."""
    lines = API_DOC.splitlines()
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[0] == header_first_cell:
            rows = []
            for row in lines[i + 2 :]:
                if not row.startswith("|"):
                    break
                values = [c.strip() for c in row.strip().strip("|").split("|")]
                rows.append(dict(zip(cells, values, strict=True)))
            return rows
    raise AssertionError(f"no table starting with '{header_first_cell}' in api.md")


def plain(cell: str) -> str:
    return cell.strip("`* ").strip()


ENDPOINTS = table("Method")
RIGHTS = table("Right (SRS)")
ROLE_ROWS = table("Role")


def rank(role: str) -> int:
    return -1 if role == PUBLIC else ROLES.index(role)


def test_tables_were_found() -> None:
    assert len(ENDPOINTS) >= 20
    assert RIGHTS and ROLE_ROWS


def test_roles_match_the_store() -> None:
    # The same three names are enforced by the users table (C4).
    assert tuple(plain(r["Role"]) for r in ROLE_ROWS) == ROLES


@pytest.mark.parametrize("row", ENDPOINTS, ids=lambda r: f"{r['Method']} {r['Path']}")
def test_endpoint_is_well_formed(row: dict[str, str]) -> None:
    assert row["Method"] in METHODS
    assert plain(row["Path"]).startswith("/api/v1/")
    assert row["Purpose"]
    assert plain(row["Minimum role"]) in (*ROLES, PUBLIC)
    assert row["Built in"]


def test_no_endpoint_is_listed_twice() -> None:
    keys = [(r["Method"], plain(r["Path"])) for r in ENDPOINTS]
    assert len(keys) == len(set(keys))


def test_only_login_is_public() -> None:
    public = {
        (r["Method"], plain(r["Path"])) for r in ENDPOINTS if plain(r["Minimum role"]) == PUBLIC
    }
    assert public == {("POST", "/api/v1/auth/login")}


def test_deciding_an_approval_is_admin_only() -> None:
    decide = [r for r in ENDPOINTS if re.search(r"/approvals/\{[^}]+\}/", plain(r["Path"]))]
    assert {plain(r["Path"]).rsplit("/", 1)[-1] for r in decide} == {"approve", "reject"}
    assert all(plain(r["Minimum role"]) == "admin" for r in decide)


def test_user_management_is_admin_only() -> None:
    users = [r for r in ENDPOINTS if plain(r["Path"]).startswith("/api/v1/users")]
    assert users
    assert all(plain(r["Minimum role"]) == "admin" for r in users)


def test_starting_work_needs_at_least_operator() -> None:
    for prefix in ("/api/v1/experiments", "/api/v1/federated"):
        starts = [
            r for r in ENDPOINTS if r["Method"] == "POST" and plain(r["Path"]).startswith(prefix)
        ]
        assert starts, f"no POST under {prefix}"
        assert all(rank(plain(r["Minimum role"])) >= rank("operator") for r in starts)


def test_attack_runs_are_admin_only_and_plain_runs_refuse_attacks() -> None:
    # Threat model D-10, SR-59: an operator cannot start an attack run from the dashboard.
    attack = [r for r in ENDPOINTS if plain(r["Path"]) == "/api/v1/experiments/attack-runs"]
    assert [plain(r["Minimum role"]) for r in attack] == ["admin"]
    runs = [
        r
        for r in ENDPOINTS
        if (r["Method"], plain(r["Path"])) == ("POST", "/api/v1/experiments/runs")
    ]
    assert "attacks" in runs[0]["Purpose"] and "refused" in runs[0]["Purpose"]


def test_every_srs_right_has_a_role() -> None:
    mapped = {plain(r["Right (SRS)"]).lower(): plain(r["Minimum role"]) for r in RIGHTS}
    assert set(mapped) == SRS_RIGHTS
    assert all(role in ROLES for role in mapped.values())
    assert mapped["approve a key rotation"] == "admin"


def test_no_endpoint_serves_secrets() -> None:
    # C12: responses never contain key material, certificates, the Gemini key or raw payloads.
    for row in ENDPOINTS:
        path = plain(row["Path"]).lower()
        assert not re.search(r"key(?!-rotation)|secret|cert|token|payload", path), path
