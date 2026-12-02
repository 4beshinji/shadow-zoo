"""Seed sweep for structural Golden mechanisms and each nested rare-utility term."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import ndtri
from scipy.stats import rankdata
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC
from shadow_zoo.methods.generators.structure_transport.divergent import (
    MASTER_SEED,
    _matrix_root,
    _rank_restore,
    _scaled,
    recipes,
    transform,
)

SEED_COUNT = 16


def seed_recipes() -> list[dict]:
    """Each cell varies sampling uncertainty independently of the first batch."""
    planned = []
    for base_index, base in enumerate(recipes()):
        for replicate in range(SEED_COUNT):
            seed = int(
                np.random.SeedSequence([MASTER_SEED, 7301, base_index, replicate]).generate_state(
                    1
                )[0]
            )
            kind = {
                "graph": "graph_subsample",
                "covariance_transport": "covariance_bootstrap",
                "optimal_transport": "optimal_transport",
            }[base["kind"]]
            planned.append(
                {
                    **base,
                    "kind": kind,
                    "candidate_id": f"{base['candidate_id']}_seed{replicate:02d}",
                    "base_id": base["candidate_id"],
                    "replicate": replicate,
                    "seed": seed,
                }
            )
    return planned


def seeded_transform(
    release: pd.DataFrame, inputs: dict, recipe: dict
) -> tuple[pd.DataFrame, dict]:
    """One stochastic replicate; all random draws come from the declared seed."""
    _inputs(inputs)
    validate_visible(release, COLUMNS)
    seed = int(recipe["seed"])
    rng = np.random.default_rng(seed)
    kind = recipe["kind"]
    strength = float(recipe["strength"])
    if not np.isfinite(strength) or not 0 < strength <= 1:
        raise ValueError("Invalid strength")
    if kind == "optimal_transport":
        return transform(release, inputs, recipe)
    x = _scaled(release, inputs["member"])
    if kind == "graph_subsample":
        pool_size = int(recipe["neighbors"])
        if not 3 <= pool_size < len(release):
            raise ValueError("Invalid graph pool size")
        neighbors = NearestNeighbors(n_neighbors=pool_size + 1).fit(x).kneighbors(x)[1][:, 1:]
        selected = np.argsort(rng.random(neighbors.shape), axis=1)[:, : max(2, pool_size // 3)]
        local = np.take_along_axis(neighbors, selected, axis=1)
        latent = (1 - strength) * x + strength * x[local].mean(axis=1)
        detail = {"neighbor_pool": pool_size, "drawn_per_row": local.shape[1]}
    elif kind == "covariance_bootstrap":
        member = inputs["member"].loc[:, NUMERIC].to_numpy(float)
        sample = member[rng.integers(len(member), size=len(member))]
        current = release.loc[:, NUMERIC].to_numpy(float)

        def gaussian_ranks(values: np.ndarray) -> np.ndarray:
            return np.column_stack(
                [
                    ndtri((rankdata(values[:, j], method="average") - 0.5) / len(values))
                    for j in range(values.shape[1])
                ]
            )

        z = gaussian_ranks(current)
        target = gaussian_ranks(sample)
        cov = np.cov(z, rowvar=False)
        target_cov = np.cov(target, rowvar=False)
        moved = (z - z.mean(axis=0)) @ _matrix_root(cov, -0.5) @ _matrix_root(target_cov, 0.5)
        latent = (1 - strength) * z + strength * moved
        detail = {
            "bootstrap_rows": len(sample),
            "target_covariance_distance": float(np.linalg.norm(cov - target_cov)),
        }
    else:
        raise ValueError(f"Unknown seeded mechanism: {kind}")
    latent += rng.normal(0, 1e-10, size=latent.shape)
    out = _rank_restore(release, latent)
    validate_visible(out, COLUMNS)
    detail.update(
        kind=kind,
        seed=seed,
        strength=strength,
        changed_numeric_cells=int(
            (out.loc[:, NUMERIC] != release.loc[:, NUMERIC]).to_numpy().sum()
        ),
    )
    return out, detail
