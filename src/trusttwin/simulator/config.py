"""The part of an experiment config (contract C14, owner P0.1 -> P4.7) the simulator uses.

The simulator only reads C14; it does not reshape it. It refuses what it cannot honour rather than
ignoring it, because a config that lists a fault and gets a clean day would produce results that
look valid and are not:

- `faults`: injected by P2.4, not built yet.
- `energy`: settled in the gate P0 review (15 Dec 2026): the physics spec's battery wins, 40 Ah at
  12 V = 480 Wh (§10.2). A `battery_wh` is accepted only if it equals the plant file's battery
  (checked in `simulate`), and `load_profile` only if it is `small_home`, the one load profile the
  physics spec defines (§10.4). Any other value is refused, never silently replaced, until P4.2
  makes the battery a per-run setting. `trust_gate` belongs to the decisions, not the simulator.

Attacks are run by the attacker client, not the simulator, so they are left alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from trusttwin.simulator.params import ParameterError

SITE_ORDER: tuple[str, ...] = ("cairo", "aswan", "alexandria")  # fixed order: output and seeding
DAY_S = 86_400
LOAD_PROFILES: tuple[str, ...] = ("small_home",)  # physics §10.4


@dataclass(frozen=True, slots=True)
class Experiment:
    experiment: str
    seed: int
    sites: tuple[str, ...]
    duration_days: float
    timestep_s: float
    battery_wh: float | None = None  # C14 `energy.battery_wh`; must match the plant (simulate)

    @property
    def timestep_ms(self) -> int:
        return round(self.timestep_s * 1000)

    @property
    def steps(self) -> int:
        return round(self.duration_days * DAY_S / self.timestep_s)


def load_experiment(path: Path) -> Experiment:
    return experiment_from_mapping(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def experiment_from_mapping(cfg: Any) -> Experiment:
    """Check the fields the simulator needs; raise ParameterError naming the problem."""
    if not isinstance(cfg, dict):
        raise ParameterError("config is not a mapping")
    for key in ("experiment", "seed", "sites", "duration_days", "timestep_s"):
        if key not in cfg:
            raise ParameterError(f"config is missing {key}")
    if cfg.get("faults"):
        raise ParameterError("config lists faults; fault injection is P2.4 and not built yet")
    battery_wh = _energy(cfg.get("energy"))
    seed, name = cfg["seed"], cfg["experiment"]
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ParameterError("seed must be a non-negative integer")
    if not isinstance(name, str) or not name or "/" in name or "\\" in name or name.startswith("."):
        raise ParameterError("experiment must be a plain name (it becomes a folder and file name)")
    sites = cfg["sites"]
    if not isinstance(sites, list) or not sites or len(set(sites)) != len(sites):
        raise ParameterError("sites must be a non-empty list without repeats")
    unknown = [s for s in sites if s not in SITE_ORDER]
    if unknown:
        raise ParameterError(f"unknown sites {unknown}; known: {list(SITE_ORDER)}")
    duration, step = cfg["duration_days"], cfg["timestep_s"]
    for key, value in (("duration_days", duration), ("timestep_s", step)):
        if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
            raise ParameterError(f"{key} must be a positive number")
    step_ms = step * 1000
    if abs(step_ms - round(step_ms)) > 1e-9:
        raise ParameterError("timestep_s must be a whole number of milliseconds")
    steps = duration * DAY_S / step
    if abs(steps - round(steps)) > 1e-9:
        raise ParameterError("duration_days must be a whole number of timesteps")
    return Experiment(
        experiment=name,
        seed=seed,
        sites=tuple(s for s in SITE_ORDER if s in sites),
        duration_days=float(duration),
        timestep_s=float(step),
        battery_wh=battery_wh,
    )


def _energy(energy: Any) -> float | None:
    """The `energy` section's battery size, after checking what the simulator can honour."""
    if energy is None:
        return None
    if not isinstance(energy, dict):
        raise ParameterError("energy must be a mapping")
    profile = energy.get("load_profile", LOAD_PROFILES[0])
    if profile not in LOAD_PROFILES:
        known = list(LOAD_PROFILES)
        raise ParameterError(f"unknown energy.load_profile {profile!r}; known: {known}")
    battery_wh = energy.get("battery_wh")
    if battery_wh is None:
        return None
    if isinstance(battery_wh, bool) or not isinstance(battery_wh, int | float) or battery_wh <= 0:
        raise ParameterError("energy.battery_wh must be a positive number")
    return float(battery_wh)
