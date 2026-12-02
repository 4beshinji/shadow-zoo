"""Explore rare-stratum covariance transport without changing ordinary rows."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import ndtri
from scipy.stats import rankdata

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import NUMERIC, detected_rare
from shadow_zoo.methods.generators.structure_transport.divergent import (
    _matrix_root,
    _rank_restore,
)

MASTER_SEED = 2026092302


SEED_COUNT = 16


STRENGTHS = (0.2, 0.5, 0.8)


def recipes() -> list[dict]:
    planned = []
    for level, strength in enumerate(STRENGTHS):
        for replicate in range(SEED_COUNT):
            seed = int(np.random.SeedSequence([MASTER_SEED, level, replicate]).generate_state(1)[0])
            candidate_id = f"rare_cov_a{int(strength * 100):02d}_seed{replicate:02d}"
            planned.append(
                {
                    "candidate_id": candidate_id,
                    "kind": "rare_covariance_bootstrap",
                    "strength": strength,
                    "replicate": replicate,
                    "seed": seed,
                }
            )
    return planned


def _gaussian_ranks(values: np.ndarray) -> np.ndarray:
    return np.column_stack(
        [
            ndtri((rankdata(values[:, j], method="average") - 0.5) / len(values))
            for j in range(values.shape[1])
        ]
    )


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Change only the detected-rare numeric coupling using own true-rare B."""
    member, _, true_rare, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    strength = float(recipe["strength"])
    if not np.isfinite(strength) or not 0 < strength <= 1:
        raise ValueError("Invalid strength")
    selected = detected_rare(release, schema["rare_detector"])
    if selected.sum() < 8 or true_rare.sum() < 8:
        raise ValueError("Rare strata too small for covariance transport")
    rng = np.random.default_rng(int(recipe["seed"]))
    source_rare = release.loc[selected].reset_index(drop=True)
    member_rare = member.loc[true_rare, NUMERIC].to_numpy(float)
    bootstrap = member_rare[rng.integers(len(member_rare), size=len(member_rare))]
    z = _gaussian_ranks(source_rare.loc[:, NUMERIC].to_numpy(float))
    target = _gaussian_ranks(bootstrap)
    cov = np.cov(z, rowvar=False)
    target_cov = np.cov(target, rowvar=False)
    # The true-rare reference is small; shrink its bootstrap covariance to
    # identity before transport to avoid unstable near-null directions.
    target_cov = 0.75 * target_cov + 0.25 * np.eye(target_cov.shape[0])
    moved = (z - z.mean(axis=0)) @ _matrix_root(cov, -0.5) @ _matrix_root(target_cov, 0.5)
    latent = (1 - strength) * z + strength * moved
    latent += rng.normal(0, 1e-10, size=latent.shape)
    changed = _rank_restore(source_rare, latent)
    out = release.copy()
    out.loc[selected, list(COLUMNS)] = changed.to_numpy()
    out = out.loc[:, COLUMNS].reset_index(drop=True)
    validate_visible(out, COLUMNS)
    return out, {
        "kind": recipe["kind"],
        "strength": strength,
        "seed": recipe["seed"],
        "source_detected_rare": int(selected.sum()),
        "member_true_rare": int(true_rare.sum()),
        "result_detected_rare": int(detected_rare(out, schema["rare_detector"]).sum()),
        "changed_numeric_cells": int(
            (out.loc[:, NUMERIC] != release.loc[:, NUMERIC]).to_numpy().sum()
        ),
    }
