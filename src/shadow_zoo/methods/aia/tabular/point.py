"""Canonical Zoo-original background-constant and k-neighbor point bank.

Original implementation: shadow_zoo.attribute, before L01-W02 relocation.
The background-only SD/one-hot encoding and deterministic ties are part of this
specific estimator contract, not a claim to reproduce an unrelated paper.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from ....contracts import AttributeTask, TableSchema
from ....input_contracts import MethodInputContract, check_contracts, validate_table
from ....preprocessing import fitted

METHODS = ("background_constant", "background_knn", "release_knn")

def prepare_attribute_inputs(
    tables: dict[str, pd.DataFrame], schema: TableSchema, params: dict, attribute: AttributeTask
) -> dict:
    if (
        set(params) not in ({"methods", "neighbors"}, {"methods", "neighbors", "preprocessing"})
        or not isinstance(params["methods"], list) or not params["methods"]
        or any(not isinstance(m, str) or m not in METHODS for m in params["methods"])
        or len(set(params["methods"])) != len(params["methods"])
        or type(params["neighbors"]) is not int or params["neighbors"] < 1
    ):
        raise ValueError("Invalid attribute methods or neighbor count")
    query_schema = attribute.query_schema(schema)
    for role, frame in tables.items():
        validate_table(
            frame, query_schema if role == "query" else schema,
            method="/".join(params["methods"]), role=role,
        )
    k = params["neighbors"]
    for method in params["methods"]:
        role = "release" if method == "release_knn" else "background"
        if method.endswith("knn") and role in tables and len(tables[role]) < k:
            from ....input_contracts import InputContractError

            raise InputContractError(
                method, role, "Attribute neighbor count exceeds reference rows",
                rows=len(tables[role]), neighbors=k,
            )
    contracts = [
        MethodInputContract(
            method,
            minimum_rows=(("release" if method == "release_knn" else "background",
                           k if method.endswith("knn") else 1),),
        )
        for method in params["methods"]
    ]
    declarations = check_contracts(contracts, tables, schema)
    saved = params.get("preprocessing", {})
    if set(saved) - {"known_columns"}:
        raise ValueError("Unexpected attribute preprocessing state")
    state = fitted(
        tables["background"], schema, attribute.known_columns, saved.get("known_columns")
    )
    return {"contracts": declarations, "preprocessing": {"known_columns": state.as_dict()}}

def _mode(values: np.ndarray) -> object:
    # Type and repr provide a total deterministic order even for mixed scalar categories.
    levels = sorted(set(values.tolist()), key=lambda v: (type(v).__name__, repr(v)))
    return max(levels, key=lambda v: int(np.count_nonzero(values == v)))

def predict_attribute_bank(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    task: AttributeTask,
    params: dict,
) -> tuple[dict, dict]:
    """Point predictions from declared visible tables; no target query truth argument."""
    if set(params) not in ({"methods", "neighbors"}, {"methods", "neighbors", "preprocessing"}):
        raise ValueError("Attribute bank parameters differ")
    methods, k = params["methods"], params["neighbors"]
    if (
        not isinstance(methods, list)
        or not methods
        or any(not isinstance(m, str) or m not in METHODS for m in methods)
        or len(set(methods)) != len(methods)
        or type(k) is not int
        or k < 1
    ):
        raise ValueError("Invalid attribute methods or neighbor count")
    prepared = prepare_attribute_inputs(
        {"release": release, "background": background, "query": query}, schema, params, task
    )
    state = fitted(
        background, schema, task.known_columns, prepared["preprocessing"]["known_columns"]
    )
    encoded_release, encoded_background, encoded_query = [
        state.transform(f) for f in (release, background, query)
    ]
    numeric = task.target in schema.numeric
    aggregate = np.mean if numeric else _mode
    predictions, used_neighbors = {}, {}
    for method in methods:
        reference = release if method == "release_knn" else background
        values = reference[task.target].to_numpy()
        if method == "background_constant":
            predictions[method] = np.repeat(aggregate(values), len(query))
            continue
        if len(reference) < k:
            raise ValueError("Attribute neighbor count exceeds reference rows")
        encoded = encoded_release if method == "release_knn" else encoded_background
        # Canonicalize donors so equal distances do not depend on input row order.
        order = sorted(
            range(len(reference)),
            key=lambda i: (*encoded[i].tolist(), type(values[i]).__name__, repr(values[i])),
        )
        encoded, values = encoded[order], values[order]
        result = []
        for start in range(0, len(query), 128):
            distances = cdist(encoded_query[start : start + 128], encoded, "sqeuclidean")
            neighbors = np.argsort(distances, axis=1, kind="stable")[:, :k]
            result.extend(aggregate(values[indices]) for indices in neighbors)
        predictions[method] = np.asarray(result, dtype=float if numeric else object)
        used_neighbors[method] = k
    return predictions, {
        "known_columns": list(task.known_columns),
        "target": task.target,
        "query_target_visible": False,
        "encoding": "background_only_SD_onehot_unknown_bin",
        "neighbors": used_neighbors,
        "distance_ties": "canonical_encoded_donor_then_target_type_repr",
        "category_ties": "frequency_then_target_type_repr",
        "fit_scope": "visible_reference_only_no_query_truth",
        "input_contracts": prepared["contracts"],
        "preprocessing": prepared["preprocessing"],
    }
