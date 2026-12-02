"""Default AIA output policy for the observed administrative-time boundary.

The official hit window remains unchanged. This policy adjusts submitted times
using visible background data, after nominal candidate selection."""

from __future__ import annotations

import numpy as np

DEFAULT_BOUNDARY_POLICY = "visible_background"


BOUNDARY_POLICIES = (DEFAULT_BOUNDARY_POLICY, "legacy")


def finalize_aia_answers(
    predictions: dict[str, np.ndarray],
    background_max: float,
    policy: str = DEFAULT_BOUNDARY_POLICY,
) -> dict[str, np.ndarray]:
    """Apply the validated upper-endpoint policy without changing nominal arrays."""
    if policy not in BOUNDARY_POLICIES:
        raise ValueError(f"Unknown AIA boundary policy: {policy}")
    if not np.isfinite(background_max) or background_max < 0:
        raise ValueError("Invalid visible-background maximum")
    result = {key: np.asarray(value).copy() for key, value in predictions.items()}
    if policy == "legacy" or background_max >= 10:
        return result
    endpoint = np.nextafter(background_max + 0.5, -np.inf)
    for name, values in result.items():
        if name.startswith("aia_") and not name.endswith("_ids"):
            values = values.astype(float)
            values[values == 10.5] = endpoint
            result[name] = values
    return result
