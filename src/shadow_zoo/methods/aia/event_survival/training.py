"""Population-fitted joint observed-exit prior, separate from processed-C controls.

The target is the observed exit law under a declared follow-up regime, not an
identified uncensored clinical lifetime. No post-censor risk rows are created.
Fixed administrative censoring retains its exact atom; variable censoring is
approximated uniformly within bins. All four transitions share one classifier."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from shadow_zoo.methods.aia.conditional_window.distribution import (
    COMPONENTS,
    TimeDistributionBatch,
    validate_time_distribution,
    window_probability_candidates,
)
from shadow_zoo.methods.aia.conditional_window.support import (
    build_candidate_batch,
    generate_candidates,
)
from shadow_zoo.methods.common.aia_contracts import (
    CandidateBatch,
    VisibleAIAEpisode,
    validate_visible_episode,
)
from shadow_zoo.methods.common.tabular import QI

EXPERT_ID = "aia_shadow_joint_exit_prior_v1"


SCHEMA = "aia-shadow-joint-exit-prior-v1"


NUMERIC = ("age", "SBP", "TG", "HDL", "ALT")


CATEGORICAL = ("sex", "prefecture")


TRAIN_COLUMNS = (*QI, "time", "onset", "death")


@dataclass(frozen=True)
class EventPriorConfig:
    horizon: float = 10.0
    bin_width: float = 0.5
    administrative_censor: float | None = 10.0
    n_estimators: int = 32
    max_depth: int = 10
    min_samples_leaf: int = 30
    seed: int = 2610017001
    query_chunk: int = 16

    def __post_init__(self) -> None:
        if any(not np.isfinite(v) or v <= 0 for v in (self.horizon, self.bin_width)):
            raise ValueError("Invalid event support")
        if self.bin_width > self.horizon:
            raise ValueError("Bin width exceeds horizon")
        if self.administrative_censor is not None and (
            not np.isfinite(self.administrative_censor)
            or self.administrative_censor != self.horizon
        ):
            raise ValueError("Fixed administrative endpoint must equal declared horizon")
        if (
            any(
                type(v) is not int or v < 1
                for v in (
                    self.n_estimators,
                    self.max_depth,
                    self.min_samples_leaf,
                    self.query_chunk,
                )
            )
            or type(self.seed) is not int
            or self.seed < 0
        ):
            raise ValueError("Invalid event fit configuration")


@dataclass
class FittedEventPrior:
    config: EventPriorConfig
    classifier: RandomForestClassifier
    categories: dict[str, tuple[str, ...]]
    numeric_bounds: np.ndarray
    transition_prior: np.ndarray
    fit_populations: tuple[str, ...]
    fit_lineages: tuple[str, ...]
    risk_counts: np.ndarray
    fit_people: int
    feature_names: tuple[str, ...]


def bin_edges(config: EventPriorConfig) -> np.ndarray:
    """Preserve a day-converted endpoint instead of rounding it to ten years."""
    return np.r_[np.arange(0.0, config.horizon, config.bin_width), config.horizon]


def _validate_training(frame: pd.DataFrame, config: EventPriorConfig) -> None:
    if not isinstance(frame, pd.DataFrame) or set(frame.columns) != set(TRAIN_COLUMNS):
        raise ValueError("Unprocessed training truth schema differs")
    values = frame.loc[:, [*NUMERIC, "time", "onset", "death"]].to_numpy(float)
    if not len(frame) or not np.isfinite(values).all():
        raise ValueError("Nonfinite or empty training truth")
    if frame.loc[:, CATEGORICAL].isna().any().any():
        raise ValueError("Missing training category")
    if not np.isin(frame.onset, [0, 1]).all() or not np.isin(frame.death, [0, 1]).all():
        raise ValueError("Training event flags must be binary")
    if (frame.onset + frame.death > 1).any():
        raise ValueError("Training event exits must be mutually exclusive")
    if (frame.time < 0).any() or (frame.time > config.horizon).any():
        raise ValueError("Training time outside declared support")
    if config.administrative_censor is not None:
        censored = (frame.onset + frame.death) == 0
        if (frame.loc[censored, "time"] != config.administrative_censor).any():
            raise ValueError("Censor observations conflict with fixed regime")
        if (frame.loc[~censored, "time"] >= config.horizon).any():
            raise ValueError("Events at administrative censor conflict with observation rule")


def risk_set_rows(frame: pd.DataFrame, config: EventPriorConfig) -> tuple[np.ndarray, ...]:
    """Return person position, bin, joint class: onset=0/death=1/censor=2/continue=3.

    Bins are right closed; time zero exits in the first bin. Each person has
    exactly one exit, and no rows after that observed exit, including censoring.
    """
    _validate_training(frame, config)
    edges = bin_edges(config)
    exit_bin = np.maximum(0, np.searchsorted(edges[1:], frame.time.to_numpy(), side="left"))
    lengths = exit_bin + 1
    person = np.repeat(np.arange(len(frame)), lengths)
    index = np.concatenate([np.arange(length) for length in lengths])
    outcome = np.full(len(person), 3, dtype=int)
    at_exit = index == exit_bin[person]
    exits = np.where(frame.onset.to_numpy() == 1, 0, np.where(frame.death.to_numpy() == 1, 1, 2))
    outcome[at_exit] = exits[person[at_exit]]
    return person, index, outcome


def _features(frame: pd.DataFrame, categories: dict) -> tuple[np.ndarray, tuple[str, ...]]:
    arrays = [frame.loc[:, NUMERIC].to_numpy(float)]
    names = list(NUMERIC)
    for name in CATEGORICAL:
        arrays.append(frame[name].astype(str).to_numpy()[:, None] == np.asarray(categories[name]))
        names.extend(f"{name}={value}" for value in categories[name])
    return np.concatenate(arrays, axis=1).astype(float), tuple(names)


def fit_event_prior(
    cohorts: list[dict],
    *,
    config: EventPriorConfig = EventPriorConfig(),
    excluded_populations: tuple[str, ...] = (),
    excluded_lineages: tuple[str, ...] = (),
) -> FittedEventPrior:
    """Fit actual unprocessed population cohorts; lineage duplicates are rejected.

    A cohort is one population's pooled, nonoverlapping true clinical rows.
    Repeating those rows once per processed release family is not accepted as
    additional populations. Weight each population equally; risk exposures
    remain exposures and are not divided by each person's follow-up length.
    """
    if not cohorts:
        raise ValueError("No training cohorts")
    populations, lineages, frames = [], [], []
    for cohort in cohorts:
        if set(cohort) != {"population_id", "lineage_id", "frame"}:
            raise ValueError("Invalid unprocessed cohort contract")
        population, lineage = cohort["population_id"], cohort["lineage_id"]
        if (
            not isinstance(population, str)
            or not population
            or not isinstance(lineage, str)
            or not lineage
        ):
            raise ValueError("Invalid population/lineage identity")
        if population in populations or lineage in lineages:
            raise ValueError("Duplicate population or unprocessed lineage")
        if population in excluded_populations or lineage in excluded_lineages:
            raise ValueError("Held-out population/lineage entered fit")
        _validate_training(cohort["frame"], config)
        populations.append(population)
        lineages.append(lineage)
        frames.append(cohort["frame"].loc[:, TRAIN_COLUMNS].copy())
    categories = {
        name: tuple(sorted(set(pd.concat(frames)[name].astype(str)))) for name in CATEGORICAL
    }
    features, outcomes, weights = [], [], []
    counts = np.zeros((len(bin_edges(config)) - 1, 4))
    people = pd.concat(frames, ignore_index=True)
    bounds = np.stack(
        [people.loc[:, NUMERIC].min().to_numpy(float), people.loc[:, NUMERIC].max().to_numpy(float)]
    )
    for frame in frames:
        person, index, outcome = risk_set_rows(frame, config)
        qi, names = _features(frame, categories)
        edges = bin_edges(config)
        features.append(np.column_stack([qi[person], edges[index], edges[index + 1]]))
        outcomes.append(outcome)
        weight = np.full(len(person), 1.0 / len(frames) / len(frame))
        weights.append(weight)
        np.add.at(counts, (index, outcome), weight)
    x, y, weight = np.concatenate(features), np.concatenate(outcomes), np.concatenate(weights)
    # Sorting only actual features/outcomes/weights removes opaque ID and cohort
    # order from bootstrap sampling. Multiplicity is deliberately retained.
    order = np.lexsort(tuple(np.column_stack([x, y, weight])[:, ::-1].T))
    classifier = RandomForestClassifier(
        n_estimators=config.n_estimators,
        max_depth=config.max_depth,
        min_samples_leaf=config.min_samples_leaf,
        random_state=config.seed,
        n_jobs=1,
    ).fit(x[order], y[order], sample_weight=weight[order])
    if (counts.sum(axis=1) == 0).any():
        raise ValueError("Declared support has an unsupported risk bin")
    prior = counts / counts.sum(axis=1, keepdims=True)
    result = FittedEventPrior(
        config,
        classifier,
        categories,
        bounds,
        prior,
        tuple(sorted(populations)),
        tuple(sorted(lineages)),
        counts,
        len(people),
        (*names, "bin_left", "bin_right"),
    )
    validate_event_prior(result)
    return result


def validate_event_prior(model: FittedEventPrior) -> None:
    if not isinstance(model, FittedEventPrior) or not isinstance(model.config, EventPriorConfig):
        raise ValueError("Invalid event prior checkpoint")
    model.config.__post_init__()
    bins = len(bin_edges(model.config)) - 1
    if (
        set(model.categories) != set(CATEGORICAL)
        or any(
            not values
            or tuple(sorted(set(values))) != values
            or any(not isinstance(value, str) or not value for value in values)
            for values in model.categories.values()
        )
        or model.numeric_bounds.shape != (2, len(NUMERIC))
        or not np.isfinite(model.numeric_bounds).all()
        or (model.numeric_bounds[0] > model.numeric_bounds[1]).any()
        or model.transition_prior.shape != (bins, 4)
        or model.risk_counts.shape != (bins, 4)
        or not np.isfinite(model.risk_counts).all()
        or (model.risk_counts < 0).any()
        or (model.risk_counts.sum(axis=1) <= 0).any()
        or not np.isfinite(model.transition_prior).all()
        or (model.transition_prior < 0).any()
        or not np.allclose(model.transition_prior.sum(axis=1), 1, rtol=0, atol=1e-12)
        or not np.allclose(
            model.transition_prior,
            model.risk_counts / model.risk_counts.sum(axis=1, keepdims=True),
            rtol=0,
            atol=1e-12,
        )
        or not model.fit_populations
        or not model.fit_lineages
        or len(set(model.fit_populations)) != len(model.fit_populations)
        or len(set(model.fit_lineages)) != len(model.fit_lineages)
        or len(model.fit_populations) != len(model.fit_lineages)
        or type(model.fit_people) is not int
        or model.fit_people < 1
    ):
        raise ValueError("Invalid event prior metadata or probabilities")
    dummy = pd.DataFrame([{name: 0 for name in QI}])
    _, names = _features(dummy, model.categories)
    classes = np.asarray(model.classifier.classes_)
    if (
        model.feature_names != (*names, "bin_left", "bin_right")
        or model.classifier.n_features_in_ != len(model.feature_names)
        or classes.ndim != 1
        or not len(classes)
        or not np.isin(classes, np.arange(4)).all()
        or len(set(classes)) != len(classes)
        or model.classifier.n_jobs != 1
    ):
        raise ValueError("Invalid joint head feature/class contract")


def _transition_distribution(
    ids: tuple[str, ...],
    transitions: np.ndarray,
    config: EventPriorConfig,
) -> TimeDistributionBatch:
    n, bins, _ = transitions.shape
    survival = np.ones(n)
    mass = np.zeros((n, bins))
    atom = np.zeros((n, 1 if config.administrative_censor is not None else 0))
    components = {name: np.zeros(n) for name in COMPONENTS}
    for index in range(bins):
        exits = survival[:, None] * transitions[:, index, :3]
        components["onset"] += exits[:, 0]
        components["death"] += exits[:, 1]
        components["censor"] += exits[:, 2]
        mass[:, index] = exits[:, :2].sum(axis=1)
        if config.administrative_censor is None:
            mass[:, index] += exits[:, 2]
        else:
            atom[:, 0] += exits[:, 2]
        survival *= transitions[:, index, 3]
    # The declared finite observed support makes continuation at the last bin
    # impossible. Never silently convert a fitted survival residual to ten.
    if not np.allclose(survival, 0, rtol=0, atol=1e-12):
        raise ValueError("Residual survival outside declared observed support")
    batch = TimeDistributionBatch(
        ids,
        bin_edges(config),
        mass,
        np.array([] if config.administrative_censor is None else [config.administrative_censor]),
        atom,
        components,
    )
    validate_time_distribution(batch)
    return batch


def iter_event_prior(
    model: FittedEventPrior,
    episode: VisibleAIAEpisode,
    *,
    population_id: str | None = None,
    lineage_id: str | None = None,
) -> Iterator[tuple[int, TimeDistributionBatch, dict]]:
    """Bounded visible-only inference; query outcomes/IDs never become features."""
    validate_event_prior(model)
    validate_visible_episode(episode)
    if (population_id is None) != (lineage_id is None):
        raise ValueError("Provide both population and lineage context")
    if population_id in model.fit_populations or lineage_id in model.fit_lineages:
        raise ValueError("Known fit population/lineage entered held-out inference")
    config, edges = model.config, bin_edges(model.config)
    for first in range(0, len(episode.query), config.query_chunk):
        frame = episode.query.iloc[first : first + config.query_chunk]
        qi, _ = _features(frame, model.categories)
        numeric = frame.loc[:, NUMERIC].to_numpy(float)
        unsupported = (
            (numeric < model.numeric_bounds[0]) | (numeric > model.numeric_bounds[1])
        ).any(axis=1)
        for name in CATEGORICAL:
            unsupported |= ~np.isin(frame[name].astype(str).to_numpy(), model.categories[name])
        n, bins = len(frame), len(edges) - 1
        features = np.column_stack(
            [
                np.repeat(qi, bins, axis=0),
                np.tile(edges[:-1], n),
                np.tile(edges[1:], n),
            ]
        )
        raw = model.classifier.predict_proba(features)
        if (
            raw.shape != (n * bins, len(model.classifier.classes_))
            or not np.isfinite(raw).all()
            or (raw < 0).any()
            or not np.allclose(raw.sum(axis=1), 1, rtol=0, atol=1e-12)
        ):
            raise ValueError("Invalid fitted joint probabilities")
        joint = np.zeros((n * bins, 4))
        joint[:, model.classifier.classes_.astype(int)] = raw
        joint = joint.reshape(n, bins, 4)
        joint[unsupported] = model.transition_prior
        # Structural observation constraints are part of the declared regime.
        if config.administrative_censor is not None:
            joint[:, :-1, 2] = 0
        joint[:, -1, 3] = 0
        totals = joint.sum(axis=2)
        unsupported_transition = totals == 0
        joint[unsupported_transition] = np.broadcast_to(model.transition_prior, joint.shape)[
            unsupported_transition
        ]
        if config.administrative_censor is not None:
            joint[:, :-1, 2] = 0
        joint[:, -1, 3] = 0
        totals = joint.sum(axis=2)
        if (totals <= 0).any():
            raise ValueError("No supported transition under declared regime")
        joint /= totals[:, :, None]
        ids = tuple(frame.challenge_row_id.astype(str))
        batch = _transition_distribution(ids, joint, config)
        yield (
            first,
            batch,
            {
                "schema_version": SCHEMA,
                "expert_id": EXPERT_ID,
                "config": asdict(config),
                "first_query_position": first,
                "query_count": n,
                "unsupported_query_count": int(unsupported.sum()),
                "unsupported_transition_count": int(unsupported_transition.sum()),
                "fallback": "training_joint_bin_prior_for_unsupported_QI_or_transition",
                "population_exclusion": "verified_context"
                if population_id is not None
                else "unverified_context",
                "fit_populations": list(model.fit_populations),
                "fit_lineages": list(model.fit_lineages),
                "model_scope": "observed_joint_exit_under_declared_followup",
                "event_time_basis": "uniform_within_bin",
                "censor_time_basis": "exact_administrative_atom"
                if config.administrative_censor is not None
                else "uniform_within_observed_censor_bin",
            },
        )


def predict_event_distribution(
    model: FittedEventPrior, episode: VisibleAIAEpisode, **context
) -> TimeDistributionBatch:
    """Convenience batch API; campaigns should use the chunk iterator."""
    chunks = [batch for _, batch, _ in iter_event_prior(model, episode, **context)]
    return TimeDistributionBatch(
        tuple(value for batch in chunks for value in batch.query_ids),
        chunks[0].bin_edges,
        np.concatenate([b.bin_mass for b in chunks]),
        chunks[0].atom_times,
        np.concatenate([b.atom_mass for b in chunks]),
        {name: np.concatenate([b.component_mass[name] for b in chunks]) for name in COMPONENTS},
    )


def decode_event_prior(
    batch: TimeDistributionBatch, baseline: np.ndarray
) -> tuple[np.ndarray, CandidateBatch, np.ndarray]:
    """Exact A5 windows on bin breakpoints/atom boundaries plus the baseline.

    Uniform-bin window mass is piecewise linear; breakpoints and atom jumps
    suffice. Baseline wins numerical ties, preserving the observed 1NN answer.
    """
    validate_time_distribution(batch)
    support = np.unique(np.r_[batch.bin_edges, batch.atom_times])
    coordinates = generate_candidates(support, np.array([0.0]))
    candidates = build_candidate_batch(
        batch.query_ids, [np.unique(np.r_[coordinates, base]) for base in baseline], baseline
    )
    probability = window_probability_candidates(batch, candidates)
    masked = np.where(candidates.valid, probability, -np.inf)
    positions = masked.argmax(axis=1)
    rows = np.arange(len(positions))
    base = candidates.baseline_index
    positions = np.where(masked[rows, base] >= masked[rows, positions] - 1e-12, base, positions)
    return candidates.values[rows, positions], candidates, probability
