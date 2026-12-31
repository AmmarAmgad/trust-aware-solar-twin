"""Checks every experiment config against contract C14 (P0.1).

Configs are the only way an experiment is run (hard rule 5), and attack configs are where the
attack-safety limits are set (hard rule 6), so a config that is missing its seed, its systems or an
attack's rate cap must fail CI before any runner reads it. The runner (P4.7) does its own checks;
this test keeps the committed files honest.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

CONFIG_DIR = Path(__file__).resolve().parents[1] / "experiments" / "configs"

REQUIRED = {
    "experiment": str,
    "seed": int,
    "systems": list,
    "sites": list,
    "duration_days": (int, float),
    "timestep_s": (int, float),
    "run_path": str,
}
SYSTEMS = {"A", "B", "C", "D", "E"}
SITES = {"cairo", "aswan", "alexandria"}
RUN_PATHS = {"python", "hil", "hardware"}
OPTIONAL_SECTIONS = {
    "description",
    "timestamp_window_s",
    "late_max_s",
    "broker",
    "faults",
    "attacks",
    "response",
    "prices",
    "cleaning",
    "energy",
    "federated",
    "assistant",
    "hil",
    "twin",
}
DEVICES = {"main", "reference"}
BRIDGE_KEYS = {"time_scale", "link_drop"}
HIL_KEYS = {"nodes", "readings", "epoch_s", "temperature_c", "feed"} | BRIDGE_KEYS
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def config_problems(cfg: Any) -> list[str]:
    """Return every way `cfg` breaks C14; an empty list means it is valid."""
    if not isinstance(cfg, dict):
        return ["config is not a mapping"]
    problems: list[str] = []
    for key, kind in REQUIRED.items():
        if key not in cfg:
            problems.append(f"missing {key}")
        elif isinstance(cfg[key], bool) or not isinstance(cfg[key], kind):
            problems.append(f"{key} has the wrong type")
    unknown = set(cfg) - set(REQUIRED) - OPTIONAL_SECTIONS
    if unknown:
        problems.append(f"unknown keys {sorted(unknown)}")
    if problems:
        return problems

    if not cfg["systems"] or not set(cfg["systems"]) <= SYSTEMS:
        problems.append("systems must be a non-empty list from A-E")
    if not cfg["sites"] or not set(cfg["sites"]) <= SITES:
        problems.append(f"sites must be a non-empty list from {sorted(SITES)}")
    if cfg["run_path"] not in RUN_PATHS:
        problems.append(f"run_path must be one of {sorted(RUN_PATHS)}")
    if cfg["duration_days"] <= 0 or cfg["timestep_s"] <= 0:
        problems.append("duration_days and timestep_s must be positive")

    problems += _hil_problems(cfg)
    problems += _twin_problems(cfg)

    attacks = cfg.get("attacks") or []
    for i, attack in enumerate(attacks):
        cap = attack.get("rate_cap_per_s") if isinstance(attack, dict) else None
        if isinstance(cap, bool) or not isinstance(cap, (int, float)) or cap <= 0:
            problems.append(f"attack {i} needs a positive rate_cap_per_s")
    if attacks:
        broker = cfg.get("broker") or {}
        host = broker.get("host")
        if host is None:
            problems.append("a config with attacks must name broker.host")
        elif host not in LOCAL_HOSTS and broker.get("isolated_network") is not True:
            problems.append("attacks may target only a local broker or one marked isolated_network")
    return problems


def _hil_problems(cfg: dict[str, Any]) -> list[str]:
    """The `hil` section (P0.8): emulated nodes, readings, the emulated clock and temperature."""
    hil = cfg.get("hil")
    if hil is None:
        return ["run_path hil needs a hil section"] if cfg["run_path"] == "hil" else []
    if not isinstance(hil, dict):
        return ["hil must be a mapping"]
    problems = []
    nodes = hil.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        problems.append("hil.nodes must be a non-empty list of site/device")
    else:
        for node in nodes:
            site, _, device = str(node).partition("/")
            if site not in cfg["sites"] or device not in DEVICES:
                problems.append(f"hil node {node!r} is not site/device from sites")
    for key in ("readings", "epoch_s"):
        value = hil.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            problems.append(f"hil.{key} must be a positive integer")
    temp = hil.get("temperature_c", 25.0)
    if isinstance(temp, bool) or not isinstance(temp, int | float) or not -55 <= temp <= 125:
        problems.append("hil.temperature_c must be a number from -55 to 125")
    return problems + _bridge_problems(cfg, hil)


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _bridge_problems(cfg: dict[str, Any], hil: dict[str, Any]) -> list[str]:
    """The `hil` keys of the hardware bridge (P1.8, C17): feed, time scale and link drop."""
    problems = []
    unknown = set(hil) - HIL_KEYS
    if unknown:
        problems.append(f"hil has unknown keys {sorted(unknown)}")
    if "feed" not in hil:
        if BRIDGE_KEYS & set(hil):
            problems.append("hil.time_scale and hil.link_drop need hil.feed: simulator")
        return problems
    if hil["feed"] != "simulator":
        problems.append("hil.feed must be simulator")
    if "temperature_c" in hil:
        problems.append("hil.temperature_c and hil.feed exclude each other")
    scale = hil.get("time_scale", 1)
    if not _whole(scale):
        problems.append("hil.time_scale must be a positive integer")
    elif cfg["timestep_s"] * 1000 % scale:
        problems.append("timestep_s / hil.time_scale must be whole milliseconds")
    drop = hil.get("link_drop")
    if drop is not None and not (
        isinstance(drop, dict)
        and set(drop) == {"after_s", "for_s"}
        and all(_whole(v) for v in drop.values())
    ):
        problems.append("hil.link_drop needs after_s and for_s, positive integers")
    return problems


def _twin_problems(cfg: dict[str, Any]) -> list[str]:
    """The `twin` section (P1.6): the clean-day noise band, a fraction of the main panel's Isc."""
    twin = cfg.get("twin")
    if twin is None:
        return []
    if not isinstance(twin, dict):
        return ["twin must be a mapping"]
    problems = []
    unknown = set(twin) - {"noise_band_isc"}
    if unknown:
        problems.append(f"twin has unknown keys {sorted(unknown)}")
    band = twin.get("noise_band_isc", 0.05)
    if isinstance(band, bool) or not isinstance(band, int | float) or not 0 < band <= 1:
        problems.append("twin.noise_band_isc must be a number in (0, 1]")
    return problems


