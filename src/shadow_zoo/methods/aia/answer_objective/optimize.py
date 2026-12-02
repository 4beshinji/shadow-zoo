"""A6 policy optimization: coordinate sweep and the population policy CLI.

The sweep moves one row at a time over valid candidates only, never returning a
solution worse than any starting point on the same surrogate. The real pair
score is measured separately; surrogate improvement is not a monotone guarantee."""

from __future__ import annotations

import numpy as np

from shadow_zoo.methods.aia.answer_objective.group import (
    group_contribution,
    validate_group_tensors,
)
from shadow_zoo.methods.aia.answer_objective.population import expected_score
from shadow_zoo.methods.common.aia_contracts import CandidateBatch


def canonical_query_order(
    probability: np.ndarray,
    groups: np.ndarray,
    candidates: CandidateBatch,
    *,
    weights: np.ndarray | None = None,
) -> np.ndarray:
    """Order rows by valid coordinates and forecast content, excluding opaque IDs.

    Accept one law or a weighted family mixture. Family records are themselves
    content-sorted, so reordering the same laws and weights preserves traversal.
    Equal numeric rows retain input position; their joint allocation can differ.
    """
    p, g = np.asarray(probability, float), np.asarray(groups, float)
    if p.ndim == 3:
        p, g = p[None], g[None]
    if p.ndim != 4 or g.ndim != 3 or len(p) != len(g) or not len(p):
        raise ValueError("Invalid canonical forecast law shape")
    for law, group in zip(p, g, strict=True):
        validate_group_tensors(law, group, candidates)
    w = np.full(len(p), 1 / len(p)) if weights is None else np.asarray(weights, float)
    if (
        w.shape != (len(p),)
        or not np.isfinite(w).all()
        or (w < 0).any()
        or not np.isclose(w.sum(), 1)
    ):
        raise ValueError("Invalid canonical forecast weights")
    columns = np.array(
        [
            np.lexsort((row, ~mask))
            for row, mask in zip(candidates.values, candidates.valid, strict=True)
        ]
    )
    values = np.take_along_axis(candidates.values, columns, axis=1)
    valid = np.take_along_axis(candidates.valid, columns, axis=1)
    ordered_p = np.take_along_axis(p, columns[None, :, None, :], axis=3)
    keys = []
    for row in range(len(candidates.query_ids)):
        laws = sorted(
            tuple(
                [float(w[family]), *g[family, row], *ordered_p[family, row, :, valid[row]].ravel()]
            )
            for family in range(len(p))
        )
        keys.append(
            tuple(
                [
                    int(valid[row].sum()),
                    *values[row, valid[row]],
                    float(candidates.values[row, candidates.baseline_index[row]]),
                    *(value for law in laws for value in law),
                ]
            )
        )
    return np.array(sorted(range(len(keys)), key=keys.__getitem__))


def canonical_population_order(probability: np.ndarray, groups: np.ndarray) -> np.ndarray:
    """Content traversal for the established fixed-grid population policy."""
    from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS

    n = len(groups)
    batch = CandidateBatch(
        tuple(str(row) for row in range(n)),
        np.tile(ACTIONS, (n, 1)),
        np.ones((n, len(ACTIONS)), bool),
        np.zeros(n, dtype=int),
    )
    return canonical_query_order(probability, groups, batch)


def coordinate_sweep(
    contribution,
    counts,
    valid,
    initial,
    objective,
) -> tuple[np.ndarray, np.ndarray]:
    """One-pass coordinate ascent over valid candidates; tie keeps the action."""
    c = np.asarray(contribution, dtype=float)  # (n, 4, k)
    n_group = np.asarray(counts, dtype=float)
    mask = np.asarray(valid)
    chosen = np.asarray(initial).copy()
    if c.ndim != 3 or c.shape[1] != 4 or n_group.shape != (4,):
        raise ValueError("Invalid group contributions")
    n, _, k = c.shape
    if mask.shape != (n, k) or mask.dtype != np.bool_:
        raise ValueError("Invalid candidate mask")
    if chosen.shape != (n,) or not np.issubdtype(chosen.dtype, np.integer):
        raise ValueError("Invalid initial actions")
    if n == 0 or k == 0 or ((chosen < 0) | (chosen >= k)).any():
        raise ValueError("Empty input or invalid action index")
    if not mask[np.arange(n), chosen].all():
        raise ValueError("Initial action is invalid")
    if not np.isfinite(c).all() or not np.isfinite(n_group).all():
        raise ValueError("Nonfinite contribution")
    if (c < 0).any() or (n_group < 0).any():
        raise ValueError("Negative contribution/count")
    totals = c[np.arange(n), :, chosen].sum(axis=0)
    current = float(objective(totals, n_group))
    if not np.isfinite(current):
        raise ValueError("Nonfinite objective")
    trace = [current]
    for row in range(n):
        trials = totals[None, :] - c[row, :, chosen[row]][None, :] + c[row].T
        scores = np.asarray(objective(trials, n_group), dtype=float)
        if scores.shape != (k,) or not np.isfinite(scores[mask[row]]).all():
            raise ValueError("Invalid candidate objectives")
        scores = np.where(mask[row], scores, -np.inf)
        best = int(np.argmax(scores))
        if scores[best] > current + 1e-12:
            chosen[row] = best
            totals = trials[best].copy()
            current = float(scores[best])
        trace.append(current)
    return chosen, np.asarray(trace)


