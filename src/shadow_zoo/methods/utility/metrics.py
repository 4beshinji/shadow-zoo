"""Thin utility view of the canonical shared prediction/metric calculation body."""

from ..common.prediction_metrics import (
    CLASS_IDS,
    METRIC_DEFINITIONS,
    POINT_IDS,
    STATISTIC_IDS,
    classification_metrics,
    point_metrics,
    read_prediction_descriptor,
    statistic_metric,
)

__all__ = [
    "CLASS_IDS", "METRIC_DEFINITIONS", "POINT_IDS", "STATISTIC_IDS",
    "classification_metrics", "point_metrics",
    "read_prediction_descriptor", "statistic_metric",
]
