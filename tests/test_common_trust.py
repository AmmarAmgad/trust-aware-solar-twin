"""Contract C9: trust state and gate in `trusttwin.common.trust` (P0.7).

P0.7 fixes the shape: a score from 0 to 100, three states, cut-offs that come from config, and a
gate that passes only `normal`. P3.4 computes the real score and tunes the cut-offs; these tests
pin what every decision (P4.1, P4.2) and the response (P3.5) can rely on (hard rule 9, FR-TRS-02,
FR-TRS-03).
"""

import dataclasses
import math

import pytest

from trusttwin.common import (
    DeviceIdentity,
    TrustAssessment,
    TrustState,
    TrustThresholds,
    classify_trust,
    trust_gate,
)

CAIRO_MAIN = DeviceIdentity("cairo", "main")
T0 = 1_765_500_000_000


def test_three_states_with_stable_names() -> None:
    # The names are stored in SQLite (C4) and shown by the API (C12), so they are part of C9.
    assert [s.value for s in TrustState] == ["normal", "suspect", "isolated"]
    assert TrustState("suspect") is TrustState.SUSPECT


def test_default_thresholds() -> None:
    thresholds = TrustThresholds()
    assert (thresholds.normal_min, thresholds.suspect_min) == (70.0, 40.0)


@pytest.mark.parametrize(
    ("score", "state"),
    [
        (100.0, TrustState.NORMAL),
        (70.0, TrustState.NORMAL),
        (69.999, TrustState.SUSPECT),
        (40.0, TrustState.SUSPECT),
        (39.999, TrustState.ISOLATED),
        (0.0, TrustState.ISOLATED),
        (85, TrustState.NORMAL),
    ],
)
def test_classify_on_every_boundary(score: float, state: TrustState) -> None:
    assert classify_trust(score) is state


def test_thresholds_come_from_config() -> None:
    strict = TrustThresholds.from_config({"normal_min": 90, "suspect_min": 60})
    assert classify_trust(85.0, strict) is TrustState.SUSPECT
    assert classify_trust(85.0) is TrustState.NORMAL


def test_config_may_set_only_one_threshold() -> None:
    assert TrustThresholds.from_config({"normal_min": 80}) == TrustThresholds(normal_min=80.0)
    assert TrustThresholds.from_config({}) == TrustThresholds()


def test_config_rejects_unknown_keys() -> None:
    # A typo such as "normal_mni" must fail loudly, not silently keep the default.
    with pytest.raises(ValueError, match="normal_mni"):
        TrustThresholds.from_config({"normal_mni": 80})


@pytest.mark.parametrize(
    ("normal_min", "suspect_min"),
    [(40.0, 70.0), (50.0, 50.0), (101.0, 40.0), (70.0, 0.0), (70.0, -1.0), (math.nan, 40.0)],
)
def test_bad_thresholds_are_rejected(normal_min: float, suspect_min: float) -> None:
    with pytest.raises(ValueError):
        TrustThresholds(normal_min=normal_min, suspect_min=suspect_min)


@pytest.mark.parametrize("score", [-0.1, 100.1, math.nan, math.inf, True, "80"])
def test_scores_outside_0_to_100_are_rejected(score: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        classify_trust(score)  # type: ignore[arg-type]


def test_assessment_from_score_uses_the_thresholds() -> None:
    assessment = TrustAssessment.from_score(CAIRO_MAIN, 55.0, T0)
    assert assessment == TrustAssessment(CAIRO_MAIN, 55.0, TrustState.SUSPECT, T0)


def test_assessment_may_keep_a_state_its_score_alone_would_not_give() -> None:
    # P3.4 may hold a node isolated until it has recovered for a while (hysteresis), so the state
    # is stored, not recomputed from the score.
    held = TrustAssessment(CAIRO_MAIN, 75.0, TrustState.ISOLATED, T0)
    assert held.state is TrustState.ISOLATED
    assert not trust_gate(held)


@pytest.mark.parametrize(
    "bad",
    [
        {"score": 120.0},
        {"score": math.nan},
        {"state": "normal"},
        {"ts_ms": 1.5},
        {"ts_ms": -1},
        {"identity": "cairo/main"},
    ],
)
def test_assessment_rejects_bad_fields(bad: dict[str, object]) -> None:
    fields = {"identity": CAIRO_MAIN, "score": 80.0, "state": TrustState.NORMAL, "ts_ms": T0}
    with pytest.raises((ValueError, TypeError)):
        TrustAssessment(**(fields | bad))  # type: ignore[arg-type]


def test_assessment_is_immutable() -> None:
    assessment = TrustAssessment.from_score(CAIRO_MAIN, 90.0, T0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        assessment.state = TrustState.NORMAL  # type: ignore[misc]


@pytest.mark.parametrize(
    ("state", "passes"),
    [(TrustState.NORMAL, True), (TrustState.SUSPECT, False), (TrustState.ISOLATED, False)],
)
def test_gate_passes_only_normal(state: TrustState, passes: bool) -> None:
    assert trust_gate(TrustAssessment(CAIRO_MAIN, 50.0, state, T0)) is passes


def test_gate_refuses_anything_that_is_not_an_assessment() -> None:
    # Fail closed: a bare score or a state string never opens the gate.
    for not_an_assessment in (100.0, "normal", TrustState.NORMAL, None):
        with pytest.raises(TypeError):
            trust_gate(not_an_assessment)  # type: ignore[arg-type]
