"""Open, replayable processing hypotheses for utility-conditioned attacks.

Mechanism identities differ from parameter settings and seeds. Generation accepts
only a simulated/own member cohort, permitted background and schema configuration.
No target query, target membership or attack-evaluation label enters generation."""

from __future__ import annotations

import hashlib
import json
from itertools import product

import numpy as np
import pandas as pd
from scipy.special import softmax
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.observations import canonical_rows
from shadow_zoo.methods.common.tabular import (
    CATEGORICAL,
    COLUMNS,
    QI,
    encode_reference,
    validate_visible,
)
from shadow_zoo.methods.common.time_grid import TIME_ATOMS
from shadow_zoo.methods.generators.forest.submission import NUMERIC, OUTCOMES

CLINICAL = tuple(c for c in NUMERIC if c != "age")


SCOPES = {
    "clinical": CLINICAL,
    "qi_numeric": tuple(c for c in QI if c not in CATEGORICAL),
    "numeric": NUMERIC,
}


BLOCKS = {
    "clinical": CLINICAL,
    "outcome": OUTCOMES,
    "demographic": ("age", "sex", "region", "smoking"),
}


MECHANISMS = (
    "identity",
    "gaussian_noise",
    "laplace_noise",
    "rank_jitter",
    "rank_window_swap",
    "conditional_block_swap",
    "outcome_swap",
    "category_permutation",
    "local_mixup",
    "microaggregation",
    "quantization",
    "background_replacement",
    "smoothed_bootstrap",
    "reference_copula",
    "outcome_copula",
    "clinical_scale",
    "independent_marginals",
)


def recipe_id(recipe: dict) -> str:
    """Stable source-qualified setting identity, including its random seed."""
    digest = hashlib.sha256(json.dumps(recipe, sort_keys=True, allow_nan=False).encode())
    return f"{recipe['mechanism']}__{digest.hexdigest()[:16]}"


def recipes(seeds: tuple[int, ...] = (26100601, 26100602)) -> list[dict]:
    """Declare a first evaluation batch; callers may supply additional settings."""
    settings = [{"mechanism": "identity"}]
    for kind, scale, scope in product(
        ("gaussian_noise", "laplace_noise", "rank_jitter"),
        (0.001, 0.003, 0.01, 0.03, 0.1, 0.3),
        SCOPES,
    ):
        settings.append({"mechanism": kind, "scale": scale, "scope": scope})
    for window, scope in product((2, 4, 16, 64), SCOPES):
        settings.append({"mechanism": "rank_window_swap", "window": window, "scope": scope})
    for neighbors, fraction, block in product((2, 8, 32), (0.03, 0.25, 1.0), BLOCKS):
        settings.append(
            {
                "mechanism": "conditional_block_swap",
                "neighbors": neighbors,
                "fraction": fraction,
                "block": block,
            }
        )
    for fraction in (0.001, 0.003, 0.01, 0.03, 0.1, 1.0):
        settings.append({"mechanism": "outcome_swap", "fraction": fraction})
        settings.append({"mechanism": "background_replacement", "fraction": fraction})
        for column in ("region", "sex", "smoking"):
            settings.append(
                {"mechanism": "category_permutation", "fraction": fraction, "column": column}
            )
    for neighbors, weight, scope in product((2, 8, 32), (0.01, 0.1, 0.5), SCOPES):
        settings.append(
            {"mechanism": "local_mixup", "neighbors": neighbors, "weight": weight, "scope": scope}
        )
    for size, scope in product((2, 4, 16, 64), SCOPES):
        settings.append({"mechanism": "microaggregation", "size": size, "scope": scope})
    for width, scope in product((0.001, 0.01, 0.05, 0.1, 0.5), SCOPES):
        settings.append({"mechanism": "quantization", "width": width, "scope": scope})
    for scale in (0.001, 0.003, 0.01, 0.03, 0.1, 0.3):
        settings.append({"mechanism": "smoothed_bootstrap", "scale": scale})
    settings.append({"mechanism": "reference_copula"})
    for width, shrinkage in product((0.25, 1.0, 5.0), (0.0, 0.5, 1.0)):
        settings.append(
            {"mechanism": "outcome_copula", "time_bin_width": width, "shrinkage": shrinkage}
        )
    for column, factor, fraction in product(
        ("FPG", "TG", "ALT"),
        (0.83, 0.95, 0.99, 1.01, 1.05),
        (0.03, 0.25, 1.0),
    ):
        settings.append(
            {
                "mechanism": "clinical_scale",
                "column": column,
                "factor": factor,
                "fraction": fraction,
            }
        )
    for fraction in (0.03, 0.25, 1.0):
        settings.append({"mechanism": "independent_marginals", "fraction": fraction})
    return [{**setting, "seed": seed} for setting in settings for seed in seeds]


