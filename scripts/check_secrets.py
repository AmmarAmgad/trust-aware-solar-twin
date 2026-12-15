"""Fail if a tracked file holds a filled-in secret (threat model SR-75, hard rule 2; P1.2).

CI already refuses secret-like *file names* (`.env`, `.pem`, `.key`, ...). This checks *contents*,
for the secrets this project actually uses:

- a development key or API key assigned a value: `TRUSTTWIN_DEV_KEY_<...>=<value>` or
  `GEMINI_API_KEY=<value>`, in any file, with or without `export`, quotes or spaces, also as
  `NAME: value` (YAML) or `"NAME": "value"` (JSON). Values starting with `SIM-ONLY-NOT-A-REAL-KEY`
  are public placeholders and allowed (decision 0010);
- a PEM private key block (`-----BEGIN ... PRIVATE KEY-----`).

A secret found here was already pushed if CI is the one reporting it: replace the key, do not only
delete the line (SR-75). The script never prints the value it found, only the file, line and name.

    uv run python scripts/check_secrets.py            # tracked files
    uv run python scripts/check_secrets.py FILE ...   # just these files
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = "SIM-ONLY-NOT-A-REAL-KEY"
_WATCHED_NAMES = r"TRUSTTWIN_DEV_KEY_[A-Z0-9_]+|GEMINI_API_KEY"
_ASSIGNMENT = re.compile(
    rf"""(?P<name>{_WATCHED_NAMES})["']?\s*[:=]\s*["']?(?P<value>[^\s"',;#}}]*)"""
)
_PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
# Values that stand for "no value here" in docs and code, not a secret.
_NOT_A_VALUE = re.compile(r"^(|\$.*|<.*|\.\.\.|…|os\.environ.*|None|null|\{.*)$")


def findings(path: Path, text: str) -> Iterator[str]:
    """`file:line: what` for each secret in `text`; never the secret itself."""
    for number, line in enumerate(text.splitlines(), 1):
        for match in _ASSIGNMENT.finditer(line):
            value = match["value"]
            if _NOT_A_VALUE.match(value) or value.startswith(PLACEHOLDER):
                continue
            yield f"{path}:{number}: {match['name']} has a value"
        if _PRIVATE_KEY.search(line):
            yield f"{path}:{number}: a private key block"


def tracked_files() -> list[Path]:
    git = shutil.which("git")
    if git is None:
        raise SystemExit("git is not installed; pass the files to check instead")
    # Fixed program found by full path and fixed arguments: nothing here comes from input.
    done = subprocess.run([git, "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)  # noqa: S603
    out = done.stdout
    return [ROOT / name for name in out.decode("utf-8").split("\0") if name]


def scan(paths: Iterable[Path]) -> list[str]:
    found: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue  # binary files, submodules, files deleted in the working tree
        try:
            shown = path.relative_to(ROOT)
        except ValueError:
            shown = path
        found.extend(findings(shown, text))
    return found


def main(argv: list[str]) -> int:
    paths = [Path(a).resolve() for a in argv] if argv else tracked_files()
    found = scan(paths)
    for line in found:
        print(line)
    if found:
        print(
            f"{len(found)} secret(s) in tracked files. Remove them AND replace the key: "
            "it is already in Git history (SR-75)."
        )
        return 1
    print(f"no secrets in {len(paths)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
