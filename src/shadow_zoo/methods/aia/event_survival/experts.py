"""Visible-input event-time experts with explicit competing exits.

Onset, death and censoring are different observed exits.  The competing-risk
head estimates their discrete transition probabilities; the empirical head
retains exact observed times, including distinct administrative endpoints.
Neither head reads challenge truth or membership labels."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    validate_time_distribution,
)
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode, validate_visible_episode


@dataclass(frozen=True)
class EventExpertConfig:
    horizon: float = 10.0
    bin_width: float = 0.5
    neighbors: int = 128
    background_neighbors: int = 384
    prior_strength: float = 24.0
    smoothing: float = 0.5
    categorical_penalty: float = 2.0

    def __post_init__(self) -> None:
        values = (self.horizon, self.bin_width, self.prior_strength, self.smoothing)
        if any(not np.isfinite(value) or value <= 0 for value in values):
            raise ValueError("Invalid positive event parameter")
        if not np.isclose(self.horizon / self.bin_width, round(self.horizon / self.bin_width)):
            raise ValueError("Bin width must divide horizon")
        if self.neighbors < 1 or self.background_neighbors < 1:
            raise ValueError("Neighbor counts must be positive")
        if not np.isfinite(self.categorical_penalty) or self.categorical_penalty < 0:
            raise ValueError("Invalid categorical penalty")


def competing_mass(onset_hazard: np.ndarray, death_hazard: np.ndarray) -> np.ndarray:
    """Return onset, death and remaining-survival mass for each time bin.

    Shape is ``(queries, bins + 1, 2)``.  The final row stores remaining
    survival in its first channel and zero in its second channel.
    """
    onset = np.asarray(onset_hazard, dtype=float)
    death = np.asarray(death_hazard, dtype=float)
    if onset.ndim != 2 or death.shape != onset.shape or onset.shape[1] == 0:
        raise ValueError("Hazard shape mismatch")
    if not np.isfinite(onset).all() or not np.isfinite(death).all():
        raise ValueError("Nonfinite hazard")
    if (onset < 0).any() or (death < 0).any() or (onset + death > 1).any():
        raise ValueError("Invalid competing hazards")
    result = np.zeros((len(onset), onset.shape[1] + 1, 2), dtype=float)
    survival = np.ones(len(onset), dtype=float)
    for index in range(onset.shape[1]):
        result[:, index, 0] = survival * onset[:, index]
        result[:, index, 1] = survival * death[:, index]
        survival *= 1 - onset[:, index] - death[:, index]
    result[:, -1, 0] = survival
    return result


def _validate_reference(frame: pd.DataFrame, config: EventExpertConfig) -> None:
    time = frame.time.to_numpy(dtype=float)
    onset = frame.onset.to_numpy(dtype=float)
    death = frame.death.to_numpy(dtype=float)
    if (time < 0).any() or (time > config.horizon).any():
        raise ValueError("Observed time outside horizon")
    if not np.isin(onset, [0, 1]).all() or not np.isin(death, [0, 1]).all():
        raise ValueError("Event indicators must be binary")
    if (onset + death > 1).any():
        raise ValueError("Onset and death are mutually exclusive")


def _weights(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    background: pd.DataFrame,
    neighbors: int,
    penalty: float,
) -> np.ndarray:
    columns = ["age", "SBP", "TG", "HDL", "ALT"]
    scale = background[columns].std(ddof=0).to_numpy(dtype=float)
    scale = np.where(scale > 0, scale, 1.0)
    numeric = (
        query[columns].to_numpy(dtype=float)[:, None, :]
        - reference[columns].to_numpy(dtype=float)[None, :, :]
    ) / scale
    distance = np.square(numeric).sum(axis=2)
    for column in ("sex", "prefecture"):
        distance += penalty * (
            query[column].astype(str).to_numpy()[:, None]
            != reference[column].astype(str).to_numpy()[None, :]
        )
    result = np.zeros_like(distance)
    count = min(neighbors, len(reference))
    for row, distances in enumerate(distance):
        selected = np.argsort(distances, kind="stable")[:count]
        radius = max(float(np.sqrt(distances[selected[-1]])), 1e-6)
        result[row, selected] = np.exp(-0.5 * distances[selected] / radius**2)
    return result


def _transition_counts(
    time: np.ndarray,
    onset: np.ndarray,
    death: np.ndarray,
    weights: np.ndarray,
    config: EventExpertConfig,
) -> np.ndarray:
    """Weighted onset/death/censor/continuation counts among those at risk."""
    bins = round(config.horizon / config.bin_width)
    exit_bin = np.clip(np.ceil(time / config.bin_width).astype(int) - 1, 0, bins - 1)
    counts = np.zeros((len(weights), bins, 4), dtype=float)
    for index in range(bins):
        at_exit = exit_bin == index
        counts[:, index, 0] = weights[:, at_exit & onset].sum(axis=1)
        counts[:, index, 1] = weights[:, at_exit & death].sum(axis=1)
        counts[:, index, 2] = weights[:, at_exit & ~(onset | death)].sum(axis=1)
        counts[:, index, 3] = weights[:, exit_bin > index].sum(axis=1)
    return counts


def _counts(frame: pd.DataFrame, weights: np.ndarray, config: EventExpertConfig) -> np.ndarray:
    return _transition_counts(
        frame.time.to_numpy(dtype=float),
        frame.onset.to_numpy(dtype=bool),
        frame.death.to_numpy(dtype=bool),
        weights,
        config,
    )


def observed_transition_mass(transition: np.ndarray) -> np.ndarray:
    """Convert onset/death/censor/continuation probabilities to observed exits.

    The returned final column is administrative survival at the horizon.
    Censored people exit at their censor time and never become fake event-free
    observations in later bins.
    """
    values = np.asarray(transition, dtype=float)
    if values.ndim != 3 or values.shape[2] != 4 or values.shape[1] == 0:
        raise ValueError("Invalid transition shape")
    if (
        not np.isfinite(values).all()
        or (values < 0).any()
        or not np.allclose(values.sum(axis=2), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid transition probabilities")
    mass = np.zeros((len(values), values.shape[1] + 1), dtype=float)
    survival = np.ones(len(values), dtype=float)
    for index in range(values.shape[1]):
        mass[:, index] = survival * values[:, index, :3].sum(axis=1)
        survival *= values[:, index, 3]
    mass[:, -1] = survival
    return mass


def _atom_batch(ids: tuple[str, ...], times: np.ndarray, mass: np.ndarray) -> TimeDistributionBatch:
    batch = TimeDistributionBatch(ids, np.array([]), np.zeros((len(ids), 0)), times, mass, {})
    validate_time_distribution(batch)
    return batch


def bayes_window_actions(batch: TimeDistributionBatch, *, tolerance: float = 0.5) -> np.ndarray:
    """Choose a maximum-mass closed window on discrete observed-time support."""
    validate_time_distribution(batch)
    if batch.bin_mass.shape[1]:
        raise ValueError("This action requires atom-only support")
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Invalid tolerance")
    times = batch.atom_times
    ends = np.searchsorted(times, times + 2 * tolerance, side="right")
    answers = np.empty(len(batch.query_ids), dtype=float)
    for row, weights in enumerate(batch.atom_mass):
        cumulative = np.r_[0.0, np.cumsum(weights)]
        mass = cumulative[ends] - cumulative[np.arange(len(times))]
        best = int(np.argmax(mass))
        answers[row] = (times[best] + times[ends[best] - 1]) / 2
    return answers


def local_empirical_distribution(
    episode: VisibleAIAEpisode,
    *,
    config: EventExpertConfig = EventExpertConfig(),
    background_only: bool = False,
) -> TimeDistributionBatch:
    """Exact-time local empirical reference, optionally from background alone."""
    validate_visible_episode(episode)
    reference = episode.background if background_only else episode.release
    _validate_reference(reference, config)
    weights = _weights(
        episode.query,
        reference,
        episode.background,
        config.background_neighbors if background_only else config.neighbors,
        config.categorical_penalty,
    )
    weights /= weights.sum(axis=1, keepdims=True)
    times, inverse = np.unique(reference.time.to_numpy(dtype=float), return_inverse=True)
    mass = np.zeros((len(episode.query), len(times)), dtype=float)
    for index, atom in enumerate(inverse):
        mass[:, atom] += weights[:, index]
    return _atom_batch(tuple(episode.query.challenge_row_id.astype(str)), times, mass)


def competing_risk_distribution(
    episode: VisibleAIAEpisode,
    *,
    config: EventExpertConfig = EventExpertConfig(),
) -> TimeDistributionBatch:
    """Shrunk local posterior for observed time under three competing exits."""
    validate_visible_episode(episode)
    _validate_reference(episode.release, config)
    _validate_reference(episode.background, config)
    public_weights = _weights(
        episode.query,
        episode.background,
        episode.background,
        config.background_neighbors,
        config.categorical_penalty,
    )
    release_weights = _weights(
        episode.query,
        episode.release,
        episode.background,
        config.neighbors,
        config.categorical_penalty,
    )
    public = _counts(episode.background, public_weights, config) + config.smoothing
    public /= public.sum(axis=2, keepdims=True)
    posterior = _counts(episode.release, release_weights, config) + config.prior_strength * public
    posterior /= posterior.sum(axis=2, keepdims=True)
    mass = observed_transition_mass(posterior)
    # The last column and final bin both represent the horizon atom.
    mass[:, -2] += mass[:, -1]
    times = np.arange(1, mass.shape[1], dtype=float) * config.bin_width
    return _atom_batch(
        tuple(episode.query.challenge_row_id.astype(str)),
        times,
        mass[:, :-1],
    )


def competing_risk_exact_time_distribution(
    episode: VisibleAIAEpisode,
    *,
    config: EventExpertConfig = EventExpertConfig(),
) -> TimeDistributionBatch:
    """Place each competing-exit bin's mass on visible exact C times.

    The local empirical distribution supplies only within-bin time weights.
    A bin with no local exact-time support keeps its right-edge atom. This
    preserves the competing-risk bin masses and does not use attack truth.
    """
    binned = competing_risk_distribution(episode, config=config)
    empirical = local_empirical_distribution(episode, config=config)
    edges = binned.atom_times
    exact = empirical.atom_times
    destinations = np.clip(
        np.ceil(exact / config.bin_width).astype(int) - 1,
        0,
        len(edges) - 1,
    )
    times = np.unique(np.concatenate((edges, exact)))
    mass = np.zeros((len(binned.query_ids), len(times)), dtype=float)
    for bin_index, right_edge in enumerate(edges):
        source = destinations == bin_index
        local = empirical.atom_mass[:, source]
        totals = local.sum(axis=1)
        supported = totals > 0
        if source.any():
            indices = np.searchsorted(times, exact[source])
            mass[:, indices] += np.divide(
                binned.atom_mass[:, bin_index, None] * local,
                totals[:, None],
                out=np.zeros_like(local),
                where=supported[:, None],
            )
        mass[~supported, np.searchsorted(times, right_edge)] += binned.atom_mass[
            ~supported, bin_index
        ]
    return _atom_batch(binned.query_ids, times, mass)
