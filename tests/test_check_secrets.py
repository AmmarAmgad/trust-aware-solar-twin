"""The secret-content check that CI runs (`scripts/check_secrets.py`, SR-75, P1.2).

Swept over every way a key gets written into a file (shell, `export`, quotes, spaces, YAML, JSON,
Python dict) and every placeholder form that must stay allowed. The report must never repeat the
secret it found.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("check_secrets", ROOT / "scripts/check_secrets.py")
cs = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("check_secrets", cs)
_spec.loader.exec_module(cs)

PLANTED = "real-looking-dev-key-7f3a9c1e5b"
FLAGGED = {
    "shell": f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN={PLANTED}",
    "export": f"export TRUSTTWIN_DEV_KEY_ASWAN_REFERENCE={PLANTED}",
    "spaces": f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN = {PLANTED}",
    "double quoted": f'TRUSTTWIN_DEV_KEY_CAIRO_MAIN="{PLANTED}"',
    "single quoted": f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN='{PLANTED}'",
    "yaml": f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN: {PLANTED}",
    "json": f'{{"TRUSTTWIN_DEV_KEY_CAIRO_MAIN": "{PLANTED}"}}',
    "python dict": f'env = {{"TRUSTTWIN_DEV_KEY_CAIRO_MAIN": "{PLANTED}"}}',
    "powershell": f'$env:TRUSTTWIN_DEV_KEY_CAIRO_MAIN = "{PLANTED}"',
    "gemini": f"GEMINI_API_KEY={PLANTED}",
    "new site": f"TRUSTTWIN_DEV_KEY_LUXOR_MAIN={PLANTED}",
    "placeholder named elsewhere": (
        f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN={PLANTED}  # not SIM-ONLY-NOT-A-REAL-KEY"
    ),
    # Built from two parts so this file does not itself hold a private key header.
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "ec private key": "-----BEGIN EC " + "PRIVATE KEY-----",
    "plain private key": "-----BEGIN " + "PRIVATE KEY-----",
}
ALLOWED = {
    "empty": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN=",
    "empty gemini": "GEMINI_API_KEY=",
    "placeholder": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN=SIM-ONLY-NOT-A-REAL-KEY-cairo-main-3f9c27d1e48b",
    "quoted placeholder": 'TRUSTTWIN_DEV_KEY_CAIRO_MAIN="SIM-ONLY-NOT-A-REAL-KEY-x-0001"',
    "shell variable": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN=$CAIRO_KEY",
    "angle placeholder": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN=<your key>",
    "ellipsis": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN=...",
    "name in prose": "Set `TRUSTTWIN_DEV_KEY_CAIRO_MAIN` in your shell.",
    "name only": "TRUSTTWIN_DEV_KEY_CAIRO_MAIN",
    "public key": "-----BEGIN PUBLIC KEY-----",
    "certificate": "-----BEGIN CERTIFICATE-----",
    "environ read": "key = os.environ.get('GEMINI_API_KEY')",
}


@pytest.mark.parametrize("case", FLAGGED)
def test_a_written_secret_is_found_and_not_repeated(case: str) -> None:
    found = list(cs.findings(Path("x.txt"), "first line\n" + FLAGGED[case] + "\n"))
    assert len(found) == 1, found
    assert found[0].startswith("x.txt:2: ")
    assert PLANTED not in found[0]


@pytest.mark.parametrize("case", ALLOWED)
def test_placeholders_and_names_are_allowed(case: str) -> None:
    assert list(cs.findings(Path("x.txt"), ALLOWED[case])) == []


def test_every_secret_on_a_line_is_reported() -> None:
    line = f"TRUSTTWIN_DEV_KEY_CAIRO_MAIN={PLANTED} GEMINI_API_KEY={PLANTED}"
    assert len(list(cs.findings(Path("x"), line))) == 2


def test_main_fails_on_a_planted_file_and_passes_on_a_clean_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good = tmp_path / ".env.copy", tmp_path / "notes.md"
    bad.write_text(FLAGGED["shell"] + "\n", encoding="utf-8")
    good.write_text(ALLOWED["placeholder"] + "\n", encoding="utf-8")
    assert cs.main([str(good)]) == 0
    assert cs.main([str(bad), str(good)]) == 1
    out = capsys.readouterr().out
    assert "TRUSTTWIN_DEV_KEY_CAIRO_MAIN has a value" in out and PLANTED not in out


def test_binary_files_are_skipped(tmp_path: Path) -> None:
    blob = tmp_path / "chip.wasm"
    blob.write_bytes(b"\xff\xfe\x00" + FLAGGED["shell"].encode("utf-16"))
    assert cs.scan([blob]) == []


def test_the_repository_has_no_secrets() -> None:
    assert cs.scan(cs.tracked_files()) == []
