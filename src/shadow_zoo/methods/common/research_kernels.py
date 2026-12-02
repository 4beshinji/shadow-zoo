"""Deterministic kernels derived from the 2026 public-research method cards.

These functions are adapters for controlled experiments, not reproductions of
the cited work and not claims about any participant's implementation.  They
only consume the arguments passed by the caller; membership, private labels,
and evaluation truth are deliberately absent from the interfaces."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import numpy as np
import pandas as pd


def mix_probability_tables(
    primary: np.ndarray,
    auxiliary: np.ndarray,
    weight: float,
) -> np.ndarray:
    """Mix two row-wise categorical distributions after independent normalization.

    This is the reusable O-M02/E02 kernel.  A caller must estimate ``weight``
    from permitted visible data and record that estimate separately from the
    returned table.  The function does not accept a hidden target distribution.
    """

    first = np.asarray(primary, dtype=float)
    second = np.asarray(auxiliary, dtype=float)
    if first.ndim != 2 or second.ndim != 2 or first.shape != second.shape:
        raise ValueError("Probability tables must have the same two-dimensional shape")
    if not 0 <= weight <= 1 or not np.isfinite(weight):
        raise ValueError("Mixing weight must be finite and lie in [0, 1]")
    if not np.isfinite(first).all() or not np.isfinite(second).all():
        raise ValueError("Probability tables must be finite")
    if (first < 0).any() or (second < 0).any():
        raise ValueError("Probability tables cannot contain negative values")
    first_sum = first.sum(axis=1, keepdims=True)
    second_sum = second.sum(axis=1, keepdims=True)
    if (first_sum <= 0).any() or (second_sum <= 0).any():
        raise ValueError("Each probability row must have positive mass")
    first = first / first_sum
    second = second / second_sum
    return (1 - weight) * first + weight * second


def repair_count_table(
    noisy_counts: Sequence[float],
    *,
    total: int | None = None,
    integerize: bool = True,
    preserve_total: bool = True,
) -> np.ndarray:
    """Repair nonnegative noisy counts and optionally restore an integer total.

    Negative entries are clipped before an optional rescaling.  When
    ``preserve_total`` is true, the largest-remainder rule uses stable index
    order for ties, making the O-M06 comparison reproducible.  This is a
    post-processing kernel; it does not provide a new privacy guarantee.
    """

    values = np.asarray(noisy_counts, dtype=float)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError("Counts must be a nonempty finite one-dimensional array")
    if total is not None and (total < 0 or int(total) != total):
        raise ValueError("Total must be a nonnegative integer")
    clipped = np.maximum(values, 0.0)
    target = int(np.rint(clipped.sum())) if total is None else int(total)
    if target == 0:
        return np.zeros(len(values), dtype=np.int64 if integerize else float)
    mass = float(clipped.sum())
    if mass <= 0:
        raise ValueError("Positive total cannot be recovered from an all-negative table")
    scaled = clipped * (target / mass)
    if not integerize:
        return scaled
    if not preserve_total:
        return np.rint(scaled).astype(np.int64)
    result = np.floor(scaled).astype(np.int64)
    remaining = target - int(result.sum())
    if remaining < 0 or remaining > len(result):
        raise ValueError("Largest-remainder allocation is inconsistent")
    if remaining:
        remainder = scaled - result
        order = np.argsort(-remainder, kind="stable")
        result[order[:remaining]] += 1
    return result


def expand_count_table(labels: Sequence[object], counts: Sequence[int]) -> np.ndarray:
    """Expand repaired category counts into a deterministic row-level vector."""

    values = np.asarray(counts)
    if values.ndim != 1 or len(labels) != len(values):
        raise ValueError("Labels and counts must be aligned one-dimensional arrays")
    if (values < 0).any() or not np.isfinite(values.astype(float)).all():
        raise ValueError("Counts must be finite and nonnegative")
    if not np.equal(values, np.floor(values)).all():
        raise ValueError("Expansion requires integer counts")
    return np.repeat(np.asarray(labels, dtype=object), values.astype(np.int64))


def combination_surprisal(
    frame: pd.DataFrame,
    column_sets: Sequence[Sequence[str]],
    *,
    smoothing: float = 0.0,
) -> pd.DataFrame:
    """Return row-level counts and surprisal for selected column combinations.

    The O-M08 adapter treats a table column as a typed value.  It does not
    stringify columns into an n-gram sequence.  Numeric binning, if desired,
    must therefore happen explicitly in the input frame before this function
    is called.  ``smoothing`` is an analysis choice and must be fixed in the
    experiment manifest.
    """

    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("A nonempty DataFrame is required")
    if not np.isfinite(smoothing) or smoothing < 0:
        raise ValueError("Smoothing must be finite and nonnegative")
    result = pd.DataFrame(index=frame.index)
    seen: set[tuple[str, ...]] = set()
    for raw_columns in column_sets:
        columns = tuple(raw_columns)
        if not columns or len(set(columns)) != len(columns):
            raise ValueError("Each column combination must contain unique columns")
        if columns in seen:
            raise ValueError("Duplicate column combination")
        seen.add(columns)
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"Unknown combination columns: {sorted(missing)}")
        values = frame.loc[:, list(columns)]
        if values.isna().any().any():
            raise ValueError("Missing values must be handled before combination scoring")
        keys = list(values.itertuples(index=False, name=None))
        counts = Counter(keys)
        support = len(counts)
        denominator = len(keys) + smoothing * support
        row_counts = np.asarray([counts[key] for key in keys], dtype=np.int64)
        probabilities = (row_counts + smoothing) / denominator
        suffix = "__".join(columns)
        result[f"count__{suffix}"] = row_counts
        result[f"surprisal__{suffix}"] = -np.log(probabilities)
    return result


def hazard_to_event_pmf(hazard: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert discrete event hazards into event-bin and tail probabilities."""

    values = np.asarray(hazard, dtype=float)
    if values.ndim != 2 or values.shape[1] == 0 or not np.isfinite(values).all():
        raise ValueError("Hazard must be a nonempty finite two-dimensional array")
    if (values < 0).any() or (values > 1).any():
        raise ValueError("Hazard values must lie in [0, 1]")
    survival_before = np.concatenate(
        [np.ones((len(values), 1)), np.cumprod(1 - values[:, :-1], axis=1)], axis=1
    )
    event_mass = survival_before * values
    tail_mass = np.prod(1 - values, axis=1)
    return event_mass, tail_mass


