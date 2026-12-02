"""A5 time distribution with censoring atoms and exact closed-window mass.

A ``TimeDistributionBatch`` mixes discrete atoms (exact endpoints or rounded
points) and continuous uniform bins. Window probability adds the atom mass where
``abs(t-a)<=tau`` and integrates each bin's overlap with ``[a-tau, a+tau]``."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from shadow_zoo.methods.common.aia_contracts import CandidateBatch, validate_candidate_batch

COMPONENTS = ("onset", "death", "censor", "residual")


def _readonly(values, dtype=float) -> np.ndarray:
    array = np.asarray(values, dtype=dtype).copy()
    array.flags.writeable = False
    return array


@dataclass(frozen=True)
class TimeDistributionBatch:
    query_ids: tuple[str, ...]
    bin_edges: np.ndarray
    bin_mass: np.ndarray
    atom_times: np.ndarray
    atom_mass: np.ndarray
    component_mass: dict

    def __post_init__(self) -> None:
        object.__setattr__(self, "query_ids", tuple(str(v) for v in self.query_ids))
        object.__setattr__(self, "bin_edges", _readonly(self.bin_edges))
        object.__setattr__(self, "bin_mass", _readonly(self.bin_mass))
        object.__setattr__(self, "atom_times", _readonly(self.atom_times))
        object.__setattr__(self, "atom_mass", _readonly(self.atom_mass))
        object.__setattr__(
            self,
            "component_mass",
            {name: _readonly(mass) for name, mass in self.component_mass.items()},
        )


def validate_time_distribution(batch: TimeDistributionBatch) -> None:
    ids = batch.query_ids
    if not ids or len(set(ids)) != len(ids) or any(not i for i in ids):
        raise ValueError("Invalid query IDs")
    n = len(ids)
    edges = batch.bin_edges
    if edges.ndim != 1:
        raise ValueError("Bin edges must be one-dimensional")
    if not np.isfinite(edges).all():
        raise ValueError("Nonfinite bin edge")
    if len(edges) == 0:
        bins = 0
    elif len(edges) >= 2 and np.any(np.diff(edges) <= 0):
        raise ValueError("Bin edges must be strictly ascending")
    elif len(edges) == 1:
        raise ValueError("Bin edges need at least two endpoints")
    else:
        bins = len(edges) - 1
    if batch.bin_mass.shape != (n, bins):
        raise ValueError("Bin mass shape mismatch")
    atoms = batch.atom_times
    if not np.isfinite(atoms).all():
        raise ValueError("Nonfinite atom time")
    if atoms.ndim != 1 or len(atoms) != len(set(atoms)):
        raise ValueError("Atom times must be unique")
    if batch.atom_mass.shape != (n, len(atoms)):
        raise ValueError("Atom mass shape mismatch")
    if not np.isfinite(batch.bin_mass).all() or not np.isfinite(batch.atom_mass).all():
        raise ValueError("Nonfinite mass")
    if (batch.bin_mass < 0).any() or (batch.atom_mass < 0).any():
        raise ValueError("Negative mass")
    if (batch.bin_edges < 0).any() or (batch.atom_times < 0).any():
        raise ValueError("Negative time")
    if not np.allclose(
        batch.bin_mass.sum(axis=1) + batch.atom_mass.sum(axis=1), 1.0, rtol=0, atol=1e-12
    ):
        raise ValueError("Mass must sum to one")
    if batch.component_mass:
        if set(batch.component_mass) != set(COMPONENTS):
            raise ValueError("Incomplete distribution component mass")
        values = np.stack([batch.component_mass[name] for name in COMPONENTS], axis=1)
        if (
            values.shape != (n, len(COMPONENTS))
            or not np.isfinite(values).all()
            or (values < 0).any()
            or not np.allclose(values.sum(axis=1), 1.0, rtol=0, atol=1e-12)
        ):
            raise ValueError("Invalid distribution component mass")


def empirical_window_mass(
    times: np.ndarray,
    weights: np.ndarray,
    answers: np.ndarray,
    *,
    tau: float = 0.5,
) -> np.ndarray:
    """Discrete support window mass, the reference for atom-only distributions."""
    t = np.asarray(times, dtype=float)
    w = np.asarray(weights, dtype=float)
    a = np.asarray(answers, dtype=float)
    if t.ndim != 1 or not len(t) or w.shape != t.shape or a.ndim != 1:
        raise ValueError("Invalid support/weight/answer shape")
    if not np.isfinite(t).all() or not np.isfinite(w).all() or not np.isfinite(a).all():
        raise ValueError("Nonfinite distribution")
    if (t < 0).any() or (a < 0).any() or (w < 0).any():
        raise ValueError("Negative time or mass")
    if not np.isclose(w.sum(), 1.0, rtol=0, atol=1e-12):
        raise ValueError("Mass must sum to one")
    if not np.isfinite(tau) or tau < 0:
        raise ValueError("Invalid tolerance")
    hits = np.abs(t[:, None] - a[None, :]) <= tau
    return w @ hits.astype(float)


def uniform_bin_window_mass(
    bin_edges: np.ndarray,
    bin_mass: np.ndarray,
    answers: np.ndarray,
    *,
    tau: float = 0.5,
) -> np.ndarray:
    """Integrate uniform bins over ``[a-tau, a+tau]``; a row sums to its bin mass."""
    edges = np.asarray(bin_edges, dtype=float)
    mass = np.asarray(bin_mass, dtype=float)
    a = np.asarray(answers, dtype=float)
    if edges.ndim != 1 or len(edges) < 2 or np.any(np.diff(edges) <= 0):
        raise ValueError("Bin edges must be strictly ascending")
    if not np.isfinite(edges).all() or (edges < 0).any():
        raise ValueError("Invalid bin edges")
    if mass.ndim != 2 or mass.shape[1] != len(edges) - 1 or a.ndim != 1:
        raise ValueError("Shape mismatch")
    if not np.isfinite(mass).all() or not np.isfinite(a).all() or not np.isfinite(tau):
        raise ValueError("Nonfinite input")
    if (mass < 0).any() or (a < 0).any() or tau < 0:
        raise ValueError("Negative input")
    lower = a[None, :] - tau
    upper = a[None, :] + tau
    left = edges[:-1, None]
    right = edges[1:, None]
    widths = right - left
    overlap = np.clip(np.minimum(right, upper) - np.maximum(left, lower), 0.0, None)
    return mass @ (overlap / widths)


def window_probability(
    batch: TimeDistributionBatch,
    answers: np.ndarray,
    *,
    tau: float = 0.5,
) -> np.ndarray:
    """Per-query window mass: atoms within tau plus each bin's interval overlap."""
    validate_time_distribution(batch)
    a = np.asarray(answers, dtype=float)
    if a.ndim != 1 or a.shape != (len(batch.query_ids),):
        raise ValueError("Answer shape mismatch")
    if not np.isfinite(a).all() or (a < 0).any() or not np.isfinite(tau) or tau < 0:
        raise ValueError("Invalid answer or tolerance")
    atom_hits = (np.abs(batch.atom_times[None, :] - a[:, None]) <= tau).astype(float)
    atom = (batch.atom_mass * atom_hits).sum(axis=1)
    bins = np.zeros(len(a))
    if batch.bin_mass.shape[1]:
        left = batch.bin_edges[:-1]
        right = batch.bin_edges[1:]
        widths = right - left
        lower = a[:, None] - tau
        upper = a[:, None] + tau
        overlap = np.clip(
            np.minimum(right[None, :], upper) - np.maximum(left[None, :], lower), 0.0, None
        )
        bins = (batch.bin_mass * (overlap / widths[None, :])).sum(axis=1)
    result = atom + bins
    if not np.isfinite(result).all() or (result < -1e-12).any() or (result > 1 + 1e-12).any():
        raise ValueError("Invalid window probability")
    return np.clip(result, 0, 1)