def validate_recipe(recipe: dict) -> None:
    """Reject misspelled or hidden fields and scientifically invalid settings."""
    import shadow_zoo.methods.generators.rare_survival.processing as wave2

    if recipe.get("mechanism") in wave2.MECHANISMS:
        wave2.validate_recipe(recipe)
        return
    required = {
        "identity": (),
        "gaussian_noise": ("scale", "scope"),
        "laplace_noise": ("scale", "scope"),
        "rank_jitter": ("scale", "scope"),
        "rank_window_swap": ("window", "scope"),
        "conditional_block_swap": ("neighbors", "fraction", "block"),
        "outcome_swap": ("fraction",),
        "category_permutation": ("fraction", "column"),
        "local_mixup": ("neighbors", "weight", "scope"),
        "microaggregation": ("size", "scope"),
        "quantization": ("width", "scope"),
        "background_replacement": ("fraction",),
        "smoothed_bootstrap": ("scale",),
        "reference_copula": (),
        "outcome_copula": ("time_bin_width", "shrinkage"),
        "clinical_scale": ("column", "factor", "fraction"),
        "independent_marginals": ("fraction",),
    }
    kind = recipe.get("mechanism")
    if kind not in required or set(recipe) != {"mechanism", "seed", *required[kind]}:
        raise ValueError("Unknown mechanism or recipe fields")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("Invalid generator seed")
    if "scope" in recipe and recipe["scope"] not in SCOPES:
        raise ValueError("Unknown generator scope")
    if "block" in recipe and recipe["block"] not in BLOCKS:
        raise ValueError("Unknown generator block")
    if kind == "category_permutation" and recipe["column"] not in (
        "region",
        "sex",
        "smoking",
    ):
        raise ValueError("Invalid categorical permutation column")
    if kind == "clinical_scale" and recipe["column"] not in CLINICAL:
        raise ValueError("Invalid clinical scaling column")
    for name in ("fraction", "weight", "shrinkage", "scale", "width", "factor", "time_bin_width"):
        if name not in recipe:
            continue
        value = recipe[name]
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not np.isfinite(value)
            or value < 0
        ):
            raise ValueError(f"Invalid {name}")
        if name in ("fraction", "weight", "shrinkage") and value > 1:
            raise ValueError(f"Invalid {name}")
        if name in ("width", "factor", "time_bin_width") and value == 0:
            raise ValueError(f"Invalid {name}")
    for name in ("window", "neighbors", "size"):
        if name in recipe and (type(recipe[name]) is not int or recipe[name] < 2):
            raise ValueError(f"Invalid {name}")


