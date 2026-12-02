"""Explore membership-selective answers and hard-negative MIA on frozen episodes.

Original Cup adapters, not reproductions of participant algorithms or papers.
Public targets are retrospective development evidence. Synthetic worlds use PV15."""

from __future__ import annotations

import numpy as np
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.tabular import COLUMNS, QI, encode_reference, validate_visible

ACTIONS = np.arange(0, 11.01, 0.5)


def choose_actions(member: np.ndarray, control: np.ndarray, mode: str) -> np.ndarray:
    """Select a visible-model action; probabilities are surrogates, not official score."""
    if member.shape != control.shape or member.ndim != 2 or member.shape[1] != len(ACTIONS):
        raise ValueError("Action probability shape mismatch")
    if not np.isfinite(member).all() or not np.isfinite(control).all():
        raise ValueError("Nonfinite action probabilities")
    if ((member < 0) | (member > 1) | (control < 0) | (control > 1)).any():
        raise ValueError("Action probabilities outside [0,1]")
    if mode == "difference":
        reward = member - control
    elif mode == "ratio":
        reward = (member - control) / np.maximum(1 - control, 0.05)
    elif mode == "control_cost2":
        reward = member - 2 * control
    else:
        raise ValueError("Unknown action objective")
    return ACTIONS[reward.argmax(axis=1)]


def local_window_mass(release, background, query, neighbors: int = 32):
    """Kernel-weighted outcome windows using QI only; ties have canonical row order."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(query, QI, "challenge_row_id")
    result = []
    for frame in (release, background.loc[:, COLUMNS]):
        frame = frame.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)
        q, x = encode_reference(background, [query, frame], QI)
        d = cdist(q, x)
        indices = np.argsort(d, axis=1, kind="stable")[:, : min(neighbors, len(frame))]
        nearest = np.take_along_axis(d, indices, axis=1)
        scale = np.maximum(nearest[:, -1:], 1e-8)
        weights = np.exp(-0.5 * (nearest / scale) ** 2)
        weights /= weights.sum(axis=1, keepdims=True)
        times = frame.time.to_numpy()[indices]
        hits = abs(times[:, :, None] - ACTIONS) <= 0.5
        result.append(np.einsum("nk,nka->na", weights, hits).clip(0, 1))
    return result
