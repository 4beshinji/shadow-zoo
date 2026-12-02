"""Adapters for the official arfpy FORDE/FORGE implementation.

Python arfpy 0.1.1 exposes unconditional ``forge(n)``. The stratified adapter
fits a separate unconditional ARF in each visible category stratum; it does not
claim to implement the R package's evidence-conditioned FORGE interface.
Dependency installation belongs to the campaign's isolated uv environment."""

from __future__ import annotations

import importlib
from importlib.metadata import version
from itertools import product
from threading import RLock

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from shadow_zoo.methods.common.observations import canonical_rows
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, validate_visible

MECHANISMS = ("arf_synthesis", "arf_stratified_synthesis")


PACKAGE_VERSION = "0.1.1"


SOURCE_URL = "https://github.com/bips-hb/arfpy"


_OUTCOME = "_joint_outcome"


_RNG_LOCK = RLock()


def recipes(seeds: tuple[int, ...] = (26100761, 26100762)) -> list[dict]:
    """Declare the initial ARF batch; other valid settings remain supported."""
    result = []
    for leaf_size, keep_fraction, strata, seed in product(
        (5, 20),
        (0.0, 0.5, 0.9),
        ((), ("sex",)),
        seeds,
    ):
        result.append(
            {
                "mechanism": "arf_stratified_synthesis" if strata else "arf_synthesis",
                "num_trees": 30,
                "min_node_size": leaf_size,
                "max_iters": 10,
                "keep_fraction": keep_fraction,
                "strata": list(strata),
                "seed": seed,
            }
        )
    return result


def validate_recipe(recipe: dict) -> None:
    """Require explicit fitting and row-retention settings with no hidden fields."""
    fields = {
        "mechanism",
        "num_trees",
        "min_node_size",
        "max_iters",
        "keep_fraction",
        "strata",
        "seed",
    }
    if not isinstance(recipe, dict) or set(recipe) != fields:
        raise ValueError("Invalid ARF recipe fields")
    if recipe["mechanism"] not in MECHANISMS:
        raise ValueError("Unknown ARF mechanism")
    if type(recipe["seed"]) is not int or not 0 <= recipe["seed"] < 2**32:
        raise ValueError("Invalid ARF seed")
    for name in ("num_trees", "min_node_size", "max_iters"):
        minimum = 0 if name == "max_iters" else 1
        if type(recipe[name]) is not int or recipe[name] < minimum:
            raise ValueError(f"Invalid ARF {name}")
    fraction = recipe["keep_fraction"]
    if type(fraction) not in (int, float) or not np.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError("Invalid ARF keep_fraction")
    strata = recipe["strata"]
    if (
        not isinstance(strata, list)
        or any(c not in CATEGORICAL for c in strata)
        or len(set(strata)) != len(strata)
    ):
        raise ValueError("Invalid ARF strata")
    if bool(strata) != (recipe["mechanism"] == "arf_stratified_synthesis"):
        raise ValueError("ARF mechanism and strata disagree")


def _backend():
    """Import the pinned official implementation only when generation needs it."""
    try:
        installed_version = version("arfpy")
        module = importlib.import_module("arfpy.arf")
    except (ImportError, ModuleNotFoundError) as exc:
        raise RuntimeError(
            "Official arfpy==0.1.1 is required in the isolated wave3 ARF uv environment"
        ) from exc
    if installed_version != PACKAGE_VERSION:
        raise RuntimeError(f"Expected arfpy=={PACKAGE_VERSION}, found {installed_version}")
    return module.arf, installed_version


def _encode(frame: pd.DataFrame) -> pd.DataFrame:
    """Encode the outcome pair as one factor to prevent contradictory flags."""
    encoded = frame.drop(columns=["onset", "death"]).copy()
    encoded[_OUTCOME] = (
        frame.onset.astype(int).astype(str) + ":" + (frame.death.astype(int).astype(str))
    )
    for column in encoded:
        if column in CATEGORICAL or column == _OUTCOME:
            encoded[column] = encoded[column].astype("category")
        else:
            encoded[column] = encoded[column].astype(float)
    return encoded


def _decode(frame: pd.DataFrame) -> pd.DataFrame:
    pairs = frame.pop(_OUTCOME).astype(str).str.split(":", expand=True)
    if pairs.shape[1] != 2:
        raise ValueError("ARF generated an invalid outcome factor")
    frame["onset"] = pd.to_numeric(pairs[0], errors="raise")
    frame["death"] = pd.to_numeric(pairs[1], errors="raise")
    for column in frame:
        if column not in CATEGORICAL or column in ("sex", "smoking", "onset", "death"):
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        elif isinstance(frame[column].dtype, pd.CategoricalDtype):
            frame[column] = frame[column].astype(object)
    return frame.loc[:, COLUMNS]