def load(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


CONFIGS = sorted(CONFIG_DIR.glob("*.yaml"))


def test_config_dir_has_the_example() -> None:
    assert CONFIG_DIR / "_example.yaml" in CONFIGS


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.name)
def test_committed_config_follows_c14(path: Path) -> None:
    assert config_problems(load(path)) == []


def test_example_shows_every_optional_section() -> None:
    """The example is the contract's documentation, so it must show every section."""
    example = load(CONFIG_DIR / "_example.yaml")
    assert OPTIONAL_SECTIONS <= set(example)


def _valid() -> dict[str, Any]:
    return {
        "experiment": "t",
        "seed": 1,
        "systems": ["E"],
        "sites": ["cairo"],
        "duration_days": 1,
        "timestep_s": 60,
        "run_path": "python",
    }


def test_minimal_config_is_valid() -> None:
    assert config_problems(_valid()) == []


@pytest.mark.parametrize("key", sorted(REQUIRED))
def test_missing_required_field_is_rejected(key: str) -> None:
    cfg = _valid()
    del cfg[key]
    assert f"missing {key}" in config_problems(cfg)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("seed", True),
        ("systems", ["F"]),
        ("systems", []),
        ("sites", ["paris"]),
        ("run_path", "cloud"),
        ("timestep_s", 0),
    ],
)
def test_bad_value_is_rejected(key: str, value: Any) -> None:
    cfg = _valid()
    cfg[key] = value
    assert config_problems(cfg) != []


def test_unknown_key_is_rejected() -> None:
    cfg = _valid() | {"labels": "labels/run.csv"}
    assert config_problems(cfg) != []