def decode_event_windows(
    hazard: np.ndarray,
    bin_edges: Sequence[float],
    windows: Sequence[tuple[float, float]],
    *,
    fallback: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Decode the most probable event window into a point answer.

    Window membership is evaluated at bin midpoints.  The returned point is a
    probability-weighted midpoint within the selected window; rows with no
    event mass use ``fallback``.  The result is a model-side adapter for O-M09,
    not a replacement for the official scoring rule.
    """

    edges = np.asarray(bin_edges, dtype=float)
    if edges.ndim != 1 or len(edges) < 2 or not np.isfinite(edges).all():
        raise ValueError("Bin edges must be a finite one-dimensional array")
    if not np.all(np.diff(edges) > 0):
        raise ValueError("Bin edges must be strictly increasing")
    if not np.isfinite(fallback):
        raise ValueError("Fallback must be finite")
    event_mass, tail_mass = hazard_to_event_pmf(hazard)
    if event_mass.shape[1] != len(edges) - 1:
        raise ValueError("Hazard bins and bin edges do not agree")
    if not windows:
        raise ValueError("At least one decoding window is required")
    midpoints = (edges[:-1] + edges[1:]) / 2
    window_masks = []
    for lower, upper in windows:
        if not np.isfinite(lower) or not np.isfinite(upper) or upper <= lower:
            raise ValueError("Decoding windows must be finite and increasing")
        mask = (midpoints >= lower) & (midpoints < upper)
        if not mask.any():
            raise ValueError("Every decoding window must contain a bin midpoint")
        window_masks.append(mask)
    masses = np.column_stack([event_mass[:, mask].sum(axis=1) for mask in window_masks])
    selected = masses.argmax(axis=1)
    selected_mass = masses[np.arange(len(masses)), selected]
    answers = np.full(len(masses), fallback, dtype=float)
    for window_index, mask in enumerate(window_masks):
        rows = selected == window_index
        if not rows.any():
            continue
        weighted = (event_mass[rows][:, mask] * midpoints[mask]).sum(axis=1)
        mass = selected_mass[rows]
        answers[rows] = np.divide(
            weighted,
            mass,
            out=np.full(len(mass), fallback, dtype=float),
            where=mass > 0,
        )
    return answers, selected_mass, tail_mass


__all__ = [
    "combination_surprisal",
    "decode_event_windows",
    "expand_count_table",
    "hazard_to_event_pmf",
    "mix_probability_tables",
    "repair_count_table",
]
