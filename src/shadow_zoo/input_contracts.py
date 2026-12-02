"""Explicit table applicability checks, independent of file parsing and estimators."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .contracts import TableSchema


class InputContractError(ValueError):
    """A supported entry point received an incompatible visible input."""

    def __init__(self, method: str, role: str, requirement: str, **observed):
        self.details = {
            "status": "input_incompatible",
            "method": method,
            "role": role,
            "requirement": requirement,
            "observed": observed,
        }
        super().__init__(f"{method}: {role}: {requirement}; observed={observed}")


class MethodDependencyError(ValueError):
    """An explicit method resource is absent; preserves old ValueError callers."""

    def __init__(self, method: str, requirement: str):
        self.details = {
            "status": "dependency_unavailable",
            "method": method,
            "requirement": requirement,
        }
        super().__init__(f"{method}: {requirement}")


@dataclass(frozen=True)
class MethodInputContract:
    """Requirements for one requested setting, not a catalog retention policy."""

    method: str
    minimum_rows: tuple[tuple[str, int], ...] = ()
    numeric_required: bool = False
    covariance_roles: tuple[str, ...] = ()
    rank_deficiency: str = "not_applicable"
    categorical_values: str = "uniform_strings_or_finite_numbers_per_column"
    missing_values: str = "reject"

    def as_dict(self) -> dict:
        value = asdict(self)
        value["minimum_rows"] = dict(self.minimum_rows)
        value["covariance_roles"] = list(self.covariance_roles)
        return value

    def check(self, tables: dict[str, pd.DataFrame], schema: TableSchema) -> None:
        if self.numeric_required and not schema.numeric:
            raise InputContractError(self.method, "schema", "requires numeric columns", columns=[])
        for role, minimum in self.minimum_rows:
            if role in tables and len(tables[role]) < minimum:
                raise InputContractError(
                    self.method,
                    role,
                    f"requires at least {minimum} rows",
                    rows=len(tables[role]),
                    minimum_rows=minimum,
                )
        # Singular-covariance fallback is an existing estimator adaptation. The
        # n <= d regime was never handled by scipy's covariance KDE: reject it
        # explicitly rather than silently choosing a different estimator.
        for role in self.covariance_roles:
            if role in tables and len(tables[role]) <= len(schema.numeric):
                raise InputContractError(
                    self.method,
                    role,
                    "covariance KDE requires rows > numeric dimensions",
                    rows=len(tables[role]),
                    numeric_dimensions=len(schema.numeric),
                    rank_deficiency=self.rank_deficiency,
                )


def validate_table(
    frame: pd.DataFrame, schema: TableSchema, *, method: str = "table", role: str = "visible"
) -> None:
    """Accept real numeric dtypes and uniform string/numeric category columns."""
    if not isinstance(frame, pd.DataFrame):
        raise InputContractError(method, role, "requires a pandas DataFrame")
    if (
        frame.empty
        or len(frame.columns) != len(schema.columns)
        or set(frame) != set(schema.columns)
    ):
        raise InputContractError(
            method,
            role,
            "Visible schema has missing or extra columns/values",
            rows=len(frame),
            columns=list(frame.columns),
            expected_columns=list(schema.columns),
        )
    for column in schema.columns:
        series = frame[column]
        info = {"column": column, "dtype": str(series.dtype), "rows": len(frame)}
        if series.isna().any():
            requirement = (
                "Nonfinite numeric values or missing values are unsupported"
                if column in schema.numeric
                else "missing values are unsupported"
            )
            raise InputContractError(method, role, requirement, **info)
        if column in schema.numeric:
            if (
                not pd.api.types.is_numeric_dtype(series.dtype)
                or pd.api.types.is_bool_dtype(series.dtype)
                or pd.api.types.is_complex_dtype(series.dtype)
            ):
                raise InputContractError(method, role, "requires a real numeric dtype", **info)
            if not np.isfinite(series.to_numpy(float)).all():
                raise InputContractError(method, role, "Nonfinite visible numeric value", **info)
        else:
            kinds = set()
            for value in series:
                if isinstance(value, str):
                    kinds.add("string")
                elif (
                    isinstance(value, (int, float, np.integer, np.floating))
                    and not isinstance(value, (bool, np.bool_))
                    and np.isfinite(value)
                ):
                    kinds.add("number")
                else:
                    raise InputContractError(method, role, "Invalid categorical value", **info)
            if len(kinds) != 1:
                raise InputContractError(
                    method,
                    role,
                    "categorical values must be uniformly strings or numbers",
                    value_kinds=sorted(kinds),
                    **info,
                )


def generator_contracts(families: list[str]) -> list[MethodInputContract]:
    return [
        MethodInputContract(
            family,
            minimum_rows=(
                ("member", 2 if family == "numeric_gaussian_copula" else 1),
                ("background", 1),
            ),
            numeric_required=family == "numeric_gaussian_copula",
        )
        for family in families
    ]


def mia_contracts(methods: list[str]) -> list[MethodInputContract]:
    numeric = {"numeric_distance", "numeric_logratio", "domias_numeric_covariance"}
    return [
        MethodInputContract(
            method,
            minimum_rows=(
                ("release", 10 if method == "gen_lra_onehot_k10" else 1),
                ("background", 1),
                ("query", 1),
            ),
            numeric_required=method in numeric,
            covariance_roles=("release", "background")
            if method == "domias_numeric_covariance"
            else (),
            rank_deficiency="existing_isotropic_fallback_for_singular_covariance"
            if method == "domias_numeric_covariance"
            else "not_applicable",
        )
        for method in methods
    ]


def check_contracts(
    contracts: list[MethodInputContract], tables: dict[str, pd.DataFrame], schema: TableSchema
) -> list[dict]:
    for contract in contracts:
        contract.check(tables, schema)
    return [c.as_dict() for c in contracts]


class SafeModelExportError(ValueError):
    """Export-only diagnostics with fixed labels; never attach observed values."""

    _CODES = frozenset({
        "invalid_request", "approval_required", "unsupported_codec",
        "dependency_unavailable", "owner_raw_payload_forbidden",
        "payload_export_unsupported", "invalid_public_spec", "invalid_release",
    })
    _FIELDS = frozenset({"request", "codec", "public_spec", "release"})

    def __init__(self, code: str = "invalid_request", field: str = "request"):
        safe_code = code if type(code) is str and code in self._CODES else "invalid_request"
        safe_field = field if type(field) is str and field in self._FIELDS else "request"
        self.details = {
            "status": "model_export_refused", "method": "model_export",
            "code": safe_code, "field": safe_field,
        }
        super().__init__(f"model_export: {safe_code}; field={safe_field}")
