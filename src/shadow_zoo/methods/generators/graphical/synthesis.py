"""Conditional synthesis hypotheses using visible generation inputs only.

The background Mahalanobis tail is a proxy, not official rare membership.
Categorical values stay attached to source positions; these copulas synthesize
numeric values conditional on sex, smoking, outcome flags and the tail proxy.
They do not assert utility preservation, privacy guarantees or full synthesis."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.stats import rankdata

import shadow_zoo.methods.generators.noise_rounding.processing as bank
from shadow_zoo.methods.common.tabular import CATEGORICAL, validate_visible
from shadow_zoo.methods.generators.rare_survival.processing import tail_stratum

MECHANISMS = (
    "background_tail_conditional_copula",
    "heterogeneous_stratum_noise",
    "stratum_copula_mixture",
)


CONDITION_COLUMNS = ("sex", "smoking", "onset", "death")


COPULA_COLUMNS = tuple(column for column in bank.COLUMNS if column not in CATEGORICAL)


ARF_RESEARCH_STATUS = {
    "implemented": False,
    "source": "https://proceedings.mlr.press/v206/watson23a.html",
    "reason": "arfpy is absent from the pinned environment; sklearn alone is not ARF",
    "next_execution_condition": (
        "Create a separately pinned arfpy environment and verify adversarial fitting, "
        "FORDE/FORGE, reproducibility and NumPy compatibility against the primary method"
    ),
}


def recipes(seeds: tuple[int, ...] = (26100731, 26100732)) -> list[dict]:
    """Declare one execution batch; this is not a limit on the method catalog."""
    settings = []
    for quantile, shrinkage in product((0.95, 0.99), (0.0, 0.25, 0.75)):
        settings.append(dict(mechanism=MECHANISMS[0], tail_quantile=quantile, shrinkage=shrinkage))
    for quantile, scale, multiplier in product((0.95, 0.99), (0.003, 0.03, 0.1), (0.1, 2.0)):
        settings.append(
            dict(
                mechanism=MECHANISMS[1],
                tail_quantile=quantile,
                scale=scale,
                tail_multiplier=multiplier,
            )
        )
    for quantile, fraction, shrinkage in product((0.95, 0.99), (0.1, 0.5, 0.9), (0.0, 0.5)):
        settings.append(
            dict(
                mechanism=MECHANISMS[2],
                tail_quantile=quantile,
                retain_fraction=fraction,
                shrinkage=shrinkage,
            )
        )
    result = [{**setting, "seed": seed} for setting in settings for seed in seeds]
    for recipe in result:
        validate_recipe(recipe)
    return result


def validate_recipe(recipe: dict) -> None:
    """Reject extra generation fields, including truth labels and hidden inputs."""
    fields = {
        MECHANISMS[0]: {"tail_quantile", "shrinkage"},
        MECHANISMS[1]: {"tail_quantile", "scale", "tail_multiplier"},
        MECHANISMS[2]: {"tail_quantile", "retain_fraction", "shrinkage"},
    }
    kind = recipe.get("mechanism")
    if kind not in fields or set(recipe) != {"mechanism", "seed", *fields[kind]}:
        raise ValueError("Unknown wave3 synthesis recipe fields")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("Invalid wave3 synthesis seed")
    for name in fields[kind]:
        value = recipe[name]
        if type(value) not in (int, float) or not np.isfinite(value) or value < 0:
            raise ValueError(f"Invalid wave3 synthesis {name}")
        if name in ("shrinkage", "retain_fraction") and value > 1:
            raise ValueError(f"Invalid wave3 synthesis {name}")
        if name == "tail_quantile" and not 0 < value < 1:
            raise ValueError("Tail quantile must be inside (0, 1)")


def _strata(source: pd.DataFrame, tail: np.ndarray) -> list[np.ndarray]:
    groups = source.loc[:, CONDITION_COLUMNS].copy()
    groups["background_tail_proxy"] = tail
    return list(groups.groupby(list(groups), sort=True).indices.values())


def _copula_draw(
    frame: pd.DataFrame, count: int, shrinkage: float, rng: np.random.Generator
) -> np.ndarray:
    """Fit Gaussian rank dependence and interpolate each stratum's marginals."""
    values = frame.loc[:, COPULA_COLUMNS].to_numpy(float)
    n, d = values.shape
    scores = ndtri((rankdata(values, axis=0, method="average") - 0.5) / n)
    centered = scores - scores.mean(axis=0)
    scale = centered.std(axis=0)
    standardized = centered / np.where(scale > 1e-12, scale, 1.0)
    correlation = standardized.T @ standardized / n
    np.fill_diagonal(correlation, 1.0)
    correlation = (1 - shrinkage) * correlation + shrinkage * np.eye(d)
    eigenvalues, eigenvectors = np.linalg.eigh(correlation)
    root = eigenvectors * np.sqrt(np.maximum(eigenvalues, 0.0))
    uniforms = ndtr(rng.normal(size=(count, d)) @ root.T)
    return np.column_stack(
        [np.quantile(values[:, i], uniforms[:, i], method="linear") for i in range(d)]
    )