@pytest.mark.parametrize("cap", [None, 0, -1, True])
def test_attack_without_positive_rate_cap_is_rejected(cap: Any) -> None:
    attack: dict[str, Any] = {"type": "replay"}
    if cap is not None:
        attack["rate_cap_per_s"] = cap
    cfg = _valid() | {"broker": {"host": "localhost"}, "attacks": [attack]}
    assert "attack 0 needs a positive rate_cap_per_s" in config_problems(cfg)


def test_attack_on_remote_broker_is_rejected() -> None:
    cfg = _valid() | {
        "broker": {"host": "test.mosquitto.org"},
        "attacks": [{"type": "replay", "rate_cap_per_s": 1}],
    }
    assert config_problems(cfg) == [
        "attacks may target only a local broker or one marked isolated_network"
    ]


def test_attack_without_broker_is_rejected() -> None:
    cfg = _valid() | {"attacks": [{"type": "replay", "rate_cap_per_s": 1}]}
    assert config_problems(cfg) == ["a config with attacks must name broker.host"]


def test_attack_on_explicitly_isolated_broker_is_allowed() -> None:
    cfg = _valid() | {
        "broker": {"host": "192.168.50.2", "isolated_network": True},
        "attacks": [{"type": "replay", "rate_cap_per_s": 1}],
    }
    assert config_problems(cfg) == []


def _hil() -> dict[str, Any]:
    hil = {"nodes": ["cairo/main"], "readings": 3, "epoch_s": 1782864000}
    return _valid() | {"run_path": "hil", "hil": hil}


def test_hil_config_is_valid() -> None:
    assert config_problems(_hil()) == []


def test_hil_temperature_is_optional_and_may_be_negative() -> None:
    cfg = _hil()
    cfg["hil"]["temperature_c"] = -10.25
    assert config_problems(cfg) == []


def _bridge(**changes: Any) -> dict[str, Any]:
    cfg = _hil()
    drop = {"after_s": 18, "for_s": 20}
    cfg["hil"] |= {"feed": "simulator", "time_scale": 60, "link_drop": drop} | changes
    return cfg


def test_bridge_config_is_valid() -> None:
    assert config_problems(_bridge()) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"feed": "csv"},
        {"temperature_c": 25.0},
        {"time_scale": 0},
        {"time_scale": 1.5},
        {"time_scale": True},
        {"time_scale": 7},  # a 60 s step is not a whole number of milliseconds at 7x
        {"link_drop": {"after_s": 18}},
        {"link_drop": {"after_s": 18, "for_s": 0}},
        {"speed": 60},
    ],
    ids=str,
)
def test_bad_bridge_value_is_rejected(changes: dict[str, Any]) -> None:
    assert config_problems(_bridge(**changes))


def test_bridge_keys_need_the_simulator_feed() -> None:
    cfg = _bridge()
    del cfg["hil"]["feed"]
    assert config_problems(cfg)


def test_hil_run_without_hil_section_is_rejected() -> None:
    cfg = _hil()
    del cfg["hil"]
    assert "run_path hil needs a hil section" in config_problems(cfg)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("nodes", []),
        ("nodes", ["aswan/main"]),  # aswan is not in sites
        ("nodes", ["cairo/inverter"]),
        ("readings", 0),
        ("readings", True),
        ("epoch_s", "2026"),
        ("temperature_c", 126),  # outside the DS18B20's -55..125 C
        ("temperature_c", "hot"),
    ],
)
def test_bad_hil_value_is_rejected(key: str, value: Any) -> None:
    cfg = _hil()
    cfg["hil"][key] = value
    assert config_problems(cfg)


def test_twin_section_is_optional_and_its_band_has_a_default() -> None:
    assert config_problems(_valid() | {"twin": {}}) == []
    assert config_problems(_valid() | {"twin": {"noise_band_isc": 0.08}}) == []


@pytest.mark.parametrize(
    "twin",
    [
        {"noise_band_isc": 0},
        {"noise_band_isc": 1.5},
        {"noise_band_isc": True},
        {"noise_band_isc": "0.05"},
        {"band": 0.05},
        [0.05],
    ],
)
def test_bad_twin_section_is_rejected(twin: Any) -> None:
    assert any("twin" in p for p in config_problems(_valid() | {"twin": twin}))
