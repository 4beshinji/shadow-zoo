"""Clinical-survival role profile and visible-only preprocessing.

These role names describe the clinical profile, not an arbitrary tabular schema.
Use methods.api.ClinicalColumns to map another dataset explicitly to these roles.
Array kernels and the normal tabular bank accept independent schemas directly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

QI = ("age", "SBP", "TG", "HDL", "ALT", "sex", "prefecture")


COLUMNS = (
    "age",
    "sex",
    "prefecture",
    "BMI",
    "SBP",
    "TG",
    "HDL",
    "ALT",
    "smoking",
    "FPG",
    "time",
    "onset",
    "death",
)


CATEGORICAL = {"sex", "prefecture", "smoking", "onset", "death"}


BLOCKS = (
    ("age", "sex", "prefecture", "smoking"),
    ("BMI", "SBP", "TG", "HDL", "ALT", "FPG"),
    ("time", "onset", "death"),
)


def validate_visible(frame: pd.DataFrame, columns: tuple[str, ...], key: str | None = None) -> None:
    """Reject extra fields at the process boundary, before projecting features."""
    expected = set(columns) | ({key} if key else set())
    if set(frame.columns) != expected:
        raise ValueError("Prediction input allowlist violation")
    numeric = [column for column in columns if column not in CATEGORICAL]
    if (
        frame.empty
        or frame.isna().any().any()
        or not np.isfinite(frame[numeric].to_numpy(dtype=float)).all()
    ):
        raise ValueError("Empty or nonfinite prediction input")
    if key and frame[key].duplicated().any():
        raise ValueError("Duplicate prediction key")


def encode_reference(
    reference: pd.DataFrame, frames: list[pd.DataFrame], columns: tuple[str, ...]
) -> list[np.ndarray]:
    """Fit numeric SD and one-hot categories on reference only; retain an unknown bin."""
    parts: list[list[np.ndarray]] = [[] for _ in frames]
    for column in columns:
        if column in CATEGORICAL:
            levels = sorted(reference[column].unique())
            for frame, output in zip(frames, parts, strict=True):
                values = frame[column].to_numpy()
                output.append(
                    np.column_stack(
                        [*(values == level for level in levels), ~np.isin(values, levels)]
                    ).astype(float)
                )
        else:
            mean, scale = reference[column].mean(), reference[column].std(ddof=0)
            scale = scale if scale > 0 else 1.0
            for frame, output in zip(frames, parts, strict=True):
                output.append(((frame[column].to_numpy() - mean) / scale)[:, None])
    return [np.concatenate(output, axis=1) for output in parts]
