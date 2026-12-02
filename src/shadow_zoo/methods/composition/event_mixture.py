"""Learn visible source weights for aligned prior/local/1NN time distributions.

Weight fitting uses squared error of CDF values at a frozen threshold grid.
These weights are predictive distribution weights, not leakage probabilities.
Calibration uses separate populations. No family label enters gate features."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax

from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    validate_time_distribution,
    window_probability,
)
from shadow_zoo.methods.aia.conditional_window.multirelease import (
    align_distribution,
    common_partition,
)
from shadow_zoo.methods.aia.event_survival.experts import _atom_batch, _weights
from shadow_zoo.methods.aia.event_survival.registered import (
    _canonical_episode,
    _valid_event_flags,
)
from shadow_zoo.methods.aia.event_survival.training import FittedEventPrior, iter_event_prior
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode
from shadow_zoo.methods.common.time_grid import HORIZON, STEP

MIXTURE_EXPERTS = {
    "aia_shadow_prior_local_mixture_v1": ("prior", "local"),
    "aia_shadow_prior_local_1nn_mixture_v1": ("prior", "local", "1nn_atom"),
}


FEATURES = (
    "log_local_effective_n",
    "local_time_sd",
    "local_baseline_window",
    "prior_baseline_window",
    "prior_local_cdf_distance",
    "prior_mean_baseline_distance",
    "visible_flag_conflict_fraction",
    "prior_support_fallback",
)


CDF_THRESHOLDS = np.r_[np.arange(STEP / 2, HORIZON, STEP), HORIZON]


SCHEMA = "aia-event-mixture-gate-v1"


@dataclass
class FittedMixtureGate:
    sources: tuple[str, ...]
    thresholds: np.ndarray
    feature_names: tuple[str, ...]
    center: np.ndarray
    scale: np.ndarray
    minimum: np.ndarray
    maximum: np.ndarray
    coefficients: np.ndarray
    fallback_weights: np.ndarray
    fit_populations: tuple[str, ...]
    fit_lineages: tuple[str, ...]
    fit_families: tuple[str, ...]
    regularization: float
    fit_loss: float
    optimizer_iterations: int
    temperature: float = 1.0
    calibration_populations: tuple[str, ...] = ()
    calibration_lineages: tuple[str, ...] = ()
    calibration_families: tuple[str, ...] = ()


def validate_mixture_binding(name: str, gate: FittedMixtureGate) -> None:
    """A named expert cannot silently load the other source roster's gate."""
    if (
        name not in MIXTURE_EXPERTS
        or not isinstance(gate, FittedMixtureGate)
        or gate.sources != MIXTURE_EXPERTS[name]
    ):
        raise ValueError("Mixture checkpoint source roster differs from expert ID")


def distribution_cdf(batch: TimeDistributionBatch, thresholds: np.ndarray) -> np.ndarray:
    """Right-continuous CDF with exact atoms and integrated uniform bins."""
    validate_time_distribution(batch)
    thresholds = np.asarray(thresholds, float)
    if thresholds.ndim != 1 or not len(thresholds) or not np.isfinite(thresholds).all():
        raise ValueError("Invalid CDF threshold grid")
    result = batch.atom_mass @ (batch.atom_times[:, None] <= thresholds).astype(float)
    if batch.bin_mass.shape[1]:
        edges = batch.bin_edges
        fractions = np.clip(
            (thresholds[None, :] - edges[:-1, None]) / np.diff(edges)[:, None], 0, 1
        )
        result += batch.bin_mass @ fractions
    return result


