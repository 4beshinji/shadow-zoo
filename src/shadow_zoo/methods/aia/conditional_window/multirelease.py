"""A7-M multi-release: mass-conserving mixture across auxiliary releases.

Sources must be aligned to a common partition before mixing. Duplicate releases
are recognized by their canonical content hash and add no evidence. The linear
mixture is not a Bayesian posterior over independent observations."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from shadow_zoo.methods.aia.conditional_window.distribution import (
    TimeDistributionBatch,
    validate_time_distribution,
)


def mix_release_mass(mass, source_weight) -> np.ndarray:
    """Weighted mixture of aligned source masses; zero-weight sources are dropped."""
    p = np.asarray(mass, dtype=float)  # (sources, queries, cells)
    w = np.asarray(source_weight, dtype=float)  # (sources, queries)
    if p.ndim != 3 or w.shape != p.shape[:2] or min(p.shape) == 0:
        raise ValueError("Invalid mixture shape")
    if not np.isfinite(p).all() or not np.isfinite(w).all():
        raise ValueError("Nonfinite mixture input")
    if (p < 0).any() or (w < 0).any():
        raise ValueError("Negative mass/weight")
    if not np.allclose(p.sum(axis=2), 1.0, rtol=0, atol=1e-12):
        raise ValueError("Source mass must sum to one")
    denom = w.sum(axis=0)
    if (denom <= 0).any():
        raise ValueError("No usable source; caller must select target fallback")
    normalized = w / denom[None, :]
    return np.sum(normalized[:, :, None] * p, axis=0)


def duplicate_source_groups(hashes: list[str]) -> list[set[int]]:
    """Group source indices that share the same canonical content hash."""
    seen: dict[str, list[int]] = {}
    for index, digest in enumerate(hashes):
        seen.setdefault(digest, []).append(index)
    return [set(indices) for indices in seen.values() if len(indices) > 1]


def mix_unique_release_mass(mass, source_weight, source_hashes: Sequence[str]) -> np.ndarray:
    """Deduplicate exact C copies before a source-weighted mixture."""
    p = np.asarray(mass, dtype=float)
    w = np.asarray(source_weight, dtype=float)
    if (
        p.ndim != 3
        or w.shape != p.shape[:2]
        or len(source_hashes) != p.shape[0]
        or any(not isinstance(digest, str) or not digest for digest in source_hashes)
    ):
        raise ValueError("Invalid unique-source mixture input")
    groups: dict[str, list[int]] = {}
    for index, digest in enumerate(source_hashes):
        groups.setdefault(digest, []).append(index)
    unique_mass, unique_weight = [], []
    for digest in sorted(groups):
        indices = groups[digest]
        first = indices[0]
        if any(
            not np.array_equal(p[first], p[index]) or not np.array_equal(w[first], w[index])
            for index in indices[1:]
        ):
            raise ValueError("Exact release copies disagree on mass or source weight")
        unique_mass.append(p[first])
        unique_weight.append(w[first])
    return mix_release_mass(np.stack(unique_mass), np.stack(unique_weight))


def align_atom_mass(atom_times: np.ndarray, atom_mass: np.ndarray, target_atoms) -> np.ndarray:
    """Map source atom mass only to exactly matching target times."""
    source_times = np.asarray(atom_times, dtype=float)
    mass = np.asarray(atom_mass, dtype=float)
    target = np.asarray(target_atoms, dtype=float)
    if (
        source_times.ndim != 1
        or not np.isfinite(source_times).all()
        or (source_times < 0).any()
        or len(source_times) != len(set(source_times))
    ):
        raise ValueError("Source atoms must be unique")
    if (
        target.ndim != 1
        or not np.isfinite(target).all()
        or (target < 0).any()
        or len(target) != len(set(target))
    ):
        raise ValueError("Target atoms must be unique")
    if mass.ndim != 2 or mass.shape[1] != len(source_times):
        raise ValueError("Atom mass shape mismatch")
    if not np.isfinite(mass).all() or (mass < 0).any():
        raise ValueError("Invalid atom mass")
    by_time = {time: index for index, time in enumerate(target)}
    if any(time not in by_time for time in source_times):
        raise ValueError("Target partition omits an exact source atom")
    aligned = np.zeros((len(mass), len(target)))
    for index, time in enumerate(source_times):
        aligned[:, by_time[time]] += mass[:, index]
    if not np.allclose(aligned.sum(axis=1), mass.sum(axis=1), rtol=0, atol=1e-12):
        raise ValueError("Mass conservation violated")
    return aligned


def common_partition(
    sources: Sequence[TimeDistributionBatch],
) -> tuple[tuple[str, ...], np.ndarray, np.ndarray]:
    """Union bin edges and exact atoms for a target-scoped source roster."""
    if not sources:
        raise ValueError("No time distributions")
    query_ids = tuple(sorted(sources[0].query_ids))
    for source in sources:
        validate_time_distribution(source)
        if set(source.query_ids) != set(query_ids):
            raise ValueError("Source query IDs differ")
    edges = sorted({float(edge) for source in sources for edge in source.bin_edges})
    atoms = sorted({float(time) for source in sources for time in source.atom_times})
    return query_ids, np.asarray(edges, dtype=float), np.asarray(atoms, dtype=float)


def align_distribution(
    source: TimeDistributionBatch,
    query_ids: Sequence[str],
    bin_edges: np.ndarray,
    atom_times: np.ndarray,
) -> TimeDistributionBatch:
    """Split uniform-bin mass by overlap; keep atoms at their exact times."""
    validate_time_distribution(source)
    ids = tuple(query_ids)
    if len(ids) != len(set(ids)) or set(ids) != set(source.query_ids):
        raise ValueError("Source query IDs differ")
    edges = np.asarray(bin_edges, dtype=float)
    atoms = np.asarray(atom_times, dtype=float)
    if (
        edges.ndim != 1
        or (len(edges) == 1)
        or not np.isfinite(edges).all()
        or (edges < 0).any()
        or (len(edges) > 1 and np.any(np.diff(edges) <= 0))
    ):
        raise ValueError("Invalid common bin edges")
    if source.bin_mass.shape[1] and not set(source.bin_edges).issubset(set(edges)):
        raise ValueError("Common partition omits a source bin edge")
    order = [source.query_ids.index(query_id) for query_id in ids]
    bins = np.zeros((len(ids), max(0, len(edges) - 1)), dtype=float)
    for index, (left, right) in enumerate(zip(source.bin_edges[:-1], source.bin_edges[1:])):
        overlap = np.clip(np.minimum(edges[1:], right) - np.maximum(edges[:-1], left), 0, None)
        bins += source.bin_mass[order, index, None] * overlap[None, :] / (right - left)
    aligned = TimeDistributionBatch(
        ids,
        edges,
        bins,
        atoms,
        align_atom_mass(source.atom_times, source.atom_mass[order], atoms),
        source.component_mass,
    )
    validate_time_distribution(aligned)
    return aligned
