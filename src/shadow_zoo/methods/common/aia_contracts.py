"""Common AIA data contracts shared by the A0-A8 capability roadmap.

Frozen dataclasses deep-copy DataFrames and copy ndarrays into read-only
storage, so a caller cannot mutate the stored inputs through its own references.
Making the type frozen alone is not treated as mutation prevention. Semantic
validation is a separate, explicit step that rejects extra fields instead of
silently dropping them."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.tabular import COLUMNS, QI, validate_visible

AIA_TRUTH_COLUMNS = ("challenge_row_id", "label", "time", "onset", "is_rare")


def _readonly_array(values: np.ndarray, dtype) -> np.ndarray:
    result = np.asarray(values, dtype=dtype).copy()
    result.flags.writeable = False
    return result


def _copy_frame(frame: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Expected a DataFrame")
    return frame.copy(deep=True)


@dataclass(frozen=True)
class VisibleAIAEpisode:
    """One target's visible inputs; no true member ID and no truth column."""

    release: pd.DataFrame
    background: pd.DataFrame
    query: pd.DataFrame

    def __post_init__(self) -> None:
        object.__setattr__(self, "release", _copy_frame(self.release))
        object.__setattr__(self, "background", _copy_frame(self.background))
        object.__setattr__(self, "query", _copy_frame(self.query))


@dataclass(frozen=True)
class AIAPrediction:
    """A single expert's time answers, joined to truth by challenge_row_id."""

    query_ids: tuple[str, ...]
    time_hat: np.ndarray
    expert_id: str
    boundary_policy: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "query_ids", tuple(str(v) for v in self.query_ids))
        object.__setattr__(self, "time_hat", _readonly_array(self.time_hat, np.float64))


@dataclass(frozen=True)
class CandidateBatch:
    """One expert's candidate set per query row; padding is also finite."""

    query_ids: tuple[str, ...]
    values: np.ndarray
    valid: np.ndarray
    baseline_index: np.ndarray

    def __post_init__(self) -> None:
        object.__setattr__(self, "query_ids", tuple(str(v) for v in self.query_ids))
        object.__setattr__(self, "values", _readonly_array(self.values, np.float64))
        object.__setattr__(self, "valid", _readonly_array(self.valid, bool))
        object.__setattr__(self, "baseline_index", _readonly_array(self.baseline_index, np.int64))


@dataclass(frozen=True)
class EvaluationContext:
    """Training/evaluation-only metadata; never passed to a predictor."""

    episode_id: str
    population_id: str
    lineage_id: str
    family: str
    split: str
    truth: pd.DataFrame

    def __post_init__(self) -> None:
        object.__setattr__(self, "truth", _copy_frame(self.truth))


def validate_visible_episode(episode: VisibleAIAEpisode) -> None:
    """Reject extra fields at the process boundary via the shared validator."""
    validate_visible(episode.release, COLUMNS)
    validate_visible(episode.background, COLUMNS, "record_id")
    validate_visible(episode.query, QI, "challenge_row_id")


def validate_prediction(prediction: AIAPrediction) -> None:
    ids = prediction.query_ids
    if not ids or len(set(ids)) != len(ids) or any(not i for i in ids):
        raise ValueError("Invalid prediction IDs")
    values = prediction.time_hat
    if values.ndim != 1 or values.shape != (len(ids),):
        raise ValueError("Prediction shape mismatch")
    if not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError("Invalid time_hat")
    if not prediction.expert_id:
        raise ValueError("Missing expert_id")
    if not prediction.boundary_policy:
        raise ValueError("Missing boundary_policy")


def validate_candidate_batch(batch: CandidateBatch) -> None:
    ids = batch.query_ids
    if not ids or len(set(ids)) != len(ids) or any(not i for i in ids):
        raise ValueError("Invalid candidate IDs")
    n = len(ids)
    if batch.values.ndim != 2 or batch.values.shape[0] != n or batch.values.shape[1] < 1:
        raise ValueError("Invalid candidate values shape")
    if batch.valid.shape != batch.values.shape:
        raise ValueError("Candidate validity shape mismatch")
    if not np.isfinite(batch.values).all():
        raise ValueError("Candidate values must be finite")
    if batch.baseline_index.shape != (n,):
        raise ValueError("Baseline index shape mismatch")
    index = batch.baseline_index
    if (index < 0).any() or (index >= batch.values.shape[1]).any():
        raise ValueError("Baseline index out of range")
    if not batch.valid[np.arange(n), index].all():
        raise ValueError("Baseline index must be a valid candidate")
