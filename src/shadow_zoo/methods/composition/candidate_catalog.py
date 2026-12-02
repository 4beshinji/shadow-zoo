"""Generate initial fixed-target answers from sealed, truth-free observations.

These settings probe distance, shell direction, partial-column preservation and
local observed-time windows. Local window mass is not the member/control attack
objective or an official score. All settings remain unselected candidates."""

from __future__ import annotations

from shadow_zoo.methods.common.observations import feature_spaces

MIA_TRANSFORMS = {
    "nearest1": ("c_d1", -1),
    "ratio1": ("log_ratio1", 1),
    "ratio8": ("log_ratio8", 1),
    "shell_inner": ("inner_outer_ratio", -1),
    "shell_outer": ("inner_outer_ratio", 1),
    "gap": ("c_d2_gap", 1),
}


AIA_TRANSFORMS = ("nearest_canonical", "mean8", "window8")


def candidate_catalog() -> list[dict]:
    """Describe source-qualified settings without counting them as new mechanisms."""
    rows = []
    for track in ("mia", "aia"):
        transforms = MIA_TRANSFORMS if track == "mia" else AIA_TRANSFORMS
        for space, columns in feature_spaces(track).items():
            for transform in transforms:
                rows.append(
                    {
                        "id": f"{track}:conditional_window_candidates:{space}:{transform}",
                        "track": track,
                        "space": space,
                        "transform": transform,
                        "columns": list(columns),
                        "identity_kind": "source_qualified_setting",
                        "implementation_module": "shadow_zoo.methods.composition.candidate_catalog",
                        "mechanism_hypothesis": (
                            "local_shell_direction"
                            if transform.startswith("shell_")
                            else "partial_column_preservation_local_time_window"
                            if track == "aia"
                            else "distance_density_or_neighbor_separation"
                        ),
                        "adoption_status": "not_selected",
                        "official_performance": None,
                        "related_assets": ["final_attack_mia_bank", "aia_native_window"],
                        "answer_domain": "rank_confidence_0_to_1"
                        if track == "mia"
                        else "nonnegative_time_with_explicit_zero_clip",
                        "tie_policy": "average_rank"
                        if track == "mia"
                        else "canonical_nearest_or_mean8_or_earliest_equal_mass_window",
                        "novel_mechanism_claim": False,
                    }
                )
    return rows
