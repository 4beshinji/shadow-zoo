"""Value-only public-release graph and reusable, uncapacitated donor weights.

Equal tuples are shared evidence, not confirmed shared people. Kernel weights
describe geometric assignments with explicit background and unmatched mass;
they are neither membership probabilities nor calibrated time posteriors."""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.observations import canonical_rows, nearest_observations
from shadow_zoo.methods.common.tabular import COLUMNS, QI, validate_visible

BLOCKS = {
    "full": COLUMNS,
    "qi": QI,
    "clinical": ("BMI", "SBP", "TG", "HDL", "ALT", "FPG"),
    "outcome": ("time", "onset", "death"),
}


BANDWIDTHS = {"025": 0.25, "100": 1.0}


SETTINGS = (
    "own_nearest",
    "own_window8",
    "pooled_nearest",
    "pooled_window025",
    "pooled_window100",
    "nonbackground_nearest",
    "nonbackground_window025",
)


def _tuples(frame: pd.DataFrame, columns: tuple[str, ...]) -> list[tuple]:
    return list(frame.loc[:, columns].itertuples(index=False, name=None))


def tournament_donor_candidates(
    query: pd.DataFrame,
    target: int,
    releases: dict[int, pd.DataFrame],
    background: pd.DataFrame,
) -> tuple[dict[str, np.ndarray], dict]:
    """Use cross-C evidence as processing/donor evidence under nonshared AIA roles.

    Candidate times come from the target C. Other releases identify repeated
    value donors; they never supply an asserted same-person query outcome.
    """
    validate_visible(query, QI, "challenge_row_id")
    validate_visible(background, COLUMNS, "record_id")
    if target not in releases:
        raise ValueError("Target release absent")
    for release in releases.values():
        validate_visible(release, COLUMNS)
    own = canonical_rows(releases[target].drop_duplicates(list(COLUMNS)))
    background_values = set(_tuples(background, COLUMNS))
    other_values = set().union(
        *(set(_tuples(c, COLUMNS)) for k, c in releases.items() if k != target)
    )
    keys = _tuples(own, COLUMNS)
    in_background = np.array([key in background_values for key in keys])
    in_other = np.array([key in other_values for key in keys])
    distances, index = nearest_observations(query, own, background, QI, neighbors=min(8, len(own)))
    times = own.time.to_numpy(float)[index]
    baseline = times[:, 0]
    mass = np.exp(-(distances**2) / np.maximum(distances[:, -1:], 1e-9) ** 2)
    answers = {"target_window": weighted_window(times, mass, baseline)}
    for label, flags in (("background", in_background), ("repeated_donor", in_other)):
        downweighted = mass * np.where(flags[index], 0.1, 1)
        answers[label + "_downweighted"] = weighted_window(times, downweighted, baseline)
    return answers, {
        "target": target,
        "unique_target_tuples": len(own),
        "background_value_donors": int(in_background.sum()),
        "cross_C_value_donors": int(in_other.sum()),
        "edge_roles": [
            "target_processed_value",
            "background_value_donor",
            "cross_C_processing_or_distribution_evidence",
        ],
        "query_source_person_cross_C_edges": 0,
        "query_member_source": "target_nonshared_block",
        "query_control_source": "outside_every_B_and_background",
        "donor_duplicate_weight": "one_per_unique_full_tuple",
        "repeated_C_count_used_as_independent_evidence": False,
        "time_source": "target_C_only",
        "downweight_is_processing_hypothesis": True,
        "official_score": None,
    }


