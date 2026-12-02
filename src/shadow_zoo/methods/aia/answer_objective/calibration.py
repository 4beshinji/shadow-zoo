"""Frozen GI02 transfer, stratified scoring, calibration and search diagnostics.

Prediction stages consume visible inputs only. Calibration fits development
populations only; old confirmation/public analyses remain retrospective."""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS
from shadow_zoo.methods.aia.answer_objective.population import (
    expected_score,
    population_actions,
)

VARIANTS = ("search30", "cal_group", "cal_hit", "cal_both")


def objective_value(p: np.ndarray, g: np.ndarray, actions: np.ndarray) -> float:
    """Evaluate any registered action vector under the same plug-in objective."""
    indices = action_indices(actions)
    contributions = p * g[:, :, None]
    return float(expected_score(contributions[np.arange(len(g)), :, indices].sum(0), g.sum(0)))


def action_indices(actions: np.ndarray) -> np.ndarray:
    indices = np.abs(np.asarray(actions)[:, None] - ACTIONS).argmin(1)
    if not np.allclose(ACTIONS[indices], actions, atol=1e-12, rtol=0):
        raise ValueError("Unregistered action")
    return indices


def search_actions(
    p: np.ndarray, g: np.ndarray, signed: np.ndarray, sweeps: int = 30
) -> tuple[np.ndarray, dict]:
    """Use original starts plus signed RF, preserving monotone improvements."""
    population_actions(p, g)  # Validate with the original implementation.
    contribution, counts = p * g[:, :, None], g.sum(0)
    pm, pc = p[:, [0, 2]].mean(axis=1), p[:, [1, 3]].mean(axis=1)
    starts = [
        np.argmax(pm - pc, axis=1),
        np.argmax((pm - pc) / np.maximum(1 - pc, 0.05), axis=1),
        action_indices(signed),
    ]
    best, best_value, records = None, -np.inf, []
    for initial in starts:
        selected = initial.copy()
        totals = contribution[np.arange(len(g)), :, selected].sum(0)
        initial_value = float(expected_score(totals, counts))
        converged = False
        for iteration in range(sweeps):
            changed = False
            for row in range(len(g)):
                candidates = totals - contribution[row, :, selected[row]] + contribution[row].T
                values = expected_score(candidates, counts)
                chosen = int(values.argmax())
                if values[chosen] > expected_score(totals, counts) + 1e-12:
                    totals, selected[row], changed = candidates[chosen], chosen, True
            if not changed:
                converged = True
                break
        value = float(expected_score(totals, counts))
        records.append(
            {
                "initial": initial_value,
                "final": value,
                "sweeps": iteration + 1,
                "converged": converged,
            }
        )
        if value > best_value:
            best, best_value = selected.copy(), value
    return ACTIONS[best], {
        "objective": best_value,
        "starts": records,
        "signed_objective": objective_value(p, g, signed),
    }


def fit_calibrators(p: np.ndarray, g: np.ndarray, labels: np.ndarray, hits: np.ndarray) -> dict:
    """Fit group and action calibration using supplied development rows only."""
    groups, heads = [], []
    for j in range(4):
        groups.append(IsotonicRegression(out_of_bounds="clip").fit(g[:, j], labels == j))
        mask = labels == j
        if not mask.any():
            raise ValueError("Missing development group")
        heads.append(
            [
                IsotonicRegression(out_of_bounds="clip").fit(p[mask, j, k], hits[mask, k])
                for k in range(len(ACTIONS))
            ]
        )
    return {"groups": groups, "heads": heads}


def apply_calibrators(
    cal: dict, p: np.ndarray, g: np.ndarray, variant: str
) -> tuple[np.ndarray, np.ndarray]:
    pp, gg = p.copy(), g.copy()
    if variant in ("cal_group", "cal_both"):
        gg = np.column_stack([c.predict(g[:, j]) for j, c in enumerate(cal["groups"])])
        zero = gg.sum(1) == 0
        gg[zero] = g[zero]
        gg /= gg.sum(1, keepdims=True)
    if variant in ("cal_hit", "cal_both"):
        for j in range(4):
            for k, c in enumerate(cal["heads"][j]):
                pp[:, j, k] = c.predict(p[:, j, k])
    return pp, gg
