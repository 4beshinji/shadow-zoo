"""Reproducible final-cohort generators and explicit release interventions.

Only the team's member data, permitted background and own-member rare labels
enter this interface. Evaluation queries and their truth never enter generation.
Fitted objects own their configuration snapshots; no process-global model cache is used."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.metadata import version
from math import isfinite
from threading import RLock
from types import MappingProxyType
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.forest.submission import (
    BLOCKS,
    CATEGORIES,
    NUMERIC,
    OUTCOMES,
    ConditionalEvents,
    detected_rare,
    historical_csv,
)
from shadow_zoo.methods.generators.structure_transport.marginals import match_marginals

_NUMPY_LOCK = RLock()


_INPUT_KEYS = frozenset({"member", "background", "rare_mask", "config", "schema"})


_COVARIATES = tuple(c for c in COLUMNS if c not in OUTCOMES)


PROPOSALS = frozenset({"rank_swap", "rare_block_swap", "outcome_swap"})


MECHANISMS = frozenset(
    {
        "arf30",
        "official_copula",
        "background_mixture",
        "rare_conditioned_copula",
    }
)


OPERATIONS = frozenset(
    {
        "marginal_match",
        "rare_count",
        "rare_rank_transport",
        "rare_joint_transport",
        "rare_block_swap",
        "detector_shell_move",
        "outcome_swap",
        "randomized_outcome_assignment",
        "conditional_events",
        "background_prefecture",
    }
)


@dataclass
class FittedGenerator:
    """A reusable fit plus owned recipe, schema and configuration snapshots."""

    mechanism: str
    recipe: dict
    schema: dict
    config: dict
    model: Any
    audit: dict


def _configuration_snapshot(value: Mapping, role: str) -> dict:
    """Own settings containers without copying models or coercing numeric values.

    Mapping/list subclasses use their normal interfaces and become plain owned
    containers. Mapping proxies retain their wrapper over a new backing dict.
    """
    active: set[int] = set()
    numpy_scalars = (
        np.bool_, np.int8, np.int16, np.int32, np.int64,
        np.uint8, np.uint16, np.uint32, np.uint64,
        np.float16, np.float32, np.float64, np.longdouble, np.str_,
    )

    def derives_from(kind: type, base: type) -> bool:
        return any(parent is base for parent in type.__getattribute__(kind, "__mro__"))

    def mapping_type(kind: type) -> bool:
        return kind is MappingProxyType or derives_from(kind, dict) or derives_from(kind, Mapping)

    def snapshot(item: object) -> Any:
        item_type = type(item)
        if any(item_type is allowed for allowed in (str, int, bool, type(None))):
            return item
        if item_type is float and isfinite(item):
            return item
        if any(item_type is allowed for allowed in numpy_scalars):
            if item_type is np.str_ or np.isfinite(item):
                return item
        if item_type is np.ndarray:
            if item.dtype.kind in "biuf" and np.isfinite(item).all():
                return item.copy()
            raise ValueError(f"{role} requires finite real configuration arrays")
        is_list = derives_from(item_type, list)
        is_tuple = derives_from(item_type, tuple)
        if not (mapping_type(item_type) or is_list or is_tuple):
            raise ValueError(f"{role} requires supported configuration values")
        identity = id(item)
        if identity in active:
            raise ValueError(f"{role} configuration must not contain cycles")
        active.add(identity)
        try:
            if is_list or is_tuple:
                parts = [snapshot(part) for part in item]
                return tuple(parts) if is_tuple else parts
            if any(type(key) is not str and type(key) is not np.str_ for key in item):
                raise ValueError(f"{role} configuration requires string object keys")
            result = {key: snapshot(part) for key, part in item.items()}
            return MappingProxyType(result) if item_type is MappingProxyType else result
        finally:
            active.remove(identity)

    if not mapping_type(type(value)):
        raise ValueError(f"{role} configuration requires a mapping")
    return snapshot(value)


@contextmanager
def _legacy_rng(seed: int):
    """Isolate arfpy's legacy global RNG and NumPy 2 compatibility shim."""
    with _NUMPY_LOCK:
        state = np.random.get_state()
        compatibility = not hasattr(np, "in1d")
        if compatibility:
            np.in1d = np.isin
        try:
            np.random.seed(seed)
            yield
        finally:
            np.random.set_state(state)
            if compatibility:
                del np.in1d