def release_inventory(
    releases: dict[int, pd.DataFrame], background: pd.DataFrame
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, dict]:
    """Canonicalize complete tuples and retain every source with a bit mask.

    Each source bit follows sorted release IDs, not team-number bit positions.
    Multiple copies within/across C contribute one donor. Source row order and
    background record IDs never contribute to matching or prediction.
    """
    if not releases or len(releases) > 63 or any(type(t) is not int for t in releases):
        raise ValueError("Invalid release roster")
    validate_visible(background, COLUMNS, "record_id")
    for frame in releases.values():
        validate_visible(frame, COLUMNS)
    sources = sorted(releases)
    pool = canonical_rows(
        pd.concat([releases[t] for t in sources], ignore_index=True).drop_duplicates(list(COLUMNS))
    )
    keys = _tuples(pool, COLUMNS)
    lookup = {row: i for i, row in enumerate(keys)}
    masks = np.zeros(len(pool), dtype=np.uint64)
    for bit, target in enumerate(sources):
        positions = [lookup[row] for row in _tuples(releases[target], COLUMNS)]
        masks[positions] |= np.uint64(1 << bit)
    background_sets = {name: set(_tuples(background, columns)) for name, columns in BLOCKS.items()}
    flags = np.array([row in background_sets["full"] for row in keys], dtype=bool)
    sets = {
        t: {name: set(_tuples(releases[t], columns)) for name, columns in BLOCKS.items()}
        for t in sources
    }
    edges = []
    for left, right in combinations(sources, 2):
        counts = {}
        for name in BLOCKS:
            shared = sets[left][name] & sets[right][name]
            counts[name] = {
                "unique_shared_tuples": len(shared),
                "also_in_background": len(shared & background_sets[name]),
            }
        edges.append(
            {
                "left": left,
                "right": right,
                "matches": counts,
                "interpretation": "shared_public_values_only",
                "source_person_sharing_confirmed": False,
            }
        )
    graph = {
        "source_order": sources,
        "source_rows": {str(t): len(releases[t]) for t in sources},
        "unique_full_donors": len(pool),
        "collapsed_full_copies": sum(map(len, releases.values())) - len(pool),
        "shared_full_donors": int(sum(int(mask).bit_count() > 1 for mask in masks)),
        "full_background_donors": int(flags.sum()),
        "edges": edges,
        "edge_meaning": "value_overlap; source_people_and_background_donors_unresolved",
        "outcome_overlap_role": "diagnostic; common_censor_values_can_repeat",
        "duplicate_evidence_policy": "one_weight_per_unique_full_tuple",
        "truth_used": False,
    }
    return pool, masks, flags, graph


