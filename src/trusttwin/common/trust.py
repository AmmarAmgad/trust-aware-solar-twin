"""Trust state and gate (contract C9, owner P0.7, score built in P3.4).

Every node has a trust score from 0 to 100 and one of three states. The gate is the single place
that says whether a node's data may drive a decision: cleaning (P4.1), energy (P4.2) and the
autonomous response (P3.5) all call `trust_gate`, and it passes only `normal` (hard rule 9,
FR-TRS-03). Keeping the gate this small and in `common` means there is one definition of
"trusted" for the whole system, and every caller can be tested against it.

P0.7 fixes the shape and the defaults. P3.4 computes the score from the cryptographic checks, the
twin residual and the reference witness, and tunes the cut-offs; because the cut-offs are a
`TrustThresholds` value read from config, experiments can vary them without code changes.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum

from trusttwin.common.identity import DeviceIdentity

SCORE_MIN = 0.0
SCORE_MAX = 100.0


class TrustState(StrEnum):
    """A node's trust state. The values are stored (C4) and shown (C12), so they never change."""

    NORMAL = "normal"
    SUSPECT = "suspect"
    ISOLATED = "isolated"


def _check_score(score: float, name: str = "score") -> float:
    """A real number in [0, 100]; bools, strings, NaN and infinities are refused."""
    if isinstance(score, bool) or not isinstance(score, int | float):
        raise TypeError(f"{name} must be a number, got {type(score).__name__}")
    if not (math.isfinite(score) and SCORE_MIN <= score <= SCORE_MAX):
        raise ValueError(f"{name} must be between {SCORE_MIN:g} and {SCORE_MAX:g}, got {score}")
    return float(score)


@dataclass(frozen=True, slots=True)
class TrustThresholds:
    """Cut-offs between the states: score >= `normal_min` is normal, >= `suspect_min` suspect.

    The defaults are placeholders until P3.4 measures false positives and time to isolation.
    """

    normal_min: float = 70.0
    suspect_min: float = 40.0

    def __post_init__(self) -> None:
        normal = _check_score(self.normal_min, "normal_min")
        suspect = _check_score(self.suspect_min, "suspect_min")
        if not SCORE_MIN < suspect < normal:
            raise ValueError(
                f"need 0 < suspect_min < normal_min, got suspect_min={suspect}, normal_min={normal}"
            )
        object.__setattr__(self, "normal_min", normal)
        object.__setattr__(self, "suspect_min", suspect)

    @classmethod
    def from_config(cls, config: Mapping[str, float]) -> "TrustThresholds":
        """Build from a config section such as `{"normal_min": 80}`; missing keys keep defaults.

        Unknown keys are refused so a typo cannot silently fall back to a default.
        """
        known = {f.name for f in fields(cls)}
        unknown = sorted(set(config) - known)
        if unknown:
            raise ValueError(f"unknown trust threshold keys {unknown}; known: {sorted(known)}")
        return cls(**dict(config))


def classify_trust(score: float, thresholds: TrustThresholds | None = None) -> TrustState:
    """The state a score alone gives under `thresholds` (the defaults when None)."""
    score = _check_score(score)
    limits = thresholds or TrustThresholds()
    if score >= limits.normal_min:
        return TrustState.NORMAL
    if score >= limits.suspect_min:
        return TrustState.SUSPECT
    return TrustState.ISOLATED


@dataclass(frozen=True, slots=True)
class TrustAssessment:
    """The trust of one node at one time: what the gate looks at and what the store keeps.

    The state is stored rather than recomputed from the score, because P3.4 may hold a node in a
    state for a while (for example isolated until it has recovered for some minutes).
    """

    identity: DeviceIdentity
    score: float
    state: TrustState
    ts_ms: int

    def __post_init__(self) -> None:
        if not isinstance(self.identity, DeviceIdentity):
            raise TypeError("identity must be a DeviceIdentity")
        object.__setattr__(self, "score", _check_score(self.score))
        if not isinstance(self.state, TrustState):
            raise TypeError("state must be a TrustState")
        if isinstance(self.ts_ms, bool) or not isinstance(self.ts_ms, int):
            raise TypeError("ts_ms must be int milliseconds (Clock.now_ms)")
        if self.ts_ms < 0:
            raise ValueError("ts_ms must not be negative")

    @classmethod
    def from_score(
        cls,
        identity: DeviceIdentity,
        score: float,
        ts_ms: int,
        thresholds: TrustThresholds | None = None,
    ) -> "TrustAssessment":
        """An assessment whose state is what the score gives under `thresholds`."""
        return cls(identity, score, classify_trust(score, thresholds), ts_ms)


def trust_gate(assessment: TrustAssessment) -> bool:
    """True only if this node's data may drive a decision: its state is `normal`.

    Fails closed: anything that is not a TrustAssessment raises instead of passing.
    """
    if not isinstance(assessment, TrustAssessment):
        raise TypeError(f"trust_gate needs a TrustAssessment, got {type(assessment).__name__}")
    return assessment.state is TrustState.NORMAL
