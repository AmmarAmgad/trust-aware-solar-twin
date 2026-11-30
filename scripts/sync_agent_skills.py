"""Mirror .claude/skills/ into .agents/skills/ so Codex CLI and other tools see the same skills.

.claude/skills/ is the source; never edit .agents/skills/ by hand. SKILL.md is a shared open
format, so this is a plain copy. Python rather than bash because the team works mostly on Windows.

    uv run python scripts/sync_agent_skills.py           # regenerate the mirror
    uv run python scripts/sync_agent_skills.py --check   # exit 1 if the mirror is stale
"""

from __future__ import annotations

import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / ".claude" / "skills"
OUT = ROOT / ".agents" / "skills"


def skill_dirs() -> list[Path]:
    return sorted(d for d in SRC.iterdir() if d.is_dir() and (d / "SKILL.md").is_file())


def is_stale() -> bool:
    if not OUT.is_dir():
        return True
    expected = {d.name for d in skill_dirs()}
    actual = {d.name for d in OUT.iterdir() if d.is_dir()}
    if expected != actual:
        return True
    for name in expected:
        cmp = filecmp.dircmp(SRC / name, OUT / name)
        stack = [cmp]
        while stack:
            c = stack.pop()
            if c.left_only or c.right_only or c.diff_files or c.funny_files:
                return True
            stack.extend(c.subdirs.values())
    return False


def sync() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    dirs = skill_dirs()
    for d in dirs:
        shutil.copytree(d, OUT / d.name)
    return len(dirs)


def main() -> int:
    if "--check" in sys.argv[1:]:
        if is_stale():
            print(".agents/skills is stale: run `uv run python scripts/sync_agent_skills.py`")
            return 1
        print(".agents/skills is up to date")
        return 0
    print(f"agent skills mirror regenerated ({sync()} skills)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