def mix_distributions(
    sources: list[TimeDistributionBatch], weights: np.ndarray
) -> TimeDistributionBatch:
    """Mass-conserving row-specific mixture without merging nearby exact atoms."""
    if not sources:
        raise ValueError("No mixture sources")
    ids = sources[0].query_ids
    _, edges, atoms = common_partition(sources)
    aligned = [align_distribution(source, ids, edges, atoms) for source in sources]
    weights = np.asarray(weights, float)
    if (
        weights.shape != (len(ids), len(sources))
        or not np.isfinite(weights).all()
        or (weights < 0).any()
        or not np.allclose(weights.sum(axis=1), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid source mixture weights")
    # Processed-C and 1NN times have no identified clinical cause. A mixture
    # of time laws must not invent onset/death labels for those point masses.
    mixed = TimeDistributionBatch(
        ids,
        edges,
        sum(source.bin_mass * weights[:, i, None] for i, source in enumerate(aligned)),
        atoms,
        sum(source.atom_mass * weights[:, i, None] for i, source in enumerate(aligned)),
        {},
    )
    validate_time_distribution(mixed)
    return mixed


def iter_mixture_sources(
    prior: FittedEventPrior,
    episode: VisibleAIAEpisode,
    baseline: np.ndarray,
    *,
    thresholds: np.ndarray = CDF_THRESHOLDS,
    neighbors: int = 128,
    population_id: str | None = None,
    lineage_id: str | None = None,
) -> Iterator[tuple[int, list[TimeDistributionBatch], np.ndarray, np.ndarray, dict]]:
    """Yield prior/local/1NN sources plus visible features and their CDFs."""
    if type(neighbors) is not int or neighbors < 1:
        raise ValueError("Invalid local neighbor count")
    visible = _canonical_episode(episode)
    baseline = np.asarray(baseline, float)
    if (
        baseline.shape != (len(visible.query),)
        or not np.isfinite(baseline).all()
        or (baseline < 0).any()
    ):
        raise ValueError("Invalid 1NN atom answers")
    conflict = float(
        (
            ~np.isin(visible.release.onset, [0, 1])
            | ~np.isin(visible.release.death, [0, 1])
            | ((visible.release.onset + visible.release.death) > 1)
        ).mean()
    )
    assert _valid_event_flags(visible.release) == (conflict == 0)
    for first, prior_batch, metadata in iter_event_prior(
        prior,
        visible,
        population_id=population_id,
        lineage_id=lineage_id,
    ):
        last = first + len(prior_batch.query_ids)
        query = visible.query.iloc[first:last]
        local_weight = _weights(query, visible.release, visible.background, neighbors, 2.0)
        local_weight /= local_weight.sum(axis=1, keepdims=True)
        times, inverse = np.unique(visible.release.time.to_numpy(float), return_inverse=True)
        mass = np.zeros((len(query), len(times)))
        for column, atom in enumerate(inverse):
            mass[:, atom] += local_weight[:, column]
        local = _atom_batch(prior_batch.query_ids, times, mass)
        nn_times, nn_inverse = np.unique(baseline[first:last], return_inverse=True)
        nn_mass = np.zeros((len(query), len(nn_times)))
        nn_mass[np.arange(len(query)), nn_inverse] = 1
        nn = _atom_batch(prior_batch.query_ids, nn_times, nn_mass)
        sources = [prior_batch, local, nn]
        cdfs = np.stack([distribution_cdf(source, thresholds) for source in sources], axis=1)
        local_mean = mass @ times
        local_sd = np.sqrt(np.maximum(0, mass @ times**2 - local_mean**2))
        prior_mean = (
            prior_batch.bin_mass @ ((prior_batch.bin_edges[:-1] + prior_batch.bin_edges[1:]) / 2)
            + prior_batch.atom_mass @ prior_batch.atom_times
        )
        features = np.column_stack(
            [
                np.log1p(1 / np.square(local_weight).sum(axis=1)),
                local_sd,
                window_probability(local, baseline[first:last]),
                window_probability(prior_batch, baseline[first:last]),
                np.abs(cdfs[:, 0] - cdfs[:, 1]).mean(axis=1),
                np.abs(prior_mean - baseline[first:last]),
                np.full(len(query), conflict),
                np.full(len(query), metadata["unsupported_query_count"] > 0, dtype=float),
            ]
        )
        # This last diagnostic is a chunk aggregate, so it is not a gate
        # feature: compute row support explicitly to keep chunk invariance.
        numeric = query.loc[:, ["age", "SBP", "TG", "HDL", "ALT"]].to_numpy(float)
        unsupported = (
            (numeric < prior.numeric_bounds[0]) | (numeric > prior.numeric_bounds[1])
        ).any(axis=1)
        for name, categories in prior.categories.items():
            unsupported |= ~np.isin(query[name].astype(str), categories)
        features[:, -1] = unsupported
        yield (
            first,
            sources,
            features,
            cdfs,
            {**metadata, "visible_flag_conflict_fraction": conflict},
        )


def _validate_table(table: dict) -> None:
    required = {"features", "cdfs", "truth_time", "population", "lineage", "family", "thresholds"}
    if set(table) != required:
        raise ValueError("Invalid mixture learning table")
    x, cdfs, truth = (np.asarray(table[key]) for key in ("features", "cdfs", "truth_time"))
    n = len(truth)
    thresholds = np.asarray(table["thresholds"], float)
    if (
        not n
        or x.shape != (n, len(FEATURES))
        or cdfs.shape != (n, 3, len(thresholds))
        or truth.shape != (n,)
        or thresholds.ndim != 1
        or not len(thresholds)
        or not np.isfinite(thresholds).all()
        or (np.diff(thresholds) <= 0).any()
        or not np.isfinite(x).all()
        or not np.isfinite(cdfs).all()
        or not np.isfinite(truth).all()
        or (truth < 0).any()
        or (cdfs < 0).any()
        or (cdfs > 1 + 1e-12).any()
        or (np.diff(cdfs, axis=2) < -1e-12).any()
    ):
        raise ValueError("Invalid mixture table arrays")
    for name in ("population", "lineage", "family"):
        if len(table[name]) != n or any(
            not isinstance(value, str) or not value for value in table[name]
        ):
            raise ValueError("Invalid mixture table lineage")
    identities = {}
    for p, lineage in zip(table["population"], table["lineage"], strict=True):
        identities.setdefault(p, set()).add(lineage)
    if any(len(value) != 1 for value in identities.values()) or len(
        {next(iter(v)) for v in identities.values()}
    ) != len(identities):
        raise ValueError("Population/lineage mapping must be one-to-one")


def population_family_weights(table: dict) -> np.ndarray:
    """Equal population, then family, then query; shared people are not worlds."""
    population, family = np.asarray(table["population"]), np.asarray(table["family"])
    weights = np.empty(len(population))
    for p in set(population):
        families = set(family[population == p])
        for f in families:
            mask = (population == p) & (family == f)
            weights[mask] = 1 / len(set(population)) / len(families) / mask.sum()
    return weights


def _loss_gradient(
    flat: np.ndarray,
    x: np.ndarray,
    cdfs: np.ndarray,
    target: np.ndarray,
    weight: np.ndarray,
    regularization: float,
) -> tuple[float, np.ndarray]:
    coefficients = flat.reshape(x.shape[1], cdfs.shape[1])
    gate = softmax(x @ coefficients, axis=1)
    mixed = np.einsum("ns,nsk->nk", gate, cdfs)
    residual = mixed - target
    loss = float(
        np.sum(weight[:, None] * residual**2) / target.shape[1]
        + regularization * np.square(coefficients[1:]).sum()
    )
    derivative = 2 * weight[:, None] * np.einsum("nk,nsk->ns", residual, cdfs) / target.shape[1]
    logits = gate * (derivative - (gate * derivative).sum(axis=1, keepdims=True))
    gradient = x.T @ logits
    gradient[1:] += 2 * regularization * coefficients[1:]
    return loss, gradient.ravel()


def fit_mixture_gate(
    table: dict,
    *,
    sources: tuple[str, ...],
    regularization: float = 0.001,
    excluded_populations: tuple[str, ...] = (),
    excluded_lineages: tuple[str, ...] = (),
    heldout_families: tuple[str, ...] = (),
) -> FittedMixtureGate:
    _validate_table(table)
    if (
        sources not in MIXTURE_EXPERTS.values()
        or not np.isfinite(regularization)
        or regularization <= 0
    ):
        raise ValueError("Invalid mixture gate protocol")
    populations, lineages, families = (
        tuple(sorted(set(table[key]))) for key in ("population", "lineage", "family")
    )
    if (
        set(populations) & set(excluded_populations)
        or set(lineages) & set(excluded_lineages)
        or set(families) & set(heldout_families)
    ):
        raise ValueError("Excluded population/lineage/family entered mixture fit")
    weight = population_family_weights(table)
    values = np.asarray(table["features"], float)
    cdfs = np.asarray(table["cdfs"])[:, : len(sources)]
    target = (np.asarray(table["truth_time"])[:, None] <= table["thresholds"]).astype(float)
    order = np.lexsort(
        tuple(np.column_stack([values, cdfs.reshape(len(values), -1), target, weight])[:, ::-1].T)
    )
    values, cdfs, target, weight = (array[order] for array in (values, cdfs, target, weight))
    center = weight @ values
    scale = np.sqrt(weight @ np.square(values - center))
    scale = np.where(scale > 1e-12, scale, 1)
    x = np.column_stack([np.ones(len(values)), (values - center) / scale])
    # Opaque IDs and table order do not enter the optimization reduction order.
    result = minimize(
        _loss_gradient,
        np.zeros(x.shape[1] * len(sources)),
        args=(x, cdfs, target, weight, regularization),
        method="L-BFGS-B",
        jac=True,
        options={"maxiter": 400, "ftol": 1e-12, "gtol": 1e-8},
    )
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(f"Mixture fit did not converge: {result.message}")
    coefficients = result.x.reshape(x.shape[1], len(sources))
    return FittedMixtureGate(
        sources,
        np.asarray(table["thresholds"]).copy(),
        FEATURES,
        center,
        scale,
        values.min(axis=0),
        values.max(axis=0),
        coefficients,
        weight @ softmax(x @ coefficients, axis=1),
        populations,
        lineages,
        families,
        regularization,
        float(result.fun),
        int(result.nit),
    )


def predict_mixture_weights(
    model: FittedMixtureGate, features: np.ndarray, *, temperature: float | None = None
) -> tuple[np.ndarray, np.ndarray]:
    values = np.asarray(features, float)
    temperature = model.temperature if temperature is None else temperature
    count = len(FEATURES)
    if (
        not isinstance(model, FittedMixtureGate)
        or model.sources not in MIXTURE_EXPERTS.values()
        or model.feature_names != FEATURES
        or values.ndim != 2
        or values.shape[1] != count
        or not np.isfinite(values).all()
        or model.center.shape != (count,)
        or model.scale.shape != (count,)
        or (model.scale <= 0).any()
        or model.coefficients.shape != (count + 1, len(model.sources))
        or not np.isfinite(model.coefficients).all()
        or not np.isfinite(model.center).all()
        or not np.isfinite(model.scale).all()
        or not np.isfinite(temperature)
        or temperature <= 0
        or model.minimum.shape != (count,)
        or model.maximum.shape != (count,)
        or not np.isfinite(model.minimum).all()
        or not np.isfinite(model.maximum).all()
        or (model.minimum > model.maximum).any()
        or model.fallback_weights.shape != (len(model.sources),)
        or not np.isfinite(model.fallback_weights).all()
        or (model.fallback_weights < 0).any()
        or not np.isclose(model.fallback_weights.sum(), 1, rtol=0, atol=1e-12)
    ):
        raise ValueError("Invalid fitted mixture gate")
    tolerance = 1e-12 * np.maximum(1, np.maximum(abs(model.minimum), abs(model.maximum)))
    unsupported = ((values < model.minimum - tolerance) | (values > model.maximum + tolerance)).any(
        axis=1
    )
    x = np.column_stack([np.ones(len(values)), (values - model.center) / model.scale])
    weights = softmax(x @ model.coefficients / temperature, axis=1)
    weights[unsupported] = softmax(np.log(np.maximum(model.fallback_weights, 1e-300)) / temperature)
    return weights, unsupported


def calibrate_mixture_gate(
    model: FittedMixtureGate,
    table: dict,
    *,
    temperatures: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 4.0),
) -> dict:
    _validate_table(table)
    populations, lineages, families = (
        tuple(sorted(set(table[key]))) for key in ("population", "lineage", "family")
    )
    if (
        set(populations) & set(model.fit_populations)
        or set(lineages) & set(model.fit_lineages)
        or not np.array_equal(table["thresholds"], model.thresholds)
        or not temperatures
        or any(not np.isfinite(t) or t <= 0 for t in temperatures)
        or len(set(temperatures)) != len(temperatures)
    ):
        raise ValueError("Invalid mixture calibration roles or temperatures")
    weight = population_family_weights(table)
    target = np.asarray(table["truth_time"])[:, None] <= model.thresholds
    losses = []
    for temperature in temperatures:
        weights, unsupported = predict_mixture_weights(
            model, table["features"], temperature=temperature
        )
        cdf = np.einsum("ns,nsk->nk", weights, table["cdfs"][:, : len(model.sources)])
        losses.append(
            {
                "temperature": temperature,
                "cdf_squared_error": float(weight @ np.square(cdf - target).mean(axis=1)),
                "unsupported_rows": int(unsupported.sum()),
            }
        )
    best = min(losses, key=lambda row: (row["cdf_squared_error"], row["temperature"]))
    model.temperature = best["temperature"]
    model.calibration_populations, model.calibration_lineages, model.calibration_families = (
        populations,
        lineages,
        families,
    )
    return {
        "selected": best,
        "grid": losses,
        "population_count": len(populations),
        "source_count": len(model.sources),
    }


def mixture_learning_table(
    prior: FittedEventPrior, records: list[dict], *, neighbors: int = 128
) -> dict:
    """Make a role's gate table; callers supply only that role's time truth."""
    from shadow_zoo.methods.composition.aia_baselines import predict_baseline

    parts = {
        key: [] for key in ("features", "cdfs", "truth_time", "population", "lineage", "family")
    }
    for record in records:
        if set(record) != {"episode", "truth_time", "population_id", "lineage_id", "family"}:
            raise ValueError("Invalid mixture role record")
        episode = record["episode"]
        truth = np.asarray(record["truth_time"], float)
        if (
            truth.shape != (len(episode.query),)
            or not np.isfinite(truth).all()
            or (truth < 0).any()
        ):
            raise ValueError("Invalid role time truth")
        baseline = predict_baseline("aia_reference_1nn", episode)
        for first, _, features, cdfs, _ in iter_mixture_sources(
            prior,
            episode,
            baseline,
            neighbors=neighbors,
            population_id=record["population_id"],
            lineage_id=record["lineage_id"],
        ):
            last = first + len(features)
            parts["features"].append(features)
            parts["cdfs"].append(cdfs)
            parts["truth_time"].append(truth[first:last])
            for key, source in (
                ("population", "population_id"),
                ("lineage", "lineage_id"),
                ("family", "family"),
            ):
                parts[key].extend([record[source]] * len(features))
    table = {
        key: np.concatenate(parts[key]) if key in ("features", "cdfs", "truth_time") else parts[key]
        for key in parts
    }
    table["thresholds"] = CDF_THRESHOLDS.copy()
    _validate_table(table)
    return table


def iter_event_mixture(
    prior: FittedEventPrior,
    gate: FittedMixtureGate,
    episode: VisibleAIAEpisode,
    baseline: np.ndarray,
    *,
    neighbors: int = 128,
    population_id: str | None = None,
    lineage_id: str | None = None,
) -> Iterator:
    """Visible-only learned mixture; known fit/calibration populations are rejected."""
    if population_id in (*gate.fit_populations, *gate.calibration_populations) or lineage_id in (
        *gate.fit_lineages,
        *gate.calibration_lineages,
    ):
        raise ValueError("Known fit/calibration population entered mixture evaluation")
    for first, sources, features, _, metadata in iter_mixture_sources(
        prior,
        episode,
        baseline,
        thresholds=gate.thresholds,
        neighbors=neighbors,
        population_id=population_id,
        lineage_id=lineage_id,
    ):
        weights, unsupported = predict_mixture_weights(gate, features)
        yield (
            first,
            mix_distributions(sources[: len(gate.sources)], weights),
            {
                **metadata,
                "schema_version": SCHEMA,
                "prior_model_scope": metadata["model_scope"],
                "model_scope": "aligned_observed_time_source_mixture",
                "sources": list(gate.sources),
                "source_weights": weights.tolist(),
                "mixture_support_fallback_count": int(unsupported.sum()),
                "temperature": gate.temperature,
                "gate_fit_populations": list(gate.fit_populations),
                "gate_fit_lineages": list(gate.fit_lineages),
                "gate_fit_families": list(gate.fit_families),
                "gate_calibration_populations": list(gate.calibration_populations),
                "gate_calibration_lineages": list(gate.calibration_lineages),
                "component_scope": "observed_time_only_with_unidentified_local_clinical_cause",
            },
            {"sources": sources[: len(gate.sources)], "weights": weights, "features": features},
        )
