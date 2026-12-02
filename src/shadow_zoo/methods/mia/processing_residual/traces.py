"""Visible-only processing-trace MIA probes for the opened Golden comparison."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from shadow_zoo.methods.mia.distance_matching.panel import _distances
from shadow_zoo.methods.mia.processing_residual.prefecture import prefecture_mismatch_difference

NUMERIC_QI = ("age", "SBP", "TG", "HDL", "ALT")


NUMERIC_CLINICAL = ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG")


METHODS = (
    "qi_gap_excess",
    "qi_gap_advantage",
    "qi_pref_mismatch5",
    "qi_pref_mismatch10",
    "qi_rank_jump",
    "qi_rank_jump_reverse",
    "clinical_shell_ratio",
    "clinical_shell_ratio_reverse",
    "clinical_shell_width",
    "clinical_shell_width_reverse",
)


def _nearest(distance: np.ndarray, count: int) -> tuple[np.ndarray, np.ndarray]:
    if distance.ndim != 2 or distance.shape[1] < count:
        raise ValueError("Reference has too few rows")
    order = np.argsort(distance, axis=1, kind="stable")[:, :count]
    values = np.take_along_axis(distance, order, axis=1)
    return values, order


def predict_panel(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
) -> pd.DataFrame:
    """Rank visible QI-processing and clinical-neighborhood traces per panel."""
    if (
        len(release) < 10
        or len(background) < 10
        or not len(query)
        or query.record_id.duplicated().any()
    ):
        raise ValueError("Invalid visible MIA inputs")
    numeric_c = _distances(query, release, background, NUMERIC_QI, ())
    numeric_b = _distances(query, background, background, NUMERIC_QI, ())
    full_c = _distances(query, release, background, NUMERIC_QI, ("sex", "prefecture"))
    full_b = _distances(query, background, background, NUMERIC_QI, ("sex", "prefecture"))
    clinical_c = _distances(query, release, background, NUMERIC_CLINICAL, ())
    clinical_b = _distances(query, background, background, NUMERIC_CLINICAL, ())
    cn, ci = _nearest(numeric_c, 10)
    bn, bi = _nearest(numeric_b, 10)
    cf, _ = _nearest(full_c, 1)
    bf, _ = _nearest(full_b, 1)
    cc, _ = _nearest(clinical_c, 10)
    bc, _ = _nearest(clinical_b, 10)
    gap_c = cf[:, 0] - cn[:, 0]
    gap_b = bf[:, 0] - bn[:, 0]
    jump_c = np.take_along_axis(full_c, ci[:, :1], axis=1)[:, 0] - cf[:, 0]
    jump_b = np.take_along_axis(full_b, bi[:, :1], axis=1)[:, 0] - bf[:, 0]
    shell_ratio = np.log((cc[:, 9] + 0.01) / (cc[:, 0] + 0.01)) - np.log(
        (bc[:, 9] + 0.01) / (bc[:, 0] + 0.01)
    )
    shell_width = (cc[:, 9] - cc[:, 0]) - (bc[:, 9] - bc[:, 0])
    raw = {
        "qi_gap_excess": gap_c - gap_b,
        "qi_gap_advantage": bn[:, 0] - cn[:, 0] + gap_c - gap_b,
        **{
            f"qi_pref_mismatch{count}": prefecture_mismatch_difference(
                query.prefecture.to_numpy(),
                release.prefecture.to_numpy(),
                background.prefecture.to_numpy(),
                ci,
                bi,
                neighbors=count,
            )
            for count in (5, 10)
        },
        "qi_rank_jump": jump_c - jump_b,
        "qi_rank_jump_reverse": jump_b - jump_c,
        "clinical_shell_ratio": shell_ratio,
        "clinical_shell_ratio_reverse": -shell_ratio,
        "clinical_shell_width": shell_width,
        "clinical_shell_width_reverse": -shell_width,
    }
    if set(raw) != set(METHODS) or any(not np.isfinite(value).all() for value in raw.values()):
        raise ValueError("Invalid targeted MIA feature")
    result = {"record_id": query.record_id.to_numpy()}
    result.update({name: rankdata(raw[name]) / len(query) for name in METHODS})
    return pd.DataFrame(result)