def _inputs(inputs: Mapping[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, dict, dict]:
    if set(inputs) != _INPUT_KEYS:
        raise ValueError(
            "Generation input allowlist requires member/background/rare_mask/config/schema"
        )
    member, background = inputs["member"], inputs["background"]
    validate_visible(member, COLUMNS)
    validate_visible(background, COLUMNS)
    mask = np.asarray(inputs["rare_mask"])
    if mask.dtype != bool or mask.shape != (len(member),):
        raise ValueError("rare_mask must be boolean and aligned with own member data")
    return member, background, mask, inputs["config"], inputs["schema"]


def _seed(seeds: Mapping[str, int], role: str) -> int:
    if role not in seeds:
        raise ValueError(f"Missing independent seed role: {role}")
    value = seeds[role]
    if not isinstance(value, (int, np.integer)) or not 0 <= value < 2**32:
        raise ValueError(f"Invalid seed for {role}")
    return int(value)


def _finalize(frame: pd.DataFrame, schema: dict, config: dict) -> pd.DataFrame:
    out = frame.loc[:, COLUMNS].copy()
    out["age"] = out.age.round().clip(*schema["age_range"]).astype(int)
    for column, limits in schema["ranges"].items():
        out[column] = out[column].clip(*limits)
    for column in ("sex", "smoking", "onset", "death"):
        out[column] = out[column].round().clip(0, 1).astype(int)
    horizon = config.get("onset", {}).get("horizon_years", 10.0)
    out["time"] = out.time.clip(1e-8, horizon)
    out.loc[out.onset.eq(1) & out.death.eq(1), "death"] = 0
    validate_visible(out, COLUMNS)
    return out


def _fit_empirical_copula(frame: pd.DataFrame) -> dict:
    latent, support = [], {}
    for column in _COVARIATES:
        values = frame[column].to_numpy()
        if column in CATEGORIES:
            levels = sorted(frame[column].unique())
            values = frame[column].map(dict(zip(levels, range(len(levels))))).to_numpy()
        support[column] = frame[column].sort_values().to_numpy()
        latent.append(ndtri((rankdata(values) - 0.5) / len(frame)))
    z = np.column_stack(latent)
    covariance = np.atleast_2d(np.cov(z, rowvar=False))
    covariance += np.eye(len(_COVARIATES)) * 1e-6
    return {"mean": z.mean(axis=0), "covariance": covariance, "support": support}


def _sample_empirical_copula(
    model: dict,
    rows: int,
    rng: np.random.Generator,
    prefecture_rng: np.random.Generator,
) -> pd.DataFrame:
    # Sample the Gaussian conditional for prefecture last. This preserves the
    # learned joint covariance while giving its residual a separate RNG stream.
    pref = _COVARIATES.index("prefecture")
    others = np.array([j for j in range(len(_COVARIATES)) if j != pref])
    covariance, mean = model["covariance"], model["mean"]
    cov_other = covariance[np.ix_(others, others)]
    beta = np.linalg.solve(cov_other, covariance[others, pref])
    latent = np.empty((rows, len(_COVARIATES)))
    latent[:, others] = rng.multivariate_normal(mean[others], cov_other, rows)
    conditional_mean = mean[pref] + (latent[:, others] - mean[others]) @ beta
    variance = max(float(covariance[pref, pref] - covariance[pref, others] @ beta), 1e-12)
    latent[:, pref] = conditional_mean + np.sqrt(variance) * prefecture_rng.normal(size=rows)
    uniforms = ndtr(latent)
    values = {}
    for j, column in enumerate(_COVARIATES):
        support = model["support"][column]
        if column in CATEGORIES:
            index = np.minimum((uniforms[:, j] * len(support)).astype(int), len(support) - 1)
            values[column] = support[index]
        else:
            values[column] = np.quantile(support, uniforms[:, j], method="linear")
    return pd.DataFrame(values)


def _fit_official_copula(member: pd.DataFrame) -> dict:
    from shadow_zoo.methods.backends import synthesis_backend

    synth = synthesis_backend()

    x = member.loc[:, synth.schema.CONTINUOUS].to_numpy(float)
    z = ndtri(np.clip(synth._pseudo_observations(x), 1e-6, 1 - 1e-6))
    return {
        "continuous": tuple(synth.schema.CONTINUOUS),
        "support": np.sort(x, axis=0),
        "correlation": synth._nearest_correlation(np.corrcoef(z, rowvar=False)),
        "categories": {c: np.unique(member[c], return_counts=True) for c in CATEGORIES},
        "onset": synth._fit_cause_cox(member, "onset"),
        "death": synth._fit_cause_cox(member, "death"),
    }


def fit_generator(
    member: pd.DataFrame,
    background: pd.DataFrame,
    rare_mask: np.ndarray,
    config: dict,
    schema: dict,
    recipe: Mapping[str, Any],
    fit_seed: int,
) -> FittedGenerator:
    """Fit a named generator once; sampling never uses this fit RNG stream.

    Configuration changes require a new fit. The returned fitted object remains
    caller-owned; trained model ownership is unchanged.

    Official copula fits are deterministic and reproduce the pinned kit's fit.
    """
    member, background, rare_mask, _, _ = _inputs(
        dict(
            member=member,
            background=background,
            rare_mask=rare_mask,
            config=config,
            schema=schema,
        )
    )
    config = _configuration_snapshot(config, "config")
    schema = _configuration_snapshot(schema, "schema")
    recipe = _configuration_snapshot(dict(recipe), "recipe")
    fit_seed = _seed({"fit": fit_seed}, "fit")
    mechanism = recipe["mechanism"]
    audit = {
        "mechanism": mechanism,
        "fit_seed": fit_seed,
        "fit_deterministic": False,
        "fit_sample_rng_separate": True,
    }
    if mechanism == "arf30":
        from arfpy.arf import arf

        if version("arfpy") != "0.1.1":
            raise ValueError("Expected arfpy 0.1.1")
        source = member.loc[:, COLUMNS].copy()
        levels = sorted(source.prefecture.astype(str).unique())
        source["prefecture"] = source.prefecture.map(dict(zip(levels, range(len(levels))))).astype(
            float
        )
        with _legacy_rng(fit_seed):
            model = arf(source, num_trees=30, random_state=fit_seed, verbose=False, n_jobs=1)
            model.forde()
        model = {"arf": model, "prefecture_levels": np.asarray(levels)}
        audit.update(arfpy_version="0.1.1", draws_per_requested_row=2)
    elif mechanism == "official_copula":
        model = _fit_official_copula(member)
        audit.update(
            fit_deterministic=True,
            fit_seed_used=False,
            official_fit="pinned copula_survival helpers; cached Cox and copula fit",
        )
    elif mechanism == "background_mixture":
        weight = float(recipe["member_weight"])
        if not np.isfinite(weight) or not 0 <= weight <= 1:
            raise ValueError("member_weight must be in [0,1]")
        model = {"member": member.copy(), "background": background.copy(), "weight": weight}
        audit.update(fit_deterministic=True, fit_seed_used=False, member_weight=weight)
    elif mechanism == "rare_conditioned_copula":
        groups = {"rare": member.loc[rare_mask], "ordinary": member.loc[~rare_mask]}
        if min(map(len, groups.values())) < 2:
            raise ValueError(
                "Rare-conditioned copula requires at least two members in each stratum"
            )
        model = {
            name: {
                "copula": _fit_empirical_copula(frame),
                "events": ConditionalEvents(frame, background),
            }
            for name, frame in groups.items()
        }
        model["rare_fraction"] = float(rare_mask.mean())
        audit.update(
            fit_deterministic=True,
            fit_seed_used=False,
            conditioning="own-member true rare labels",
            outcome_model="conditional competing events plus empirical residuals",
            rare_training_rows=int(rare_mask.sum()),
        )
    else:
        raise ValueError(f"Unknown generator: {mechanism}")
    audit["seed_usage"] = {
        "fit": "deterministic fit; unused" if audit["fit_deterministic"] else "generator fit",
        "sample": "joint raw generator sampling",
        "rare": "unused by raw generator; explicit rare interventions only",
        "outcome": "unused by raw generator; explicit outcome interventions only",
        "prefecture": "unused by raw generator; explicit prefecture interventions only",
    }
    if mechanism == "rare_conditioned_copula":
        audit["seed_usage"].update(
            sample="non-prefecture covariates and final row order",
            outcome="independent outcome_seed; SeedSequence(sample_seed,701) if omitted",
            prefecture="independent prefecture_seed; SeedSequence(sample_seed,709) if omitted",
        )
    return FittedGenerator(mechanism, recipe, schema, config, model, audit)


def sample_generator(
    fitted: FittedGenerator,
    rows: int,
    sample_seed: int,
    *,
    outcome_seed: int | None = None,
    prefecture_seed: int | None = None,
) -> pd.DataFrame:
    """Draw from a cached fit, with independent new-copula outcome/prefecture streams.

    The optional streams affect only rare_conditioned_copula. Existing joint
    samplers retain their original random contract; their audit names this fact.
    Omitted optional seeds are deterministically derived for direct API callers;
    campaign callers pass role seeds explicitly to measure their separate effects.
    """
    if not isinstance(rows, (int, np.integer)) or rows < 1:
        raise ValueError("rows must be a positive integer")
    sample_seed = _seed({"sample": sample_seed}, "sample")
    rng = np.random.default_rng(sample_seed)
    model, kind = fitted.model, fitted.mechanism
    if kind == "arf30":
        with _legacy_rng(sample_seed):
            result = model["arf"].forge(2 * rows)
        levels = model["prefecture_levels"]
        codes = result.prefecture.to_numpy(float).round().astype(int).clip(0, len(levels) - 1)
        result["prefecture"] = levels[codes]
        result["time"] = result.time.clip(0.01, 10)
        result = historical_csv(_finalize(result.iloc[:rows], fitted.schema, fitted.config))
    elif kind == "official_copula":
        from shadow_zoo.methods.backends import synthesis_backend

        synth = synthesis_backend()

        uniforms = ndtr(
            rng.multivariate_normal(np.zeros(len(model["continuous"])), model["correlation"], rows)
        )
        result = pd.DataFrame(
            {
                c: np.quantile(model["support"][:, j], uniforms[:, j], method="linear")
                for j, c in enumerate(model["continuous"])
            }
        )
        # Preserve the official random draw order, including category order.
        for column in ("sex", "smoking", "prefecture"):
            values, counts = model["categories"][column]
            result[column] = rng.choice(values, rows, p=counts / counts.sum())
        result["age"] = np.floor(result.age.clip(*fitted.schema["age_range"])).astype(int)
        for column, bounds in fitted.schema["ranges"].items():
            result[column] = result[column].clip(*bounds)
        times = {}
        for cause in ("onset", "death"):
            cox, timeline, hazard = model[cause]
            x = result[synth._COX_PREDICTORS].astype(float)
            times[cause] = synth._sample_event_time(
                cox.predict_partial_hazard(x).to_numpy(),
                timeline,
                hazard,
                rng.uniform(size=rows),
            )
        horizon = fitted.config["onset"]["horizon_years"]
        censored = np.minimum(times["onset"], times["death"]) > horizon
        onset = ~censored & (times["onset"] <= times["death"])
        death = ~censored & (times["death"] < times["onset"])
        result["time"] = np.where(censored, horizon, np.minimum(times["onset"], times["death"]))
        result["time"] = result.time.clip(1 / 365.25, horizon)
        result["onset"], result["death"] = onset.astype(int), death.astype(int)
    elif kind == "background_mixture":
        member_rows = round(rows * model["weight"])
        pieces = [
            model[key].iloc[rng.integers(len(model[key]), size=n)].copy()
            for key, n in (("member", member_rows), ("background", rows - member_rows))
        ]
        result = (
            pd.concat(pieces, ignore_index=True).iloc[rng.permutation(rows)].reset_index(drop=True)
        )
    elif kind == "rare_conditioned_copula":
        if outcome_seed is None:
            outcome_seed = int(np.random.SeedSequence([sample_seed, 701]).generate_state(1)[0])
        if prefecture_seed is None:
            prefecture_seed = int(np.random.SeedSequence([sample_seed, 709]).generate_state(1)[0])
        outcome_rng = np.random.default_rng(_seed({"outcome": outcome_seed}, "outcome"))
        prefecture_rng = np.random.default_rng(_seed({"prefecture": prefecture_seed}, "prefecture"))
        rare_rows = round(rows * model["rare_fraction"])
        pieces = []
        for name, count in (("rare", rare_rows), ("ordinary", rows - rare_rows)):
            if not count:
                continue
            frame = _sample_empirical_copula(model[name]["copula"], count, rng, prefecture_rng)
            # assign() does not read pre-existing outcome fields.
            frame = model[name]["events"].assign(frame, int(outcome_rng.integers(0, 2**32 - 1)))
            pieces.append(frame)
        result = (
            pd.concat(pieces, ignore_index=True).iloc[rng.permutation(rows)].reset_index(drop=True)
        )
    else:
        raise ValueError(f"Unknown fitted generator: {kind}")
    return _finalize(result, fitted.schema, fitted.config).reset_index(drop=True)


def generate(
    inputs: Mapping[str, Any],
    recipe: Mapping[str, Any],
    seeds: Mapping[str, int],
) -> tuple[pd.DataFrame, dict]:
    """Convenience fit-and-sample; callers sweeping sample seeds should reuse a fit."""
    member, background, rare, config, schema = _inputs(inputs)
    fitted = fit_generator(member, background, rare, config, schema, recipe, _seed(seeds, "fit"))
    extra_seeds = (
        {role + "_seed": _seed(seeds, role) for role in ("outcome", "prefecture")}
        if fitted.mechanism == "rare_conditioned_copula"
        else {}
    )
    release = sample_generator(fitted, len(member), _seed(seeds, "sample"), **extra_seeds)
    return release, {
        **fitted.audit,
        "seeds": dict(seeds),
        "recipe": dict(recipe),
        "rare_after": int(detected_rare(release, schema["rare_detector"]).sum()),
    }


def _geometry(frame: pd.DataFrame, detector: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    eigenvalues, vectors = np.linalg.eigh(np.asarray(detector["sigma"]))
    eigenvalues = np.maximum(eigenvalues, max(eigenvalues.max() * 1e-9, 1e-9))
    root = (vectors * np.sqrt(eigenvalues)) @ vectors.T
    inverse = (vectors * (1 / np.sqrt(eigenvalues))) @ vectors.T
    latent = (frame.loc[:, detector["columns"]].to_numpy(float) - detector["mu"]) @ inverse
    return latent, root, inverse


def _repair_numeric(values: np.ndarray, columns: list[str], schema: dict) -> np.ndarray:
    values = values.copy()
    for j, column in enumerate(columns):
        bounds = schema["age_range"] if column == "age" else schema["ranges"][column]
        values[:, j] = np.clip(values[:, j], *bounds)
        if column == "age":
            values[:, j] = np.rint(values[:, j])
    return values


def _rare_count(
    release: pd.DataFrame,
    schema: dict,
    target: int,
    strength: float,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, dict]:
    detector, out = schema["rare_detector"], release.copy()
    initial = detected_rare(out, detector)
    before = int(initial.sum())
    effective = before + round((target - before) * strength)
    latent, root, _ = _geometry(out, detector)
    distances = np.linalg.norm(latent, axis=1)
    increase = effective > before
    eligible = np.flatnonzero(~initial if increase else initial)
    # A seed resolves equal-radius candidates; distance remains the primary key.
    order = np.lexsort(
        (rng.random(len(eligible)), -distances[eligible] if increase else distances[eligible])
    )
    changed, failed = [], []
    lo = float(detector["band"]["lo"])
    radii = (
        lo + np.array([0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4])
        if increase
        else lo * np.array([0.99, 0.95, 0.9, 0.75, 0.5, 0.25, 0])
    )
    columns = detector["columns"]
    for row in eligible[order]:
        if len(changed) >= abs(effective - before):
            break
        direction = latent[row].copy()
        norm = np.linalg.norm(direction)
        if norm < 1e-12:
            direction = rng.normal(size=len(columns))
            norm = np.linalg.norm(direction)
        candidates = detector["mu"] + radii[:, None] * direction / norm @ root
        candidates = _repair_numeric(candidates, columns, schema)
        probe = pd.DataFrame(candidates, columns=columns)
        acceptable = np.flatnonzero(detected_rare(probe, detector) == increase)
        if not len(acceptable):
            failed.append(int(row))
            continue
        out.loc[out.index[row], columns] = candidates[acceptable[0]]
        changed.append(int(row))
    after = int(detected_rare(out, detector).sum())
    achieved = after == effective
    return out, {
        "target_count": target,
        "effective_target_count": effective,
        "rare_before": before,
        "rare_after": after,
        "changed_rows": changed,
        "projection_failed_rows": failed,
        "status": "complete" if achieved else "infeasible",
        "reason": None if achieved else "No remaining radial projection survives bounds/rounding",
    }


def _rare_transport(
    release: pd.DataFrame,
    member: pd.DataFrame,
    reference_mask: np.ndarray,
    reference: str,
    schema: dict,
    strength: float,
    joint: bool,
) -> tuple[pd.DataFrame, dict]:
    detector = schema["rare_detector"]
    selected = np.flatnonzero(detected_rare(release, detector))
    target = member.loc[reference_mask, list(NUMERIC)].to_numpy(float)
    if not len(selected) or not len(target):
        return release.copy(), {
            "status": "infeasible",
            "reason": "Empty selected/reference cohort",
            "reference": reference,
            "reference_rows": len(target),
        }
    source = release.iloc[selected].loc[:, NUMERIC].to_numpy(float)
    if joint:
        # Bures Gaussian optimal transport changes joint covariance, not just marginals.
        def root(matrix: np.ndarray, inverse: bool = False) -> np.ndarray:
            eigenvalues, vectors = np.linalg.eigh(matrix)
            eigenvalues = np.maximum(eigenvalues, 1e-6)
            return (
                vectors * (1 / np.sqrt(eigenvalues) if inverse else np.sqrt(eigenvalues))
            ) @ vectors.T

        if min(len(source), len(target)) < 2:
            return release.copy(), {
                "status": "infeasible",
                "reason": "Joint transport needs two rows",
            }
        left, right = np.cov(source, rowvar=False), np.cov(target, rowvar=False)
        square, inverse = root(left), root(left, inverse=True)
        transform = inverse @ root(square @ right @ square) @ inverse
        transported = (source - source.mean(axis=0)) @ transform + target.mean(axis=0)
    else:
        transported = np.empty_like(source)
        quantiles = (np.arange(len(source)) + 0.5) / len(source)
        for j in range(source.shape[1]):
            order = np.argsort(source[:, j], kind="stable")
            transported[order, j] = np.quantile(target[:, j], quantiles, method="linear")
    values = source + strength * (transported - source)
    out = release.copy()
    out.loc[out.index[selected], list(NUMERIC)] = _repair_numeric(values, list(NUMERIC), schema)
    return out, {
        "status": "complete",
        "selected_rows": selected.tolist(),
        "reference": reference,
        "reference_rows": len(target),
    }


def _assign_outcomes(
    release: pd.DataFrame,
    member: pd.DataFrame,
    strength: float,
    noise: float,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, dict]:
    if len(release) != len(member) or not np.isfinite(noise) or noise < 0:
        raise ValueError("Outcome assignment needs equal rows and finite nonnegative noise")
    selected = np.sort(rng.choice(len(release), round(len(release) * strength), replace=False))
    if not len(selected):
        return release.copy(), {"status": "unchanged", "selected_rows": []}
    columns = (*NUMERIC, "sex", "smoking")
    left, right = release.iloc[selected].loc[:, columns].copy(), member.loc[:, columns].copy()
    for column in ("TG", "ALT"):
        left[column], right[column] = np.log(left[column]), np.log(right[column])
    scale = right.std(ddof=0).replace(0, 1).to_numpy()
    cost = cdist(left.to_numpy() / scale, right.to_numpy() / scale, "sqeuclidean")
    cost += noise * rng.gumbel(size=cost.shape)
    target, donor = linear_sum_assignment(cost)
    out = release.copy()
    out.loc[out.index[selected[target]], list(OUTCOMES)] = (
        member.iloc[donor].loc[:, OUTCOMES].to_numpy()
    )
    return out, {
        "status": "complete",
        "selected_rows": selected.tolist(),
        "donor_rows": donor.tolist(),
        "distance_noise": noise,
        "tuple_source": "own member",
    }


def postprocess(
    release: pd.DataFrame,
    inputs: Mapping[str, Any],
    operation: Mapping[str, Any],
    seeds: Mapping[str, int],
) -> tuple[pd.DataFrame, dict]:
    """Apply exactly one declared intervention and report actual detector effects."""
    member, background, rare, config, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    kind, strength = operation["kind"], float(operation.get("strength", 1))
    if kind not in OPERATIONS:
        raise ValueError(f"Unknown postprocessing operation: {kind}")
    if not np.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError("strength must be in [0,1]")
    detector = schema["rare_detector"]
    before = int(detected_rare(release, detector).sum())
    audit = {"operation": dict(operation), "seeds": dict(seeds), "rare_before": before}
    if kind in {"rare_rank_transport", "rare_joint_transport"}:
        reference = operation.get("reference", "true_rare")
        if reference not in {"true_rare", "detected_rare"}:
            raise ValueError("Unknown rare transport reference")
        reference_mask = rare if reference == "true_rare" else detected_rare(member, detector)
        audit.update(
            reference=reference,
            reference_rows=int(reference_mask.sum()),
            selection="release detected rare",
        )
    if kind == "rare_count":
        target = operation["target_count"]
        if not isinstance(target, (int, np.integer)) or not 0 <= target <= len(release):
            raise ValueError("target_count must be an integer in [0,rows]")
        audit["target_count"] = int(target)
    if strength == 0:
        return release.copy(), {**audit, "status": "unchanged", "rare_after": before}
    role = (
        "outcome"
        if kind in {"outcome_swap", "randomized_outcome_assignment", "conditional_events"}
        else "prefecture"
        if kind == "background_prefecture"
        else "rare"
    )
    rng = np.random.default_rng(_seed(seeds, role))
    detail = {"status": "complete"}
    if kind == "marginal_match":
        out = match_marginals(release, member, strength)
    elif kind == "rare_count":
        out, detail = _rare_count(release, schema, int(operation["target_count"]), strength, rng)
    elif kind in {"rare_rank_transport", "rare_joint_transport"}:
        out, detail = _rare_transport(
            release,
            member,
            reference_mask,
            reference,
            schema,
            strength,
            kind == "rare_joint_transport",
        )
    elif kind in {"rare_block_swap", "outcome_swap"}:
        eligible = (
            np.flatnonzero(detected_rare(release, detector))
            if kind == "rare_block_swap"
            else np.arange(len(release))
        )
        selected = rng.choice(eligible, round(strength * len(eligible)), replace=False)
        out = release.copy()
        blocks = BLOCKS if kind == "rare_block_swap" else (OUTCOMES,)
        for block in blocks:
            donors = rng.permutation(selected)
            out.loc[out.index[selected], list(block)] = (
                release.iloc[donors].loc[:, block].to_numpy()
            )
        detail.update(selected_rows=selected.tolist(), tuple_source="release")
    elif kind == "detector_shell_move":
        out = release.copy()
        selected = np.flatnonzero(detected_rare(out, detector))
        reference = member.loc[detected_rare(member, detector)]
        if not len(selected) or reference.empty:
            detail = {"status": "infeasible", "reason": "Empty detected-rare cohort"}
        else:
            latent, root, _ = _geometry(out.iloc[selected], detector)
            reference_latent, _, _ = _geometry(reference, detector)
            distances, reference_distances = (
                np.linalg.norm(latent, axis=1),
                np.linalg.norm(reference_latent, axis=1),
            )
            desired = rng.choice(reference_distances, len(selected), replace=True)
            radii = (1 - strength) * distances + strength * desired
            moved = detector["mu"] + latent * (radii / np.maximum(distances, 1e-12))[:, None] @ root
            out.loc[out.index[selected], detector["columns"]] = _repair_numeric(
                moved, detector["columns"], schema
            )
            detail.update(selected_rows=selected.tolist(), target_radii=radii.tolist())
    elif kind == "randomized_outcome_assignment":
        out, detail = _assign_outcomes(
            release, member, strength, float(operation.get("noise", 1)), rng
        )
    elif kind == "conditional_events":
        training_kind = operation.get("training", "member")
        if training_kind not in {"member", "true_rare"}:
            raise ValueError("Unknown conditional event training cohort")
        training = member.loc[rare] if training_kind == "true_rare" else member
        if training.empty:
            raise ValueError("Conditional event training stratum is empty")
        scope = operation.get("scope", "all")
        if scope not in {"all", "detected_rare"}:
            raise ValueError("Unknown conditional event scope")
        eligible = (
            np.flatnonzero(detected_rare(release, detector))
            if scope == "detected_rare"
            else np.arange(len(release))
        )
        selected = np.sort(rng.choice(eligible, round(strength * len(eligible)), replace=False))
        out = release.copy()
        if len(selected):
            assigned = ConditionalEvents(training, background).assign(
                release.iloc[selected].reset_index(drop=True),
                _seed(seeds, "outcome"),
            )
            out.loc[out.index[selected], list(OUTCOMES)] = assigned.loc[:, OUTCOMES].to_numpy()
        detail.update(selected_rows=selected.tolist(), training_rows=len(training))
    elif kind == "background_prefecture":
        selected = np.sort(rng.choice(len(release), round(strength * len(release)), replace=False))
        out = release.copy()
        out.loc[out.index[selected], "prefecture"] = rng.choice(
            background.prefecture.to_numpy(), len(selected)
        )
        detail.update(selected_rows=selected.tolist())
    out = _finalize(out, schema, config)
    return out, {**audit, **detail, "rare_after": int(detected_rare(out, detector).sum())}


def propose(
    release: pd.DataFrame,
    inputs: Mapping[str, Any],
    operator: str,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, dict]:
    """One direct-search move preserving the chosen column/block/tuple multiset."""
    _, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if operator not in PROPOSALS:
        raise ValueError(f"Unknown direct-search operator: {operator}")
    eligible = (
        np.flatnonzero(detected_rare(release, schema["rare_detector"]))
        if operator == "rare_block_swap"
        else np.arange(len(release))
    )
    if len(eligible) < 2:
        return release.copy(), {
            "operator": operator,
            "status": "infeasible",
            "reason": "Fewer than two eligible rows",
        }
    rows = rng.choice(eligible, 2, replace=False)
    if operator == "rank_swap":
        columns = (str(rng.choice(NUMERIC)),)
    elif operator == "rare_block_swap":
        columns = BLOCKS[int(rng.integers(len(BLOCKS)))]
    else:
        columns = OUTCOMES
    out = release.copy()
    out.loc[out.index[rows], list(columns)] = release.iloc[rows[::-1]].loc[:, columns].to_numpy()
    return out, {
        "operator": operator,
        "status": "complete",
        "rows": rows.tolist(),
        "columns": list(columns),
        "rare_after": int(detected_rare(out, schema["rare_detector"]).sum()),
    }