def transform(
    member: pd.DataFrame, background: pd.DataFrame, config: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """Generate a same-size C; query, membership labels and rare truth are absent."""
    validate_visible(member, bank.COLUMNS)
    validate_visible(background, bank.COLUMNS)
    validate_recipe(recipe)
    if len(member) < 2 or len(background) < 2:
        raise ValueError("Synthesis needs at least two member and background rows")
    for frame in (member, background):
        if not frame.onset.isin((0, 1)).all() or not frame.death.isin((0, 1)).all():
            raise ValueError("Invalid generation outcome flags")
        if frame.onset.add(frame.death).gt(1).any():
            raise ValueError("Contradictory generation outcome flags")
    source, background = bank.canonical_rows(member), bank.canonical_rows(background)
    result = source.copy(deep=True)
    for column in COPULA_COLUMNS:
        result[column] = result[column].astype(float)
    rng = np.random.default_rng(recipe["seed"])
    tail = tail_stratum(source, background, recipe["tail_quantile"])
    groups = _strata(source, tail)
    retained, generated, singleton_rows = 0, 0, 0
    kind = recipe["mechanism"]
    for positions in groups:
        frame = source.iloc[positions]
        singleton_rows += int(len(positions) == 1)
        if kind == MECHANISMS[1]:
            scales = frame.loc[:, bank.CLINICAL].std(ddof=0).to_numpy()
            fallback = background.loc[:, bank.CLINICAL].std(ddof=0).to_numpy()
            scales = np.where(scales > 1e-12, scales, fallback)
            strength = recipe["scale"] * (recipe["tail_multiplier"] if tail[positions[0]] else 1.0)
            noise = rng.normal(size=(len(positions), len(bank.CLINICAL)))
            result.loc[positions, bank.CLINICAL] = (
                frame.loc[:, bank.CLINICAL].to_numpy() + noise * scales * strength
            )
        else:
            keep = round(len(positions) * recipe.get("retain_fraction", 0.0))
            retained += keep
            selected = rng.permutation(positions)[keep:]
            generated += len(selected)
            if len(selected):
                result.loc[selected, COPULA_COLUMNS] = _copula_draw(
                    frame, len(selected), recipe["shrinkage"], rng
                )
    before = result.copy()
    for column, limits in config["schema"]["ranges"].items():
        result[column] = result[column].clip(*limits)
    result["age"] = result.age.round().clip(*config["population"]["age_range"]).astype(int)
    validate_visible(result, bank.COLUMNS)
    if not result.onset.add(result.death).le(1).all():
        raise ValueError("Generated contradictory outcome flags")
    audit = {
        "recipe": recipe,
        "recipe_id": bank.recipe_id(recipe),
        "generation_truth_used": False,
        "tail_definition": "background_Mahalanobis_quantile_proxy",
        "official_rare_membership_used": False,
        "condition_columns": [*CONDITION_COLUMNS, "background_tail_proxy"],
        "categorical_values_retained_at_source_positions": sorted(CATEGORICAL),
        "stratum_count": len(groups),
        "singleton_stratum_rows": singleton_rows,
        "tail_proxy_rows_before": int(tail.sum()),
        "tail_proxy_crossing_rows_after_schema": int(
            np.count_nonzero(tail_stratum(result, background, recipe["tail_quantile"]) != tail)
        ),
        "declared_retained_rows": retained,
        "copula_generated_rows": generated,
        "exact_source_position_rows_after_schema": int(result.eq(source).all(axis=1).sum()),
        "schema_changed_cells": int(result.ne(before).to_numpy().sum()),
        "member_values_changed_cells": int(result.ne(source).to_numpy().sum()),
    }
    return result.loc[:, bank.COLUMNS], audit
