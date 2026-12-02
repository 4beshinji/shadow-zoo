"""Canonical, query-chunked registered observed-time event controls.

These are visible empirical and observed-transition controls. They are not a
competing-risk head trained on unprocessed shadow truth. Legacy event functions
remain unchanged; the new version freezes tie order and streams distributions."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, dataclass, field

import numpy as np

from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    validate_time_distribution,
    window_probability_candidates,
)
from shadow_zoo.methods.aia.conditional_window.support import generate_candidates
from shadow_zoo.methods.aia.event_survival.experts import (
    EventExpertConfig,
    _atom_batch,
    _weights,
    competing_risk_distribution,
    competing_risk_exact_time_distribution,
)
from shadow_zoo.methods.common.aia_contracts import (
    CandidateBatch,
    VisibleAIAEpisode,
    validate_visible_episode,
)
from shadow_zoo.methods.common.tabular import COLUMNS

EVENT_EXPERTS = {
    "aia_event_background_empirical_v2": "background_empirical",
    "aia_event_release_empirical_v2": "release_empirical",
    "aia_event_observed_competing_bins_v2": "observed_competing_bins",
    "aia_event_observed_competing_exact_v2": "observed_competing_exact",
}


SCHEMA = "aia-registered-observed-event-v2"


@dataclass(frozen=True)
class RegisteredEventConfig:
    query_chunk: int = 16
    event: EventExpertConfig = field(default_factory=EventExpertConfig)

    def __post_init__(self) -> None:
        if type(self.query_chunk) is not int or self.query_chunk < 1:
            raise ValueError("Event query chunk must be a positive integer")
        if not isinstance(self.event, EventExpertConfig):
            raise ValueError("Event configuration must be validated")
        if any(
            type(value) is not int or value < 1
            for value in (self.event.neighbors, self.event.background_neighbors)
        ):
            raise ValueError("Event neighbor counts must be positive integers")


def event_config(record: dict | None = None) -> RegisteredEventConfig:
    """Parse the versioned benchmark configuration, rejecting unknown fields."""
    record = {} if record is None else record
    if not isinstance(record, dict) or set(record) - {"query_chunk", "event"}:
        raise ValueError("Invalid registered event configuration")
    event = EventExpertConfig(**record.get("event", {}))
    for value in (event.neighbors, event.background_neighbors):
        if type(value) is not int:
            raise ValueError("Event neighbor counts must be positive integers")
    return RegisteredEventConfig(record.get("query_chunk", 16), event)


def _canonical_episode(episode: VisibleAIAEpisode) -> VisibleAIAEpisode:
    validate_visible_episode(episode)
    # All sort keys are visible values. Opaque query/background IDs are excluded.
    return VisibleAIAEpisode(
        episode.release.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True),
        episode.background.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True),
        episode.query.reset_index(drop=True),
    )


def _valid_event_flags(frame) -> bool:
    onset, death = (frame[column].to_numpy(float) for column in ("onset", "death"))
    return bool(
        np.isin(onset, [0, 1]).all()
        and np.isin(death, [0, 1]).all()
        and ((onset + death) <= 1).all()
    )


def _empirical(episode: VisibleAIAEpisode, config: EventExpertConfig, background: bool):
    """Time/QI empirical distribution; flags do not define time support."""
    reference = episode.background if background else episode.release
    weights = _weights(
        episode.query,
        reference,
        episode.background,
        config.background_neighbors if background else config.neighbors,
        config.categorical_penalty,
    )
    weights /= weights.sum(axis=1, keepdims=True)
    times, inverse = np.unique(reference.time.to_numpy(float), return_inverse=True)
    mass = np.zeros((len(episode.query), len(times)))
    for index, atom in enumerate(inverse):
        mass[:, atom] += weights[:, index]
    return _atom_batch(tuple(episode.query.challenge_row_id.astype(str)), times, mass)


def iter_event_distributions(
    name: str,
    episode: VisibleAIAEpisode,
    *,
    config: RegisteredEventConfig = RegisteredEventConfig(),
) -> Iterator[tuple[int, TimeDistributionBatch, dict]]:
    """Yield at most query_chunk rows; no all-query/all-reference buffer is needed."""
    if name not in EVENT_EXPERTS:
        raise ValueError("Unknown registered event expert")
    if not isinstance(config, RegisteredEventConfig):
        raise ValueError("Invalid registered event configuration")
    visible = _canonical_episode(episode)
    for reference in (visible.release, visible.background):
        times = reference.time.to_numpy(float)
        if (times < 0).any() or (times > config.event.horizon).any():
            raise ValueError("Observed time outside declared event horizon")
    flags = {
        source: _valid_event_flags(frame)
        for source, frame in (("release", visible.release), ("background", visible.background))
    }
    mechanism = EVENT_EXPERTS[name]
    fallback = mechanism.startswith("observed_competing") and not all(flags.values())
    for first in range(0, len(visible.query), config.query_chunk):
        chunk = VisibleAIAEpisode(
            visible.release,
            visible.background,
            visible.query.iloc[first : first + config.query_chunk].reset_index(drop=True),
        )
        if mechanism == "background_empirical":
            batch = _empirical(chunk, config.event, True)
        elif mechanism == "release_empirical" or fallback:
            batch = _empirical(chunk, config.event, False)
        elif mechanism == "observed_competing_bins":
            batch = competing_risk_distribution(chunk, config=config.event)
        else:
            batch = competing_risk_exact_time_distribution(chunk, config=config.event)
        yield (
            first,
            batch,
            {
                "schema_version": SCHEMA,
                "expert_id": name,
                "mechanism": mechanism,
                "config": asdict(config),
                "first_query_position": first,
                "query_count": len(batch.query_ids),
                "visible_event_flags_valid": flags,
                "fallback_reason": "visible_event_flag_conflict_release_empirical"
                if fallback
                else None,
                "model_scope": "visible_observed_time_not_unprocessed_survival",
                "fit_lineage": "model_free_visible_episode",
                "endpoint_source": "visible_times",
                "atom_count": len(batch.atom_times),
            },
        )


def decode_registered_event(batch: TimeDistributionBatch) -> np.ndarray:
    """Maximize exact floating-point closed windows with bounded prefix buffers.

    Search bounds are corrected using the same abs(t-a)<=.5 convention as A5.
    Prefix addition error alone uses a 1e-12 tie tolerance, with lower answers
    first. Legacy midpoint decoding is left intact in aia_event_experts.
    """
    validate_time_distribution(batch)
    if len(batch.bin_mass[0]):
        raise ValueError("Registered observed event decoder requires atom support")
    times = batch.atom_times
    candidates = generate_candidates(times, np.array([0.0]))
    left = np.searchsorted(times, candidates - 0.5, side="left")
    right = np.searchsorted(times, candidates + 0.5, side="right")
    # Rounded additions can disagree with abs subtraction at a boundary ULP.
    for indices, previous, direction in ((left, True, -1), (right, False, 1)):
        while True:
            neighbor = indices - 1 if previous else indices
            valid = (neighbor >= 0) & (neighbor < len(times))
            hit = np.abs(times[np.clip(neighbor, 0, len(times) - 1)] - candidates) <= 0.5
            adjust = valid & hit
            if not adjust.any():
                break
            indices[adjust] += direction
    while True:
        valid = left < right
        mismatch = valid & (np.abs(times[np.clip(left, 0, len(times) - 1)] - candidates) > 0.5)
        if not mismatch.any():
            break
        left[mismatch] += 1
    while True:
        valid = right > left
        mismatch = valid & (np.abs(times[np.clip(right - 1, 0, len(times) - 1)] - candidates) > 0.5)
        if not mismatch.any():
            break
        right[mismatch] -= 1
    prefix = np.pad(np.cumsum(batch.atom_mass, axis=1), ((0, 0), (1, 0)))
    answers, best = np.zeros(len(batch.query_ids)), np.full(len(batch.query_ids), -np.inf)
    for first in range(0, len(candidates), 128):
        stop = first + 128
        probability = prefix[:, right[first:stop]] - prefix[:, left[first:stop]]
        # Keep the first candidate within numerical accumulation tolerance of max.
        maxima = probability.max(axis=1)
        position = np.argmax(probability >= maxima[:, None] - 1e-12, axis=1)
        improve = maxima > best + 1e-12
        answers[improve] = candidates[first + position[improve]]
        best[improve] = maxima[improve]
    return answers


def predict_registered_event(
    name: str,
    episode: VisibleAIAEpisode,
    *,
    config: RegisteredEventConfig = RegisteredEventConfig(),
) -> np.ndarray:
    """Decode native coordinates, preserving caller query order and opaque IDs."""
    answers = np.empty(len(episode.query))
    for first, batch, _ in iter_event_distributions(name, episode, config=config):
        answers[first : first + len(batch.query_ids)] = decode_registered_event(batch)
    return answers


def registered_event_window_probability(
    name: str,
    episode: VisibleAIAEpisode,
    candidates: CandidateBatch,
    *,
    config: RegisteredEventConfig = RegisteredEventConfig(),
) -> np.ndarray:
    """Expose the common A5 integrator on any caller-supplied actual coordinates."""
    ids = tuple(episode.query.challenge_row_id.astype(str))
    if candidates.query_ids != ids:
        raise ValueError("Event candidate/query IDs differ")
    result = np.zeros_like(candidates.values)
    for first, batch, _ in iter_event_distributions(name, episode, config=config):
        last = first + len(batch.query_ids)
        chunk = CandidateBatch(
            batch.query_ids,
            candidates.values[first:last],
            candidates.valid[first:last],
            candidates.baseline_index[first:last],
        )
        result[first:last] = window_probability_candidates(batch, chunk)
    return result