def window_probability_candidates(
    distribution: TimeDistributionBatch,
    candidates: CandidateBatch,
    *,
    tau: float = 0.5,
    query_chunk: int = 16,
    candidate_chunk: int = 128,
) -> np.ndarray:
    """Masked candidate windows with bounded atom buffers and bin CDF search."""
    validate_time_distribution(distribution)
    validate_candidate_batch(candidates)
    if distribution.query_ids != candidates.query_ids:
        raise ValueError("Distribution/candidate query IDs differ")
    if (
        not np.isfinite(tau)
        or tau < 0
        or type(query_chunk) is not int
        or type(candidate_chunk) is not int
        or query_chunk < 1
        or candidate_chunk < 1
    ):
        raise ValueError("Invalid candidate window configuration")
    n, k = candidates.values.shape
    result = np.zeros((n, k), dtype=float)
    bins = distribution.bin_mass.shape[1]
    edges = distribution.bin_edges
    atoms = distribution.atom_times
    for first in range(0, n, query_chunk):
        last = min(first + query_chunk, n)
        mass = distribution.bin_mass[first:last]
        prefix = np.pad(np.cumsum(mass, axis=1), ((0, 0), (1, 0)))
        atom_mass = distribution.atom_mass[first:last]
        for start in range(0, k, candidate_chunk):
            stop = min(start + candidate_chunk, k)
            answers = candidates.values[first:last, start:stop]
            values = np.zeros(answers.shape, dtype=float)
            if len(atoms):
                values += (
                    (np.abs(atoms[None, None, :] - answers[:, :, None]) <= tau)
                    * atom_mass[:, None, :]
                ).sum(axis=2)
            if bins:

                def cdf(bound: np.ndarray) -> np.ndarray:
                    index = np.clip(np.searchsorted(edges, bound, side="right") - 1, 0, bins - 1)
                    fraction = np.clip(
                        (bound - edges[index]) / (edges[index + 1] - edges[index]),
                        0.0,
                        1.0,
                    )
                    row = np.arange(last - first)[:, None]
                    return prefix[row, index] + mass[row, index] * fraction

                values += cdf(answers + tau) - cdf(answers - tau)
            result[first:last, start:stop] = np.where(
                candidates.valid[first:last, start:stop], values, 0.0
            )
    if not np.isfinite(result).all() or (result < -1e-12).any() or (result > 1 + 1e-12).any():
        raise ValueError("Invalid candidate window probability")
    return np.clip(result, 0, 1)


