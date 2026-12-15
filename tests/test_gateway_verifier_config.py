"""P1.5: the Verifier's settings come from the experiment config (C14), not from constants.

Experiment 12 runs the same data with a 5 s and a 30 s timestamp window, so the window must be a
setting (gateway instructions). The known devices are every site in the config times main and
reference: a message from any other identity is `unknown_device` (message spec).

The config is passed in already loaded, as a mapping, so the gateway never opens files or parses
YAML itself; the tests load the repo's real C14 configs to prove they work as written.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from trusttwin.common import DEVICE_IDS, DeviceIdentity
from trusttwin.gateway.config import DEFAULT_WINDOW_MS, VerifierConfig

CONFIGS = Path(__file__).resolve().parents[1] / "experiments" / "configs"


def load(name: str) -> dict[str, Any]:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


def experiment(**overrides: Any) -> dict[str, Any]:
    return {"experiment": "t", "seed": 1, "sites": ["cairo"]} | overrides


# Read from the repo's own C14 configs


def test_the_example_config_gives_5_s_and_six_devices() -> None:
    config = VerifierConfig.from_experiment(load("_example.yaml"))
    assert config.window_ms == 5_000
    assert config.known_devices == frozenset(
        DeviceIdentity(site, device)
        for site in ("cairo", "aswan", "alexandria")
        for device in DEVICE_IDS
    )


def test_a_config_without_a_window_uses_the_spec_default() -> None:
    config = VerifierConfig.from_experiment(load("p1.3-clean-day.yaml"))
    assert "timestamp_window_s" not in load("p1.3-clean-day.yaml")
    assert config.window_ms == DEFAULT_WINDOW_MS == 5_000


# The window is a setting


@pytest.mark.parametrize(("seconds", "ms"), [(5, 5_000), (30, 30_000), (0.25, 250), (2.5, 2_500)])
def test_the_window_follows_the_config(seconds: float, ms: int) -> None:
    assert VerifierConfig.from_experiment(experiment(timestamp_window_s=seconds)).window_ms == ms


@pytest.mark.parametrize("seconds", [0, -5, 0.0001, True, "5", None, float("nan"), float("inf")])
def test_a_window_that_is_not_a_positive_number_is_refused(seconds: object) -> None:
    with pytest.raises(ValueError, match="timestamp_window_s"):
        VerifierConfig.from_experiment(experiment(timestamp_window_s=seconds))


# Known devices: every configured site, main and reference


def test_every_site_brings_its_main_and_reference() -> None:
    config = VerifierConfig.from_experiment(experiment(sites=["cairo", "aswan"]))
    assert config.knows(DeviceIdentity("aswan", "reference"))
    assert config.knows(DeviceIdentity("cairo", "main"))
    assert not config.knows(DeviceIdentity("alexandria", "main"))  # not in this experiment


@pytest.mark.parametrize("sites", [None, [], "cairo", ["cairo", "cairo"], ["Cairo"], [7]])
def test_sites_must_be_a_list_of_distinct_site_names(sites: object) -> None:
    config = experiment()
    if sites is None:
        del config["sites"]
    else:
        config["sites"] = sites
    with pytest.raises(ValueError, match="sites"):
        VerifierConfig.from_experiment(config)


# Built directly (tests and the runner)


def test_built_directly_with_the_default_window() -> None:
    main = DeviceIdentity("cairo", "main")
    config = VerifierConfig(known_devices=frozenset({main}))
    assert config.window_ms == DEFAULT_WINDOW_MS
    assert config.knows(main)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"known_devices": frozenset()},
        {"known_devices": frozenset({DeviceIdentity("cairo", "main")}), "window_ms": 0},
        {"known_devices": frozenset({DeviceIdentity("cairo", "main")}), "window_ms": 1.5},
        {"known_devices": frozenset({("cairo", "main")})},
    ],
)
def test_a_direct_config_is_checked_too(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        VerifierConfig(**kwargs)


def test_the_config_cannot_be_changed_after_it_is_built() -> None:
    config = VerifierConfig(known_devices=frozenset({DeviceIdentity("cairo", "main")}))
    with pytest.raises(AttributeError):
        config.window_ms = 60_000  # type: ignore[misc]
