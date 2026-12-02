"""Chunked replay of unchanged legacy event kernels for the common benchmark."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict

import numpy as np

from shadow_zoo.methods.aia.event_survival.experts import (
    EventExpertConfig,
    bayes_window_actions,
    competing_risk_distribution,
    local_empirical_distribution,
)
from shadow_zoo.methods.common.aia_contracts import VisibleAIAEpisode, validate_visible_episode

LEGACY_EVENT_EXPERTS = {
    "aia_event_legacy_empirical_v1": local_empirical_distribution,
    "aia_event_legacy_competing_bins_v1": competing_risk_distribution,
}


def iter_legacy_event(
    name: str,
    episode: VisibleAIAEpisode,
    *,
    query_chunk: int = 16,
    config: EventExpertConfig = EventExpertConfig(),
) -> Iterator:
    """Keep legacy reference/tie order and decoder; bound only query buffers."""
    if name not in LEGACY_EVENT_EXPERTS or type(query_chunk) is not int or query_chunk < 1:
        raise ValueError("Invalid legacy event replay configuration")
    validate_visible_episode(episode)
    for first in range(0, len(episode.query), query_chunk):
        visible = VisibleAIAEpisode(
            episode.release,
            episode.background,
            episode.query.iloc[first : first + query_chunk].reset_index(drop=True),
        )
        batch = LEGACY_EVENT_EXPERTS[name](visible, config=config)
        yield (
            first,
            batch,
            bayes_window_actions(batch),
            {
                "expert_id": name,
                "source": "unchanged_aia_event_experts_kernel",
                "config": asdict(config),
                "query_chunk": query_chunk,
                "query_count": len(batch.query_ids),
                "first_query_position": first,
                "decoder": "unchanged_bayes_window_actions",
                "model_scope": "processed_visible_observed_times",
                "component_scope": "legacy_kernel_has_no_identified_clinical_cause_decomposition",
            },
        )


def predict_legacy_event(name: str, episode: VisibleAIAEpisode) -> np.ndarray:
    result = np.empty(len(episode.query))
    for first, batch, answers, _ in iter_legacy_event(name, episode):
        result[first : first + len(batch.query_ids)] = answers
    return result