def binary64_window_bounds(times: np.ndarray, *, tau: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """First and last nonnegative finite floats satisfying the actual hit predicate.

    Nonnegative binary64 bit patterns have numeric order. The hit predicate is
    monotone on either side of each support value, even when subtraction rounds
    an arithmetic nextafter endpoint back onto the closed boundary.
    """
    t = np.asarray(times, dtype=np.float64).reshape(-1)
    if not len(t) or not np.isfinite(t).all() or (t < 0).any():
        raise ValueError("Invalid time support")
    if not np.isfinite(tau) or tau < 0:
        raise ValueError("Invalid tolerance")
    # Normalize negative zero before using unsigned numeric bit order.
    bits = np.maximum(t, 0).view(np.uint64)
    lo, hi = np.zeros_like(bits), bits.copy()
    while np.any(lo < hi):
        mid = lo + (hi - lo) // np.uint64(2)
        hit = np.abs(mid.view(np.float64) - t) <= tau
        hi = np.where(hit, mid, hi)
        lo = np.where(hit, lo, mid + np.uint64(1))
    first = lo.view(np.float64).copy()
    lo, hi = bits.copy(), np.full_like(bits, np.finfo(np.float64).max.view(np.uint64))
    while np.any(lo < hi):
        mid = lo + (hi - lo) // np.uint64(2) + (hi - lo) % np.uint64(2)
        hit = np.abs(mid.view(np.float64) - t) <= tau
        lo = np.where(hit, mid, lo)
        hi = np.where(hit, hi, mid - np.uint64(1))
    return first, lo.view(np.float64).copy()


def support_candidates(times: np.ndarray, baseline: np.ndarray, *, tau: float = 0.5) -> np.ndarray:
    """Preserve old coordinates and cover every binary64 support hit pattern."""
    t = np.asarray(times, dtype=float).reshape(-1)
    b = np.asarray(baseline, dtype=float).reshape(-1)
    if not len(t) or not len(b) or not np.isfinite(np.r_[t, b]).all():
        raise ValueError("Missing or nonfinite support")
    if (t < 0).any() or (b < 0).any() or not np.isfinite(tau) or tau < 0:
        raise ValueError("Invalid times/tolerance")
    first, last = binary64_window_bounds(np.unique(t), tau=tau)
    with np.errstate(over="ignore", invalid="ignore"):
        edges = np.unique(np.r_[t - tau, t + tau])
        middles = edges[:-1] + np.diff(edges) / 2
        exact = np.r_[first, last, np.nextafter(first, -np.inf), np.nextafter(last, np.inf)]
        raw = np.r_[
            b,
            t,
            0.0,
            edges,
            np.nextafter(edges, -np.inf),
            np.nextafter(edges, np.inf),
            middles,
            exact,
        ]
    return np.unique(raw[np.isfinite(raw) & (raw >= 0)])