def optimize_policy(
    p: np.ndarray,
    g: np.ndarray,
    candidates: CandidateBatch,
    starts: list[np.ndarray],
    *,
    sweeps: int = 1,
) -> tuple[np.ndarray, dict]:
    """Sweep observable forecast/candidate values; retain the baseline on ties.

    Opaque query IDs align outputs only. Exactly equal numeric rows retain their
    input order; a joint objective may give those rows different actions. Their
    action allocation is exchangeable rather than pointwise identity invariant.
    """
    validate_group_tensors(p, g, candidates)
    if not isinstance(sweeps, int) or sweeps < 1:
        raise ValueError("Invalid objective sweep count")
    n, k = candidates.values.shape
    row_order = canonical_query_order(p, g, candidates)
    column_order = np.argsort(candidates.values[row_order], axis=1, kind="stable")
    ordered_values = np.take_along_axis(candidates.values[row_order], column_order, axis=1)
    ordered_valid = np.take_along_axis(candidates.valid[row_order], column_order, axis=1)
    if any(
        len(np.unique(ordered_values[i, ordered_valid[i]])) != ordered_valid[i].sum()
        for i in range(n)
    ):
        raise ValueError("Duplicate valid candidate time")
    contribution = np.take_along_axis(
        group_contribution(np.asarray(p)[row_order], np.asarray(g)[row_order]),
        column_order[:, None, :],
        axis=2,
    )
    counts = np.asarray(g, dtype=float)[row_order].sum(axis=0)
    inverse_column = np.argsort(column_order, axis=1)
    baseline = inverse_column[np.arange(n), candidates.baseline_index[row_order]]
    initial_actions = [baseline]
    for start in starts:
        values = np.asarray(start)
        if values.shape != (n,) or not np.issubdtype(values.dtype, np.integer):
            raise ValueError("Invalid initial action")
        if ((values < 0) | (values >= k)).any():
            raise ValueError("Initial action out of range")
        canonical = inverse_column[np.arange(n), values[row_order]]
        if not any(np.array_equal(canonical, seen) for seen in initial_actions):
            initial_actions.append(canonical)
    best, best_score, records = None, -np.inf, []
    for initial in initial_actions:
        chosen = initial.copy()
        trace_parts = []
        sweep_records = []
        for sweep in range(sweeps):
            updated, trace = coordinate_sweep(
                contribution, counts, ordered_valid, chosen, expected_score
            )
            sweep_records.append(
                {
                    "sweep": sweep + 1,
                    "initial_objective": float(trace[0]),
                    "final_objective": float(trace[-1]),
                    "changed_queries": int(np.sum(updated != chosen)),
                    "objective_trace": trace.tolist(),
                }
            )
            trace_parts.extend(trace if not trace_parts else trace[1:])
            if np.array_equal(updated, chosen):
                break
            chosen = updated
        score = float(
            expected_score(contribution[np.arange(len(chosen)), :, chosen].sum(0), counts)
        )
        records.append(
            {
                "initial": float(trace_parts[0]),
                "final": score,
                "steps": len(trace_parts) - 1,
                "sweeps_run": (len(trace_parts) - 1) // n,
                "sweeps": sweep_records,
            }
        )
        if score > best_score + 1e-12:
            best, best_score = chosen.copy(), score
    original = column_order[np.arange(n), best]
    result = np.empty(n, dtype=int)
    result[row_order] = original
    return result, {
        "objective": best_score,
        "starts": records,
        "candidate_order": "value_ascending",
        "query_order": "visible_forecast_candidate_value_order",
        "equal_numeric_row_ties": "stable_input_position_exchangeable_actions",
        "query_id_values_used_for_traversal": False,
    }
