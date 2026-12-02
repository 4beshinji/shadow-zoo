"""Visible-input attribute estimators and target-specific scoring contracts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .contracts import AttributeTask, TableSchema
from .methods.aia.tabular.point import METHODS as METHODS
from .tabular import validate


def prepare_attribute_inputs(
    tables: dict[str, pd.DataFrame], schema: TableSchema, params: dict, attribute: AttributeTask
) -> dict:
    """Compatibility facade for the canonical tabular point method."""
    from .methods.aia.tabular.point import prepare_attribute_inputs as implementation

    return implementation(tables, schema, params, attribute)


def _mode(values: np.ndarray) -> object:
    # Type and repr provide a total deterministic order even for mixed scalar categories.
    """Compatibility facade for the canonical tabular point method."""
    from .methods.aia.tabular.point import _mode as implementation

    return implementation(values)


def validate_predictions(
    values: object, count: int, schema: TableSchema, task: AttributeTask
) -> None:
    array = np.asarray(values)
    if array.shape != (count,):
        raise ValueError("Attribute prediction shape differs from query")
    if task.target in schema.numeric and not np.issubdtype(array.dtype, np.number):
        raise ValueError("Numeric attribute predictions require numeric values")
    # Use the same scalar validity rules as dataset targets; query is never needed here.
    target_schema = TableSchema(
        (task.target,),
        (task.target,) if task.target in schema.numeric else (),
        (task.target,) if task.target in schema.categorical else (),
    )
    validate(pd.DataFrame({task.target: list(values)}), target_schema)


def predict_attribute_bank(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    task: AttributeTask,
    params: dict,
) -> tuple[dict, dict]:
    """Compatibility facade for the canonical tabular point method."""
    from .methods.aia.tabular.point import predict_attribute_bank as implementation

    return implementation(release, background, query, schema, task, params)


def attribute_metrics(prediction: object, truth: object, numeric: bool) -> dict:
    """Per-role point prediction metrics; empty subgroups have explicit support zero."""
    values, target = np.asarray(prediction), np.asarray(truth)
    if values.shape != target.shape or values.ndim != 1:
        raise ValueError("Attribute truth/prediction alignment differs")
    count = len(target)
    if numeric:
        error = values.astype(float) - target.astype(float)
        return {
            "support": count,
            "mae": float(np.abs(error).mean()) if count else None,
            "rmse": float(np.sqrt(np.mean(error**2))) if count else None,
        }
    correct = int(np.count_nonzero(values == target))
    return {
        "support": count,
        "correct": correct,
        "accuracy": correct / count if count else None,
        "error": (count - correct) / count if count else None,
    }


def predict_attribute_probability_v2(
    release: object, background: object, query: object, schema: object, task: object,
    *, params: dict, query_ids: list[str], expected: dict,
) -> tuple[dict, dict]:
    """Explicit v2 probability/point adapter; legacy bank/defaults are unchanged."""
    from .methods.aia.categorical import predict_attribute_probability_v2 as implementation

    return implementation(release, background, query, schema, task, params=params,
                          query_ids=query_ids, expected=expected)
