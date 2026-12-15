"""Keeps `docs/architecture.md` complete and the module boundaries real (P0.2).

P0.2 is done when every part of plan §2.1 appears with where it runs and what it talks to. These
tests keep that true when the plan or the architecture is edited later: a part with no component,
or a component with an empty "runs on", "talks to" or "how" cell, fails CI. The SRS names each
feature's component after this document (P0.1 handoff), so a renamed component that the SRS still
uses fails too. They parse the markdown tables, so keep the table layout when editing.

The import guards check the boundaries the document sets: the gateway never sees ground truth or
the parts that produce it, and nothing in the product imports the attacker.
"""

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLAN = (ROOT / "docs" / "plan.md").read_text(encoding="utf-8")
ARCH = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
SRS = (ROOT / "docs" / "design" / "srs.md").read_text(encoding="utf-8")
SRC = ROOT / "src" / "trusttwin"

COLUMNS = ["Component", "Plan §2.1 part", "Package / folder", "Runs on", "Talks to", "How", "Tasks"]


def section(text: str, start: str, end: str) -> str:
    """The text from the heading `start` up to the next heading `end`."""
    match = re.search(rf"^{re.escape(start)}.*?(?=^{re.escape(end)})", text, re.M | re.S)
    assert match, f"section {start!r} not found"
    return match.group(0)


def table_rows(text: str) -> list[list[str]]:
    """Cells of every body row of the markdown tables in `text` (header and rule skipped)."""
    rows = []
    for line in text.splitlines():
        if not line.startswith("|") or re.match(r"^\|[\s|:-]+\|$", line):
            continue
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows[1:] if rows else rows


def plan_parts() -> list[str]:
    """Part names of the plan §2.1 table, bold markers removed."""
    rows = table_rows(section(PLAN, "### 2.1", "### 2.2"))
    return [row[0].strip("*") for row in rows]


def component_table() -> dict[str, dict[str, str]]:
    """Component name -> its cells, from the table under `## Components`."""
    text = section(ARCH, "## Components", "## ")
    header = next(line for line in text.splitlines() if line.startswith("| Component"))
    assert [c.strip() for c in header.strip("|").split("|")] == COLUMNS
    return {row[0]: dict(zip(COLUMNS, row, strict=True)) for row in table_rows(text)}


def srs_components() -> set[str]:
    """Component names the SRS feature inventory (§3) points at."""
    names = set()
    for line in section(SRS, "## 3.", "## 4.").splitlines():
        if line.startswith("| F-"):
            cell = line.strip().strip("|").split("|")[-2]
            cell = re.sub(r"\([^)]*\)", "", cell)
            names |= {name.strip().lower() for name in cell.split(",") if name.strip()}
    return names


PARTS = plan_parts()
COMPONENTS = component_table()


def test_tables_were_found() -> None:
    assert len(PARTS) == 11
    assert len(COMPONENTS) >= len(PARTS)


@pytest.mark.parametrize("part", PARTS)
def test_every_plan_part_has_a_component(part: str) -> None:
    covering = [name for name, row in COMPONENTS.items() if row["Plan §2.1 part"] == part]
    assert covering, f"plan §2.1 part {part!r} has no row in architecture.md § Components"


@pytest.mark.parametrize("name", sorted(COMPONENTS))
def test_component_says_where_it_runs_and_what_it_talks_to(name: str) -> None:
    row = COMPONENTS[name]
    for column in ("Package / folder", "Runs on", "Talks to", "How", "Tasks"):
        assert row[column] not in ("", "-", "—"), f"{name}: {column!r} is empty"


@pytest.mark.parametrize("name", sorted(srs_components()))
def test_srs_component_exists_in_architecture(name: str) -> None:
    known = {component.lower() for component in COMPONENTS}
    assert name in known, f"SRS §3 names component {name!r}, which architecture.md does not list"


def imported_modules(package: str) -> set[str]:
    """Every module imported anywhere under `src/trusttwin/<package>`."""
    found: set[str] = set()
    for path in (SRC / package).rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module)
    return found


def test_gateway_never_imports_ground_truth_or_its_producers() -> None:
    forbidden = ("trusttwin.simulator", "trusttwin.devices", "trusttwin.attacker", "experiments")
    bad = {m for m in imported_modules("gateway") if m.startswith(forbidden)}
    assert not bad, f"gateway imports {sorted(bad)}"


def test_gateway_source_never_mentions_labels_folder() -> None:
    for path in (SRC / "gateway").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"""["'/\\]labels\b""", text), f"{path.name} refers to labels/"


def test_gateway_source_never_mentions_the_plant_truth_file() -> None:
    # The simulator writes the true plant state (`plant-truth.csv`) next to each run's readings;
    # it is ground truth like the labels file, so the gateway must never open it (hard rule 1).
    for path in (SRC / "gateway").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"plant[-_]truth", text), f"{path.name} refers to plant-truth"


def test_simulator_depends_only_on_common() -> None:
    # The simulator knows the injected faults, so it must stay independent of the detectors that
    # are meant to find them, and of the attacker and the API.
    used = {m for m in imported_modules("simulator") if m.startswith("trusttwin")}
    allowed = ("trusttwin.common", "trusttwin.simulator")
    assert not {m for m in used if not m.startswith(allowed)}, sorted(used)


def test_common_depends_on_no_other_trusttwin_package() -> None:
    bad = {m for m in imported_modules("common") if m.startswith("trusttwin.")}
    assert not {m for m in bad if not m.startswith("trusttwin.common")}


def test_store_depends_only_on_common() -> None:
    # The gateway, API and federated clients all import the store (P0.7), so it must not pull
    # any of them in.
    bad = {m for m in imported_modules("store") if m.startswith("trusttwin.")}
    allowed = ("trusttwin.common", "trusttwin.store")
    assert not {m for m in bad if not m.startswith(allowed)}, sorted(bad)


def test_devices_depend_only_on_common() -> None:
    # Sensor and Clock are handed in, so the emulated and real boards can replace these devices
    # without the simulator or gateway noticing (P1.4, hard rule 4).
    used = {m for m in imported_modules("devices") if m.startswith("trusttwin")}
    allowed = ("trusttwin.common", "trusttwin.devices")
    assert not {m for m in used if not m.startswith(allowed)}, sorted(used)


def test_devices_have_no_clock_or_signing_code_of_their_own() -> None:
    # Time comes from the Clock, signing from trusttwin.common and the KeyProvider.
    forbidden = {"time", "datetime", "hmac", "hashlib", "secrets", "random", "os"}
    roots = {m.split(".")[0] for m in imported_modules("devices")}
    assert not roots & forbidden, f"devices imports {sorted(roots & forbidden)}"


def test_api_reaches_the_gateway_only_through_the_store() -> None:
    # The API is its own process; approvals reach the gateway through the store's approvals
    # table (P0.7), never by importing gateway code. Passes trivially until P1.7 creates `api`.
    bad = {m for m in imported_modules("api") if m.startswith("trusttwin.gateway")}
    assert not bad, f"api imports the gateway: {sorted(bad)}"


def test_nothing_in_the_product_imports_the_attacker() -> None:
    for package in (p.name for p in SRC.iterdir() if p.is_dir() and p.name != "attacker"):
        bad = {m for m in imported_modules(package) if m.startswith("trusttwin.attacker")}
        assert not bad, f"{package} imports the attacker: {sorted(bad)}"