def _donors(
    member: pd.DataFrame,
    background: pd.DataFrame,
    columns: tuple,
    count: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Choose a nonself nearby donor; source rows have canonical content order."""
    (x,) = encode_reference(background, [member], columns)
    count = min(count + 1, len(member))
    model = NearestNeighbors(n_neighbors=count, n_jobs=1).fit(x)
    indices = model.kneighbors(x, return_distance=False)
    return np.array([rng.choice(row[row != i]) for i, row in enumerate(indices)])


def generate(
    member: pd.DataFrame, background: pd.DataFrame, config: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """Generate a same-size C under one declared processing hypothesis."""
    validate_visible(member, COLUMNS)
    validate_visible(background, COLUMNS)
    validate_recipe(recipe)
    if len(member) < 2:
        raise ValueError("Generator needs at least two member rows")
    source = canonical_rows(member)
    background = canonical_rows(background)
    result, n = source.copy(), len(source)
    rng = np.random.default_rng(recipe["seed"])
    kind = recipe["mechanism"]
    scope = SCOPES.get(recipe.get("scope"), CLINICAL)
    scale = background.loc[:, scope].std(ddof=0).replace(0, 1)
    selected = rng.choice(n, round(n * recipe.get("fraction", 1.0)), replace=False)
    if kind in ("gaussian_noise", "laplace_noise", "smoothed_bootstrap"):
        if kind == "smoothed_bootstrap":
            result = source.iloc[rng.integers(n, size=n)].reset_index(drop=True)
        noise = (
            rng.laplace(size=(n, len(scope))) / np.sqrt(2)
            if kind == "laplace_noise"
            else rng.normal(size=(n, len(scope)))
        )
        result[list(scope)] = result[list(scope)] + noise * scale.to_numpy() * recipe["scale"]
    elif kind in ("rank_jitter", "rank_window_swap"):
        for c in scope:
            values = source[c].to_numpy()
            order = np.argsort(values, kind="stable")
            if kind == "rank_jitter":
                scores = values + rng.normal(size=n) * scale[c] * recipe["scale"]
                order = np.argsort(scores, kind="stable")
                remapped = np.empty(n)
                remapped[order] = np.sort(values)
            else:
                remapped = values.copy()
                for start in range(0, n, recipe["window"]):
                    rows = order[start : start + recipe["window"]]
                    remapped[rows] = rng.permutation(values[rows])
            result[c] = remapped
    elif kind in ("conditional_block_swap", "local_mixup"):
        block = BLOCKS[recipe["block"]] if kind == "conditional_block_swap" else scope
        conditioning = tuple(
            c for c in NUMERIC + ("sex", "region", "smoking") if c not in block
        )
        donors = _donors(source, background, conditioning, recipe["neighbors"], rng)
        if kind == "conditional_block_swap":
            result.loc[selected, list(block)] = source.iloc[donors[selected]][
                list(block)
            ].to_numpy()
        else:
            weight = recipe["weight"]
            result[list(scope)] = (1 - weight) * source[
                list(scope)
            ].to_numpy() + weight * source.iloc[donors][list(scope)].to_numpy()
    elif kind in ("outcome_swap", "category_permutation", "independent_marginals"):
        blocks = (
            (OUTCOMES,)
            if kind == "outcome_swap"
            else ((recipe["column"],),)
            if kind == "category_permutation"
            else (*((c,) for c in COLUMNS if c not in OUTCOMES), OUTCOMES)
        )
        for block in blocks:
            result.loc[selected, list(block)] = source.iloc[rng.permutation(selected)][
                list(block)
            ].to_numpy()
    elif kind == "microaggregation":
        (x,) = encode_reference(background, [source], tuple(scope))
        # A fixed projection creates disjoint groups, rather than overlapping kNN means.
        order = np.argsort(x @ (np.arange(len(scope)) + 1.0), kind="stable")
        for start in range(0, n, recipe["size"]):
            rows = order[start : start + recipe["size"]]
            result.loc[rows, list(scope)] = source.iloc[rows][list(scope)].mean().to_numpy()
    elif kind == "quantization":
        width = recipe["width"] * scale.to_numpy()
        result[list(scope)] = np.round(source[list(scope)].to_numpy() / width) * width
    elif kind == "background_replacement":
        result.loc[selected, list(COLUMNS)] = background.iloc[
            rng.integers(len(background), size=len(selected))
        ].to_numpy()
    elif kind == "clinical_scale":
        result.loc[selected, recipe["column"]] *= recipe["factor"]
    elif kind in ("reference_copula", "outcome_copula"):
        from shadow_zoo.methods.backends import (
            activate_reference as activate_reference_kit,
        )
        from shadow_zoo.methods.backends import (
            generate_reference_release as generate_release,
        )

        activate_reference_kit()
        result = generate_release(source, background, recipe, config)
    elif kind not in MECHANISMS:
        from shadow_zoo.methods.generators.rare_survival.processing import transform

        result, extra = transform(source, background, config, recipe)
    else:
        extra = {}
    before = result.copy()
    for column, bounds in config["schema"]["ranges"].items():
        result[column] = result[column].clip(*bounds)
    result["age"] = result.age.round().clip(*config["population"]["age_range"]).astype(int)
    validate_visible(result, COLUMNS)
    if not np.array_equal(
        result.onset.to_numpy() + result.death.to_numpy(),
        np.minimum(result.onset.to_numpy() + result.death.to_numpy(), 1),
    ):
        raise ValueError("Generated contradictory outcome flags")
    return result.loc[:, COLUMNS], {
        "mechanism_audit": extra if kind not in MECHANISMS else {},
        "recipe": recipe,
        "recipe_id": recipe_id(recipe),
        "schema_changed_cells": int((result != before).to_numpy().sum()),
        "member_values_changed_cells": int((result != source).to_numpy().sum()),
        "generation_truth_used": False,
    }


def fingerprint(release: pd.DataFrame, background: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Shared value-only C signature for marginal, dependence and precision matching."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS)
    release, background = canonical_rows(release), canonical_rows(background)
    values, names = [], []

    def add(name: str, value: float) -> None:
        names.append(name)
        values.append(float(value))

    numeric = tuple(c for c in COLUMNS if c not in CATEGORICAL)
    for c in numeric:
        x = np.sort(release[c].to_numpy(float))
        scale = max(float(background[c].std(ddof=0)), 1e-9)
        z = (x - background[c].mean()) / scale
        for q, value in zip(
            (0.0, 0.01, 0.1, 0.5, 0.9, 0.99, 1.0),
            np.quantile(z, (0.0, 0.01, 0.1, 0.5, 0.9, 0.99, 1.0)),
            strict=True,
        ):
            add(f"{c}:q{q}", value)
        add(f"{c}:std", z.std())
        add(f"{c}:unique_fraction", len(np.unique(x)) / len(x))
        for digits in (0, 1, 2, 3):
            add(
                f"{c}:decimal_grid_{digits}",
                np.isclose(x, np.round(x, digits), rtol=0, atol=1e-10).mean(),
            )
    for c in sorted(CATEGORICAL):
        for level in sorted(background[c].unique(), key=str):
            add(f"{c}:level:{level}", release[c].eq(level).mean())
        add(f"{c}:unknown", (~release[c].isin(background[c].unique())).mean())
    corr = release[list(numeric)].corr().fillna(0).to_numpy()
    for i, first in enumerate(numeric):
        for j in range(i + 1, len(numeric)):
            add(f"corr:{first}:{numeric[j]}", corr[i, j])
    add("duplicate_fraction", release.duplicated().mean())
    add("duplicate_qi_fraction", release.duplicated(subset=list(QI)).mean())
    for t in TIME_ATOMS:
        add(f"time:atom:{t}", release.time.eq(t).mean())
    out = np.asarray(values)
    if not np.isfinite(out).all():
        raise ValueError("Nonfinite release fingerprint")
    return out, names


def match_weights(
    target: np.ndarray,
    library: np.ndarray,
    utilities: np.ndarray,
    *,
    util_interval: tuple[float, float] | None = None,
    utility_scale: float = 0.03,
) -> dict:
    """Compare every declared setting, retaining C-only and Util-conditioned weights.

    Util is nonidentifying: the four-facet minimum is one scalar. Local-cohort U
    transfer uncertainty is separate from a leaderboard display's rounding width.
    These weights are discrepancy fits, not an exact generator posterior.
    """
    target, library, utilities = map(np.asarray, (target, library, utilities))
    if (
        library.ndim != 2
        or target.shape != library.shape[1:]
        or utilities.shape != (len(library),)
        or not len(library)
        or not all(np.isfinite(a).all() for a in (target, library, utilities))
        or ((utilities < 0) | (utilities > 1)).any()
        or not np.isfinite(utility_scale)
        or utility_scale <= 0
    ):
        raise ValueError("Invalid matching library")
    scale = np.maximum(library.std(0), 0.05)
    c_loss = np.mean(((library - target) / scale) ** 2, axis=1)
    c_weights = softmax(-0.5 * c_loss)
    u_loss = np.zeros(len(library))
    distance = None
    if util_interval is not None:
        lo, hi = util_interval
        if not np.isfinite([lo, hi]).all() or not 0 <= lo <= hi <= 1:
            raise ValueError("Invalid displayed Util interval")
        distance = np.maximum(np.maximum(lo - utilities, utilities - hi), 0)
        u_loss = (distance / utility_scale) ** 2
    weights = softmax(-0.5 * (c_loss + u_loss))
    return {
        "C_only_weights": c_weights.tolist(),
        "weights": weights.tolist(),
        "C_discrepancy": c_loss.tolist(),
        "Util_discrepancy": u_loss.tolist(),
        "Util_interval": util_interval,
        "utility_transfer_scale": utility_scale,
        "minimum_Util_interval_distance": None if distance is None else float(distance.min()),
        "effective_settings": float(1 / np.sum(weights**2)),
        "weight_kind": "Gibbs_discrepancy_not_exact_posterior",
        "all_settings_retained": True,
    }
