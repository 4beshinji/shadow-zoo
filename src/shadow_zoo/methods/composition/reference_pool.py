"""Register inferred methods and evaluate portable attacks on public and Shadow panels."""

from __future__ import annotations

from typing import Any

ATTACKS = {
    "mia_reference_kde": {
        "track": "MIA",
        "mechanism": "reference KDE density ratio",
        "role": "reference; team18 shared-pool output agreement",
    },
    "mia_kde_four_levels": {
        "track": "MIA",
        "mechanism": "four quantiles of KDE confidence",
        "role": "alternative for discretized outputs; team20 has four levels",
    },
    "aia_reference_1nn": {
        "track": "AIA",
        "mechanism": "reference blocked 1NN, ties averaged",
        "role": "reference; saved A0 matches teams10/18",
    },
    "aia_nn_half_year": {
        "track": "AIA",
        "mechanism": "1NN time rounded to half years",
        "role": "quantized-output hypothesis control",
    },
    "aia_constant_ten": {
        "track": "AIA",
        "mechanism": "constant 10 years",
        "role": "censoring-dominated response control, suggested by team13",
    },
    "aia_constant_half": {
        "track": "AIA",
        "mechanism": "constant 0.5 years",
        "role": "early-time response control, suggested by team20",
    },
}


AIA_PARAMS = {
    "qi_continuous": ["age", "SBP", "TG", "HDL", "ALT"],
    "block_keys": ["sex", "region"],
    "k_nn_onset": 5,
}


def predict_pool_attacks(release, background, mia_query, aia_query) -> dict[str, Any]:
    """Regenerate every registered portable method from current C and legal observations."""
    from shadow_zoo.methods.backends import pool_predictions

    return pool_predictions(release, background, mia_query, aia_query)
