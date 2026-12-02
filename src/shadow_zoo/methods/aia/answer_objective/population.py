"""Visible-input mechanisms for the capability-gap follow-through experiment.

These are Zoo adapters. Paper identities and solver parity are audited separately."""

from __future__ import annotations

import numpy as np

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS


def expected_score(sums: np.ndarray, counts: np.ndarray, z: float = 1.64) -> np.ndarray:
    """Plug-in group objective: common-member/control, rare-member/control.

    Counts are expected group sizes, not actual hidden query membership. This
    optimizes a model-based surrogate of the official population objective.
    """
    p = np.clip(sums / np.maximum(counts, 1e-9), 0, 1)
    pm = (sums[..., 0] + sums[..., 2]) / max(counts[0] + counts[2], 1e-9)
    pc = (sums[..., 1] + sums[..., 3]) / max(counts[1] + counts[3], 1e-9)
    full = np.clip((pm - pc) / np.maximum(1 - pc, 1e-9), 0, 1)
    se = np.sqrt(
        p[..., 2] * (1 - p[..., 2]) / max(counts[2], 1e-9)
        + p[..., 3] * (1 - p[..., 3]) / max(counts[3], 1e-9)
    )
    rare = np.clip((p[..., 2] - p[..., 3] - z * se) / np.maximum(1 - p[..., 3], 1e-9), 0, 1)
    return np.maximum(full, rare)


def population_actions(probability: np.ndarray, group: np.ndarray) -> tuple[np.ndarray, dict]:
    """Coordinate ascent from each rowwise policy, using visible predicted groups."""
    if (
        probability.shape != (len(group), 4, len(ACTIONS))
        or group.shape != (len(group), 4)
        or not np.isfinite(probability).all()
        or not np.isfinite(group).all()
        or (probability < 0).any()
        or (probability > 1).any()
        or (group < 0).any()
        or not np.allclose(group.sum(axis=1), 1)
    ):
        raise ValueError("Invalid action/group probabilities")
    contribution = probability * group[:, :, None]
    counts = group.sum(axis=0)
    pm, pc = probability[:, [0, 2]].mean(axis=1), probability[:, [1, 3]].mean(axis=1)
    starts = [np.argmax(pm - pc, axis=1), np.argmax((pm - pc) / np.maximum(1 - pc, 0.05), axis=1)]
    best, best_score, initial_scores = None, -1.0, []
    for selected in starts:
        totals = contribution[np.arange(len(group)), :, selected].sum(axis=0)
        initial_scores.append(float(expected_score(totals, counts)))
        for _ in range(3):
            changed = False
            for row in range(len(group)):
                candidates = totals - contribution[row, :, selected[row]] + contribution[row].T
                scores = expected_score(candidates, counts)
                action = int(scores.argmax())
                if scores[action] > expected_score(totals, counts) + 1e-12:
                    totals = candidates[action]
                    selected[row] = action
                    changed = True
            if not changed:
                break
        value = float(expected_score(totals, counts))
        if value > best_score:
            best, best_score = selected.copy(), value
    return ACTIONS[best], {
        "initial_objectives": initial_scores,
        "objective": best_score,
        "expected_group_counts": counts.tolist(),
    }
