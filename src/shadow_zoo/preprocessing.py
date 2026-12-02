"""Serializable background-fitted scales and category dictionaries with custody."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .contracts import TableSchema
from .input_contracts import InputContractError, validate_table


def _digest(value: dict | list) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def reference_hash(frame: pd.DataFrame, schema: TableSchema) -> str:
    return _digest(frame.loc[:, schema.columns].to_dict("records"))


@dataclass(frozen=True)
class TabularPreprocessor:
    """One-hot/unknown-bin encoding; state contains no individual reference rows."""

    state: dict

    @classmethod
    def fit(
        cls,
        reference: pd.DataFrame,
        schema: TableSchema,
        columns: tuple[str, ...],
        *,
        fit_role: str = "background",
        allowed_fit_roles: tuple[str, ...] = ("background",),
    ) -> TabularPreprocessor:
        if (
            not allowed_fit_roles
            or set(allowed_fit_roles) - {"background", "member", "fit"}
            or fit_role not in allowed_fit_roles
        ):
            raise InputContractError("preprocessing", fit_role, "fit role is not permitted")
        columns = tuple(columns)
        if not columns or len(set(columns)) != len(columns) or set(columns) - set(schema.columns):
            raise InputContractError("preprocessing", fit_role, "invalid feature columns")
        validate_table(reference, schema, method="preprocessing", role=fit_role)
        parameters = {}
        for column in columns:
            if column in schema.categorical:
                levels = sorted(reference[column].unique())
                parameters[column] = {
                    "kind": "categorical",
                    "levels": [v.item() if isinstance(v, np.generic) else v for v in levels],
                    "unknown": "separate_bin",
                }
            else:
                mean, scale = reference[column].mean(), reference[column].std(ddof=0)
                parameters[column] = {
                    "kind": "numeric",
                    "mean": float(mean),
                    "scale": float(scale) if scale > 0 else 1.0,
                }
        return cls(
            {
                "schema_version": "tabular-preprocessor-v1",
                "schema": schema.as_dict(),
                "columns": list(columns),
                "fit_role": fit_role,
                "allowed_fit_roles": list(allowed_fit_roles),
                "reference_sha256": reference_hash(reference, schema),
                "reference_rows": len(reference),
                "parameters": parameters,
            }
        )

    def as_dict(self) -> dict:
        # JSON roundtrip provides independent, portable state and finite-value checks.
        value = json.loads(json.dumps(self.state, allow_nan=False))
        return {"state": value, "sha256": _digest(value)}

    @classmethod
    def from_dict(cls, value: dict) -> TabularPreprocessor:
        if set(value) != {"state", "sha256"} or _digest(value["state"]) != value["sha256"]:
            raise InputContractError("preprocessing", "state", "preprocessing state hash differs")
        state = value["state"]
        if (
            set(state)
            != {
                "schema_version",
                "schema",
                "columns",
                "fit_role",
                "allowed_fit_roles",
                "reference_sha256",
                "reference_rows",
                "parameters",
            }
            or state["schema_version"] != "tabular-preprocessor-v1"
        ):
            raise InputContractError("preprocessing", "state", "unsupported preprocessing state")
        schema = TableSchema.from_dict(state["schema"])
        columns = state["columns"]
        if (
            not columns
            or len(set(columns)) != len(columns)
            or set(columns) - set(schema.columns)
            or set(state["parameters"]) != set(columns)
            or not state["allowed_fit_roles"]
            or set(state["allowed_fit_roles"]) - {"background", "member", "fit"}
            or state["fit_role"] not in state["allowed_fit_roles"]
            or type(state["reference_rows"]) is not int
            or state["reference_rows"] < 1
            or not isinstance(state["reference_sha256"], str)
            or len(state["reference_sha256"]) != 64
            or set(state["reference_sha256"]) - set("0123456789abcdef")
        ):
            raise InputContractError("preprocessing", "state", "invalid preprocessing provenance")
        for column, spec in state["parameters"].items():
            if column in schema.numeric:
                valid = (
                    set(spec) == {"kind", "mean", "scale"}
                    and spec["kind"] == "numeric"
                    and all(
                        type(spec[k]) in (int, float) and np.isfinite(spec[k])
                        for k in ("mean", "scale")
                    )
                    and spec["scale"] > 0
                )
            else:
                valid = (
                    set(spec) == {"kind", "levels", "unknown"}
                    and spec["kind"] == "categorical"
                    and spec["unknown"] == "separate_bin"
                    and isinstance(spec["levels"], list)
                    and bool(spec["levels"])
                )
                if valid:
                    category_schema = TableSchema((column,), (), (column,))
                    validate_table(pd.DataFrame({column: spec["levels"]}), category_schema)
                    valid = len(set(spec["levels"])) == len(spec["levels"])
            if not valid:
                raise InputContractError(
                    "preprocessing", "state", "invalid column state", column=column
                )
        return cls(json.loads(json.dumps(state)))

    def check_reference(
        self,
        reference: pd.DataFrame,
        schema: TableSchema,
        columns: tuple[str, ...],
        *,
        fit_role: str = "background",
    ) -> None:
        if (
            self.state["schema"] != schema.as_dict()
            or self.state["columns"] != list(columns)
            or self.state["fit_role"] != fit_role
            or self.state["allowed_fit_roles"] != [fit_role]
            or self.state["reference_sha256"] != reference_hash(reference, schema)
        ):
            raise InputContractError(
                "preprocessing", fit_role, "preprocessing schema/role/reference binding differs"
            )

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        schema = TableSchema.from_dict(self.state["schema"])
        columns = tuple(self.state["columns"])
        subset = TableSchema(
            columns,
            tuple(c for c in columns if c in schema.numeric),
            tuple(c for c in columns if c in schema.categorical),
        )
        if not set(columns) <= set(frame.columns):
            raise InputContractError("preprocessing", "transform", "required features are missing")
        validate_table(frame.loc[:, columns], subset, method="preprocessing", role="transform")
        parts = []
        for column in columns:
            spec = self.state["parameters"][column]
            values = frame[column].to_numpy()
            if spec["kind"] == "categorical":
                levels = spec["levels"]
                parts.append(
                    np.c_[*[values == v for v in levels], ~np.isin(values, levels)].astype(float)
                )
            else:
                parts.append(((values.astype(float) - spec["mean"]) / spec["scale"])[:, None])
        return np.concatenate(parts, axis=1)


def fitted(
    reference: pd.DataFrame,
    schema: TableSchema,
    columns: tuple[str, ...],
    saved: dict | None = None,
) -> TabularPreprocessor:
    if saved is None:
        return TabularPreprocessor.fit(reference, schema, tuple(columns))
    state = TabularPreprocessor.from_dict(saved)
    state.check_reference(reference, schema, columns)
    return state
