"""Parameter-driven clinical operations; old rosters are never consulted to execute.

All clinical role and owner-input requirements are preserved. This is a caller
configuration interface to Zoo-original calculations, not a paper reproduction.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from shadow_zoo.contextual import GenerationContext

RECIPE_FIELDS = {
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
    "tail_guarded_noise": ("scale", "tail_quantile"),
    "stratified_rank_swap": ("window", "tail_quantile"),
    "risk_time_swap": ("bins", "fraction"),
    "cox_nullspace_noise": ("scale", "fraction"),
    "composition": ("steps",),
    "recalibrated_marginal": ("base", "tail_quantile"),
    "recalibrated_covariance": ("base", "tail_quantile"),
    "recalibrated_pipeline": ("base", "tail_quantile", "steps"),
    "background_tail_conditional_copula": ("tail_quantile", "shrinkage"),
    "heterogeneous_stratum_noise": ("tail_quantile", "scale", "tail_multiplier"),
    "stratum_copula_mixture": ("tail_quantile", "retain_fraction", "shrinkage"),
    "arf_synthesis": ("num_trees", "min_node_size", "max_iters", "keep_fraction", "strata"),
    "arf_stratified_synthesis": (
        "num_trees",
        "min_node_size",
        "max_iters",
        "keep_fraction",
        "strata",
    ),
}
PARENT_FIELDS = {
    "conditional_exchange": ("window",),
    "nonrare_mixup": ("neighbors", "strength", "columns"),
    "risk_time_exchange": ("risk_bins", "fraction"),
    "cox_nullspace_repulsion": ("strength", "fraction"),
    "region_assignment": ("age_band", "fraction"),
    "rare_covariance_bootstrap": ("strength",),
    "graph_subsample": ("neighbors", "strength"),
    "covariance_bootstrap": ("strength",),
    "optimal_transport": ("strength",),
    "partial_copy_time": ("time_noise",),
    "two_layer": ("general", "rare_model", "target_count", "reference_rows"),
    "rare_repair": ("general", "rare_model", "target_count", "reference_rows", "selection"),
}


def validate_parameters(method: str, parameters: dict) -> None:
    kind = method.rsplit(".", 1)[1]
    if method.startswith("clinical.generator."):
        from .composition.generator_dispatch import validate_recipe

        validate_recipe({"mechanism": kind, **parameters, "seed": 0})
        return
    for name in ("window", "neighbors", "risk_bins", "age_band", "target_count", "reference_rows"):
        if name in parameters:
            minimum = 0 if name == "age_band" else 1
            if type(parameters[name]) is not int or parameters[name] < minimum:
                raise ValueError(f"Invalid integer parameter: {name}")
    for name in ("strength", "fraction", "time_noise"):
        if name in parameters:
            value = parameters[name]
            if (
                type(value) not in (int, float)
                or not np.isfinite(value)
                or value < 0
                or (name != "time_noise" and not 0 < value <= 1)
            ):
                raise ValueError(f"Invalid numeric parameter: {name}")
    if "window" in parameters and parameters["window"] < 2:
        raise ValueError("window must be at least two")
    if "neighbors" in parameters:
        minimum = 3 if kind == "graph_subsample" else 2
        if parameters["neighbors"] < minimum:
            raise ValueError(f"neighbors must be at least {minimum} for {kind}")
    if kind in {"nonrare_mixup", "cox_nullspace_repulsion"} and parameters["strength"] >= 1:
        raise ValueError("The native operation requires strength < 1")
    if "risk_bins" in parameters and not 2 <= parameters["risk_bins"] <= 64:
        raise ValueError("The native risk-time operation requires 2 <= risk_bins <= 64")
    if "age_band" in parameters and parameters["age_band"] not in {0, 10}:
        raise ValueError("The current native region operation supports age_band 0 or 10")
    if "columns" in parameters:
        from .generators.forest.submission import NUMERIC

        columns = parameters["columns"]
        if (
            not isinstance(columns, list)
            or not columns
            or len(set(columns)) != len(columns)
            or any(c not in NUMERIC for c in columns)
        ):
            raise ValueError("Explicit numeric clinical roles are required")
    if "general" in parameters and parameters["general"] not in {"jitter_003", "survival", "arf"}:
        raise ValueError("Unknown general-layer mechanism")
    if "rare_model" in parameters and parameters["rare_model"] not in {
        "shrinkage_gaussian",
        "neighbor_residual",
    }:
        raise ValueError("Unknown rare-layer mechanism")
    if "selection" in parameters and parameters["selection"] not in {"random", "joint_moments"}:
        raise ValueError("Unknown negative-pool selection")


def _legacy(parent, inputs, kind: str, p: dict, seed: int):
    """Same calculations/derived streams as legacy.generate, with the spec supplied."""
    from .common.tabular import COLUMNS
    from .generators.exchange_mixture import legacy as original

    member, background = inputs["member"], inputs["background"]
    mask, schema, config = inputs["rare_mask"], inputs["schema"], inputs["config"]
    rows = len(parent)
    if kind == "partial_copy_time":
        return original._partial_copy(
            member, schema, config, rows=rows, seed=seed, noise=p["time_noise"]
        )
    count = original._count(p["target_count"], p["reference_rows"], rows)
    pool = original._general_pool(
        member,
        background,
        mask,
        schema,
        config,
        general=p["general"],
        rows=2 * rows,
        seed=original._seed(seed, 11),
    )
    detector = schema["rare_detector"]
    negative = pool.loc[~original.detected_rare(pool, detector)].reset_index(drop=True)
    needed = rows - count
    if len(negative) < needed:
        raise ValueError("General layer cannot supply the required negative rows")
    payload, detail = original._rare_payload(
        member,
        mask,
        detector,
        schema,
        config,
        count=count,
        model=p["rare_model"],
        seed=original._seed(seed, 12),
    )
    if p.get("selection") == "joint_moments":
        selected, selection = original._joint_selection(
            negative, payload, member, needed, original._seed(seed, 13)
        )
    else:
        selected = np.random.default_rng(original._seed(seed, 13)).choice(
            len(negative), needed, replace=False
        )
        selection = {"selection": "uniform_negative_rows"}
    release = pd.concat([negative.iloc[selected], payload], ignore_index=True)
    order = np.random.default_rng(original._seed(seed, 14)).permutation(rows)
    release = release.iloc[order].reset_index(drop=True).loc[:, COLUMNS]
    if int(original.detected_rare(release, detector).sum()) != count:
        raise ValueError("Generated detected-rare count differs")
    return release, {"payload": detail, "selection": selection, "target_detected_rare": count}


def generate(context: GenerationContext, roles: dict, method: str, parameters: dict) -> tuple:
    from .api import ClinicalColumns
    from .composition.generator_dispatch import generate_recipe

    columns = ClinicalColumns(roles)
    columns.check(context.schema)
    member, background = [columns.normalize(f) for f in (context.member, context.background)]
    config, kind = columns.configuration(context.config), method.rsplit(".", 1)[1]
    if method.startswith("clinical.generator."):
        result, detail = generate_recipe(
            member, background, config, {"mechanism": kind, **parameters, "seed": context.seed}
        )
    else:
        if context.parent is None or set(context.owner_labels) != {"rare_mask"}:
            raise ValueError("Parent processing needs parent and owner-provided rare_mask")
        if np.asarray(context.owner_labels["rare_mask"]).dtype != bool:
            raise ValueError("Owner rare_mask must be boolean")
        from .composition import shadow_generators as native

        parent = columns.normalize(context.parent)
        inputs = {
            "member": member,
            "background": background,
            "rare_mask": context.owner_labels["rare_mask"],
            "config": config,
            "schema": columns.configuration(context.owner_schema),
        }
        functions = {
            "rare_covariance_bootstrap": native.rare_transform,
            "conditional_exchange": native.exchange_transform,
            "nonrare_mixup": native.mixup_transform,
            "risk_time_exchange": native.risk_time_transform,
            "cox_nullspace_repulsion": native.nullspace_transform,
            "region_assignment": native.region_transform,
            "graph_subsample": native.seeded_transform,
            "covariance_bootstrap": native.seeded_transform,
            "optimal_transport": native.seeded_transform,
        }
        if kind in {"partial_copy_time", "two_layer", "rare_repair"}:
            result, detail = _legacy(parent, inputs, kind, parameters, context.seed)
        else:
            result, detail = functions[kind](
                parent, inputs, {"kind": kind, **parameters, "seed": context.seed}
            )
    return columns.restore(result), detail
