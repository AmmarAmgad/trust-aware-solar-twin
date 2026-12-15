"""Run a clean simulated day from an experiment config.

    uv run python -m trusttwin.simulator --config experiments/configs/p1.3-clean-day.yaml

Writes `readings.csv`, `plant-truth.csv`, `run.json` and `<experiment>.labels.jsonl` into
`experiments/runs/<experiment>/` (gitignored). Run from the repository root.

The labels and `run.json` record the git commit, so a run is reproducible only from committed code.
They also record the config as a path relative to the repository root, whatever way it was typed,
so the output never depends on where the repository sits (and holds no user's folder names).
A config outside the repository is refused, since nobody else could rerun it.
With uncommitted changes the run is refused unless `--allow-dirty` is given, and then `run.json`
says `"dirty_worktree": true`.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from trusttwin.simulator.config import load_experiment
from trusttwin.simulator.params import DEFAULT_PLANT_FILE, ParameterError, load_plant
from trusttwin.simulator.plant import simulate, write_run
from trusttwin.simulator.weather import WeatherGapError


def git_state() -> tuple[str, bool, Path]:
    """(HEAD commit, whether the worktree has uncommitted changes, repository root)."""
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git not found; the run must record the commit it was made from")

    def run(*args: str) -> str:
        # Fixed arguments, no shell, no user input: S603's untrusted-input concern does not apply.
        done = subprocess.run([git, *args], capture_output=True, text=True, check=True)  # noqa: S603
        return done.stdout

    return (
        run("rev-parse", "HEAD").strip(),
        bool(run("status", "--porcelain").strip()),
        Path(run("rev-parse", "--show-toplevel").strip()),
    )


def config_label(config: Path, root: Path) -> str:
    """The config's path relative to the repository root, with `/` (C5 `config`)."""
    try:
        return config.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise ParameterError(f"config {config} is outside the repository {root}") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m trusttwin.simulator", description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="experiment config (C14)")
    parser.add_argument("--plant", type=Path, default=DEFAULT_PLANT_FILE, help="plant parameters")
    parser.add_argument("--weather-dir", type=Path, default=Path("data/pvgis"))
    parser.add_argument("--out", type=Path, default=Path("experiments/runs"))
    parser.add_argument("--allow-dirty", action="store_true", help="run on uncommitted code")
    args = parser.parse_args(argv)

    commit, dirty, root = git_state()
    if dirty and not args.allow_dirty:
        print("refused: uncommitted changes; commit first or pass --allow-dirty", file=sys.stderr)
        return 2
    try:
        config = config_label(args.config, root)
        experiment = load_experiment(args.config)
        plant = load_plant(args.plant)
        day = simulate(experiment, plant, args.weather_dir)
    except (ParameterError, WeatherGapError, FileNotFoundError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    paths = write_run(
        day,
        args.out / experiment.experiment,
        config=config,
        git_commit=commit,
        dirty=dirty,
        plant_sha256=hashlib.sha256(args.plant.read_bytes()).hexdigest(),
    )
    for kind, path in paths.items():
        print(f"{kind:9} {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
