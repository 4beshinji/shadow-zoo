"""Zoo-original binary membership label input contract, before normalization.

Validity of a label does not grant permission to read or use evaluator truth.
Callers retain their separate fit/selection role and provenance checks.
"""

from __future__ import annotations

import math
from numbers import Real

import numpy as np


def binary_label_values(labels: object, *, row_count: int) -> np.ndarray:
    """Return detached original values after exact shape/type/value validation.

    Numeric zero and one are accepted, including exact floating values. Native
    and NumPy booleans, strings, complex and nonfinite values are rejected.
    The caller checks the class support required by its learning objective,
    then converts these validated values to integer labels.
    """
    if isinstance(row_count, bool) or not isinstance(row_count, int) or row_count < 1:
        raise ValueError("Positive training row count required")
    try:
        values = np.asarray(labels, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError("Invalid permitted training examples: binary labels") from error
    if values.shape != (row_count,):
        raise ValueError("Invalid permitted training examples: binary label shape or row count")
    for value in values:
        if (
            isinstance(value, (bool, np.bool_))
            or not isinstance(value, Real)
            or value not in (0, 1)
            or not math.isfinite(value)
        ):
            raise ValueError("Invalid permitted training examples: binary label value")
    return values.copy()
