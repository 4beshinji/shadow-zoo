"""Explore three structural Golden-data interventions on a frozen release.

Generation reads only the team's member data, permitted background, and C.
The later attack evaluation is a separate stage with separately frozen inputs."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from scipy.special import ndtri
from scipy.stats import rankdata
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC

MASTER_SEED = 2026092301


def recipes() -> list[dict]:
    """Freeze mechanisms and contrasts before opening their attack responses."""
    return [
        {
            "candidate_id": "graph_k12_a035",
            "kind": "graph",
            "neighbors": 12,
            "strength": 0.35,
            "seed": MASTER_SEED + 1,
        },
        {
            "candidate_id": "graph_k36_a070",
            "kind": "graph",
            "neighbors": 36,
            "strength": 0.70,
            "seed": MASTER_SEED + 2,
        },
        {
            "candidate_id": "ot_a035",
            "kind": "optimal_transport",
            "strength": 0.35,
            "seed": MASTER_SEED + 3,
        },
        {
            "candidate_id": "ot_a070",
            "kind": "optimal_transport",
            "strength": 0.70,
            "seed": MASTER_SEED + 4,
        },
        {
            "candidate_id": "cov_a035",
            "kind": "covariance_transport",
            "strength": 0.35,
            "seed": MASTER_SEED + 5,
        },
        {
            "candidate_id": "cov_a070",
            "kind": "covariance_transport",
            "strength": 0.70,
            "seed": MASTER_SEED + 6,
        },
    ]


def _scaled(frame: pd.DataFrame, reference: pd.DataFrame) -> np.ndarray:
    center = reference.loc[:, NUMERIC].median().to_numpy(float)
    spread = np.subtract(*np.percentile(reference.loc[:, NUMERIC], [75, 25], axis=0))
    spread = np.maximum(spread, 1e-6)
    return (frame.loc[:, NUMERIC].to_numpy(float) - center) / spread


def _rank_restore(original: pd.DataFrame, latent: np.ndarray) -> pd.DataFrame:
    """Change multivariate pairing while keeping each numeric empirical marginal."""
    out = original.copy()
    for index, column in enumerate(NUMERIC):
        ordered = np.sort(original[column].to_numpy())
        ranks = np.argsort(np.argsort(latent[:, index], kind="stable"), kind="stable")
        out[column] = ordered[ranks]
    return out.loc[:, COLUMNS].reset_index(drop=True)


def _matrix_root(matrix: np.ndarray, power: float) -> np.ndarray:
    values, vectors = np.linalg.eigh(matrix)
    values = np.maximum(values, 1e-5)
    return (vectors * values**power) @ vectors.T


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Apply a structural transform without query, truth, or attack inputs."""
    _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(inputs["member"]):
        raise ValueError("Release and member row counts differ")
    strength = float(recipe["strength"])
    if not np.isfinite(strength) or not 0 < strength <= 1:
        raise ValueError("strength must be in (0, 1]")
    rng = np.random.default_rng(int(recipe["seed"]))
    x = _scaled(release, inputs["member"])
    kind = recipe["kind"]
    detail: dict = {"kind": kind, "strength": strength}
    if kind == "graph":
        neighbors = int(recipe["neighbors"])
        if not 2 <= neighbors < len(release):
            raise ValueError("Invalid graph neighborhood")
        indices = NearestNeighbors(n_neighbors=neighbors + 1).fit(x).kneighbors(x)[1][:, 1:]
        # A graph diffusion step shrinks isolated configurations toward their
        # local manifold. Rank restoration tests dependency changes alone.
        latent = (1 - strength) * x + strength * x[indices].mean(axis=1)
        detail["neighbors"] = neighbors
    elif kind == "optimal_transport":
        background = inputs["background"].reset_index(drop=True)
        if len(background) < len(release):
            raise ValueError("Background too small for distinct donor matching")
        selected = rng.choice(len(background), len(release), replace=False)
        donor = background.iloc[selected].reset_index(drop=True)
        y = _scaled(donor, inputs["member"])
        cost = cdist(x, y, metric="sqeuclidean")
        for column in ("sex", "smoking", "prefecture"):
            cost += 0.5 * (
                release[column].astype(str).to_numpy()[:, None]
                != donor[column].astype(str).to_numpy()[None, :]
            )
        rows, columns = linear_sum_assignment(cost)
        match = np.empty(len(release), dtype=int)
        match[rows] = columns
        latent = (1 - strength) * x + strength * y[match]
        detail.update(
            mean_match_cost=float(cost[rows, columns].mean()),
            unique_background_donors=int(len(np.unique(match))),
        )
    elif kind == "covariance_transport":

        def gaussian_ranks(frame: pd.DataFrame) -> np.ndarray:
            arr = frame.loc[:, NUMERIC].to_numpy(float)
            return np.column_stack(
                [
                    ndtri((rankdata(arr[:, j], method="average") - 0.5) / len(arr))
                    for j in range(arr.shape[1])
                ]
            )

        current = gaussian_ranks(release)
        target = gaussian_ranks(inputs["member"])
        current_cov = np.cov(current, rowvar=False)
        target_cov = np.cov(target, rowvar=False)
        transported = (
            (current - current.mean(axis=0))
            @ _matrix_root(current_cov, -0.5)
            @ _matrix_root(target_cov, 0.5)
        )
        latent = (1 - strength) * current + strength * transported
        detail["covariance_distance_before"] = float(np.linalg.norm(current_cov - target_cov))
    else:
        raise ValueError(f"Unknown mechanism: {kind}")
    # Break exact ties reproducibly, without creating a visible value by noise.
    latent = latent + rng.normal(0, 1e-10, size=latent.shape)
    out = _rank_restore(release, latent)
    validate_visible(out, COLUMNS)
    detail["changed_numeric_cells"] = int(
        (out.loc[:, NUMERIC] != release.loc[:, NUMERIC]).to_numpy().sum()
    )
    return out, detail