def soft_assignment(
    distances: np.ndarray, background_distance: np.ndarray, bandwidth: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Normalize affinities with one background option and one unmatched option.

    The unmatched affinity is fixed at one, the background option uses its
    nearest QI distance. Donors have unlimited reuse across query rows. Missing
    donor slots are represented by +Inf and have exactly zero weight.
    """
    d, b = np.asarray(distances, float), np.asarray(background_distance, float)
    if (
        d.ndim != 2
        or min(d.shape) < 1
        or b.shape != (len(d),)
        or np.isnan(d).any()
        or (d < 0).any()
        or not np.isfinite(b).all()
        or (b < 0).any()
        or not np.isfinite(bandwidth)
        or bandwidth <= 0
    ):
        raise ValueError("Invalid soft assignment inputs")
    affinity = np.exp(-0.5 * (d / bandwidth) ** 2)
    bg = np.exp(-0.5 * (b / bandwidth) ** 2)
    total = affinity.sum(axis=1) + bg + 1
    return affinity / total[:, None], bg / total, 1 / total


def weighted_window(times: np.ndarray, mass: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    """Maximize an empirical closed ±0.5 window with explicit all-zero fallback."""
    times, mass, fallback = (np.asarray(a, float) for a in (times, mass, fallback))
    if (
        times.ndim != 2
        or times.shape != mass.shape
        or min(times.shape) < 1
        or fallback.shape != (len(times),)
        or not np.isfinite(times).all()
        or not np.isfinite(mass).all()
        or (mass < 0).any()
        or not np.isfinite(fallback).all()
        or (fallback < 0).any()
    ):
        raise ValueError("Invalid weighted window inputs")
    answers = fallback.copy()
    for row, (values, weights) in enumerate(zip(times, mass, strict=True)):
        active = weights > 0
        if not active.any():
            continue
        values, weights = values[active], weights[active]
        endpoints = np.concatenate((values, values - 0.5, values + 0.5))
        candidates = np.unique(
            np.maximum(
                0,
                np.concatenate(
                    (endpoints, np.nextafter(endpoints, -np.inf), np.nextafter(endpoints, np.inf))
                ),
            )
        )
        hits = np.abs(values[None, :] - candidates[:, None]) <= 0.5
        answers[row] = candidates[(hits @ weights).argmax()]
    return answers


def predict_cross_release(
    query: pd.DataFrame,
    target: int,
    pool: pd.DataFrame,
    source_masks: np.ndarray,
    background_flags: np.ndarray,
    source_order: list[int],
    background: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, np.ndarray], dict]:
    """Generate source-scoped and pooled AIA candidates from QI only.

    Pooled inference permits donor reuse and unmatched/background mass. Its
    use of another C's times is an explicit shared-source hypothesis. Excluding
    background matches is a sensitivity setting, not a proof of membership.
    """
    validate_visible(query, QI, "challenge_row_id")
    validate_visible(pool, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    source_masks, background_flags = np.asarray(source_masks), np.asarray(background_flags)
    if (
        source_order != sorted(set(source_order))
        or target not in source_order
        or source_masks.shape != (len(pool),)
        or source_masks.dtype != np.uint64
        or background_flags.shape != (len(pool),)
        or background_flags.dtype != bool
        or not np.array_equal(canonical_rows(pool).to_numpy(), pool.to_numpy())
    ):
        raise ValueError("Invalid canonical donor inventory")
    own_positions = np.flatnonzero(source_masks & np.uint64(1 << source_order.index(target)))
    if len(own_positions) < 2 or len(background) < 2:
        raise ValueError("Insufficient source donors")
    own = pool.iloc[own_positions]
    own_d, own_i = nearest_observations(query, own, background, QI, neighbors=min(8, len(own)))
    bg_d, bg_i = nearest_observations(query, background, background, QI, neighbors=2)
    own_times = own.time.to_numpy(float)[own_i]
    baseline = np.maximum(0, own_times[:, 0])
    arrays = {
        "own_indices": own_positions[own_i],
        "own_distances": own_d,
        "background_indices": bg_i,
        "background_distances": bg_d,
    }
    answers = {
        "own_nearest": baseline,
        "own_window8": weighted_window(own_times, np.ones_like(own_times), baseline),
    }
    diagnostics = {
        "assignment_kind": "geometric_kernel; not_membership_or_time_posterior",
        "capacity": "unlimited_donor_reuse",
        "unmatched_affinity": 1.0,
        "background_affinity": "nearest_QI_kernel",
        "dependence": "unique_full_tuple_collapsed_across_all_releases",
        "cross_release_time_assumption": "shared_source_person_or_similar_processed_donor",
        "score": None,
        "official_score": None,
        "truth_used": False,
        "assignment_sensitivity": {},
    }
    for name, positions in (
        ("pooled", np.arange(len(pool))),
        ("nonbackground", np.flatnonzero(~background_flags)),
    ):
        # Pad an empty or singleton sensitivity pool; padding carries zero mass.
        if len(positions) >= 2:
            d, local = nearest_observations(
                query, pool.iloc[positions], background, QI, neighbors=min(32, len(positions))
            )
            indices = positions[local]
            times = pool.time.to_numpy(float)[indices]
        else:
            indices = np.zeros((len(query), 1), dtype=int)
            d = np.full((len(query), 1), np.inf)
            times = np.zeros_like(d)
            if len(positions) == 1:
                # The existing distance kernel needs >=2 donors; duplicate only
                # for computing the distance, then retain a single donor weight.
                donor = pool.iloc[positions]
                d, _ = nearest_observations(
                    query, pd.concat([donor, donor]), background, QI, neighbors=2
                )
                d = d[:, :1]
                indices[:] = positions[0]
                times[:] = donor.time.iloc[0]
        arrays[f"{name}_indices"], arrays[f"{name}_distances"] = indices, d
        nearest = np.maximum(0, times[:, 0]) if len(positions) else baseline
        answers[f"{name}_nearest"] = nearest
        for suffix, bandwidth in BANDWIDTHS.items():
            if name == "nonbackground" and suffix != "025":
                continue
            mass, bg_mass, unmatched = soft_assignment(d, bg_d[:, 0], bandwidth)
            arrays[f"{name}_mass{suffix}"] = mass
            arrays[f"{name}_background_mass{suffix}"] = bg_mass
            arrays[f"{name}_unmatched_mass{suffix}"] = unmatched
            answers[f"{name}_window{suffix}"] = weighted_window(times, mass, baseline)
            diagnostics["assignment_sensitivity"][f"{name}{suffix}"] = {
                "bandwidth": bandwidth,
                "eligible_unique_donors": len(positions),
                "mean_donor_mass": float(mass.sum(axis=1).mean()),
                "mean_background_mass": float(bg_mass.mean()),
                "mean_unmatched_mass": float(unmatched.mean()),
                "zero_donor_mass_fallback_rows": int((mass.sum(axis=1) == 0).sum()),
            }
    frame = pd.DataFrame(
        {
            "challenge_row_id": query.challenge_row_id.to_numpy(),
            **{f"aia:golden_attack_cross_release:{s}": answers[s] for s in SETTINGS},
        }
    )
    diagnostics["rows"] = len(frame)
    diagnostics["changes_from_own_nearest"] = {
        s: int((answers[s] != baseline).sum()) for s in SETTINGS
    }
    diagnostics["local_saved_window_mass_is_attack_score"] = False
    return frame, arrays, diagnostics