def _synthesize(
    source: pd.DataFrame, count: int, recipe: dict, seed: int, constructor
) -> tuple[pd.DataFrame, dict]:
    encoded = _encode(source)
    constants = {c: encoded[c].iloc[0] for c in encoded if encoded[c].nunique() == 1}
    active = encoded.drop(columns=list(constants))
    if active.empty:
        sampled = pd.DataFrame(index=range(count))
        accuracy = []
    else:
        model = constructor(
            x=active,
            num_trees=recipe["num_trees"],
            min_node_size=recipe["min_node_size"],
            max_iters=recipe["max_iters"],
            early_stop=True,
            verbose=False,
            n_jobs=1,
            random_state=seed,
        )
        model.forde(dist="truncnorm", oob=False, alpha=0)
        sampled = model.forge(n=count)
        if (
            not isinstance(sampled, pd.DataFrame)
            or len(sampled) != count
            or set(sampled) != set(active)
        ):
            raise ValueError("Official ARF returned unexpected FORGE output")
        sampled = sampled.reset_index(drop=True).copy()
        accuracy = [float(value) for value in getattr(model, "acc", [])]
    for column, value in constants.items():
        sampled[column] = value
    decoded = _decode(sampled)
    numeric = [c for c in COLUMNS if c not in CATEGORICAL]
    if decoded.isna().any().any() or not np.isfinite(decoded[numeric].to_numpy(float)).all():
        raise ValueError("Official ARF generated nonfinite values; no substitute was used")
    for column in CATEGORICAL:
        if not decoded[column].isin(source[column].unique()).all():
            raise ValueError("Official ARF generated a category outside its fitting support")
    if not decoded.onset.add(decoded.death).le(1).all():
        raise ValueError("Official ARF generated contradictory outcome flags")
    return decoded, {
        "source_rows": len(source),
        "generated_rows": count,
        "constant_columns": sorted(constants),
        "backend_fit": not active.empty,
        "discriminator_accuracy": accuracy,
        "seed": seed,
    }


def transform(
    member: pd.DataFrame, background: pd.DataFrame, config: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """Fit only on member values and optionally retain a seeded subset of rows.

    Background is checked at the input boundary but is not used for ARF fitting.
    Global numpy state is restored because the upstream implementation uses it.
    Transform calls in one process serialize that state; campaign workers are
    independent processes, each with a single BLAS/OpenMP thread.
    """
    validate_recipe(recipe)
    validate_visible(member, COLUMNS)
    validate_visible(background, COLUMNS)
    for frame in (member, background):
        if (
            not frame.onset.isin([0, 1]).all()
            or not frame.death.isin([0, 1]).all()
            or not frame.onset.add(frame.death).le(1).all()
        ):
            raise ValueError("Invalid ARF generation outcome flags")
    constructor, package_version = _backend()
    source = canonical_rows(member)
    result = source.copy()
    result["age"] = result.age.astype(float)
    rng = np.random.default_rng(recipe["seed"])
    groups = (
        source.groupby(recipe["strata"], observed=True, sort=True).indices.values()
        if recipe["strata"]
        else [np.arange(len(source))]
    )
    audits, retained = [], 0
    with _RNG_LOCK, threadpool_limits(limits=1):
        state = np.random.get_state()
        numpy_compatibility = not hasattr(np, "in1d")
        if numpy_compatibility:
            # arfpy 0.1.1 calls the removed name with its default semantics.
            np.in1d = np.isin
        try:
            for index, positions in enumerate(groups):
                keep = round(len(positions) * recipe["keep_fraction"])
                replace = rng.choice(positions, len(positions) - keep, replace=False)
                retained += keep
                if len(replace) == 0:
                    continue
                seed = int(np.random.SeedSequence([recipe["seed"], index]).generate_state(1)[0])
                np.random.seed(seed)
                generated, audit = _synthesize(
                    source.iloc[positions].reset_index(drop=True),
                    len(replace),
                    recipe,
                    seed,
                    constructor,
                )
                for column in COLUMNS:
                    result.loc[replace, column] = generated[column].to_numpy()
                audits.append(audit)
        finally:
            np.random.set_state(state)
            if numpy_compatibility:
                del np.in1d
    before_schema = result.copy()
    horizon = float(config.get("onset", {}).get("horizon_years", 10.0))
    if not np.isfinite(horizon) or horizon <= 0:
        raise ValueError("ARF schema needs a finite positive time horizon")
    time_floor = min(1e-8, horizon)
    time_before = result.time.to_numpy(float)
    time_projection = {
        "rule": "clip_to_positive_floor_and_configured_horizon",
        "positive_floor": time_floor,
        "horizon": horizon,
        "nonpositive_rows_before": int((time_before <= 0).sum()),
        "above_horizon_rows_before": int((time_before > horizon).sum()),
        "min_before": float(time_before.min()),
        "max_before": float(time_before.max()),
    }
    for column, limits in config["schema"]["ranges"].items():
        result[column] = result[column].clip(*limits)
    result["age"] = result.age.round().clip(*config["population"]["age_range"]).astype(int)
    # FORDE's outer leaf bounds can be infinite. Schema ranges omit time,
    # whose separate submission contract requires 0 < time <= horizon.
    result["time"] = result.time.clip(time_floor, horizon)
    time_projection["changed_rows"] = int((result.time.to_numpy() != time_before).sum())
    time_projection["min_after"] = float(result.time.min())
    time_projection["max_after"] = float(result.time.max())
    validate_visible(result, COLUMNS)
    return result.loc[:, COLUMNS], {
        "backend": "official_arfpy",
        "package_version": package_version,
        "source_url": SOURCE_URL,
        "generation_truth_used": False,
        "background_used_for_fit": False,
        "conditioning": "separate_stratum_models" if recipe["strata"] else "unconditional",
        "strata": recipe["strata"],
        "retained_rows": retained,
        "generated_rows": len(source) - retained,
        "schema_changed_cells": int((result != before_schema).to_numpy().sum()),
        "effective_threads": 1,
        "fits": audits,
        "numpy_compatibility": "temporary_in1d_isin_alias" if numpy_compatibility else None,
        "time_schema_projection": time_projection,
    }
