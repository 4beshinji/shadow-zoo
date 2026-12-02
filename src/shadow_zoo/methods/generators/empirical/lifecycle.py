"""Canonical Zoo-original empirical fit/sample calculations.

Original implementation: shadow_zoo.learning, before the L01-W02 relocation.
These diagnostic controls are not a reproduction of a paper copula pipeline.
"""

from __future__ import annotations

import copy

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata

from ....contracts import TableSchema
from ....input_contracts import InputContractError
from ....tabular import validate

IMPLEMENTATION_REVISION = "1.0.2"


def _mapping(value: object, fields: set[str], role: str, *, optional=()) -> dict:
    """Inspect native metadata without invoking caller object conversion hooks."""
    if type(value) is not dict or any(type(key) is not str for key in value):
        raise InputContractError("empirical_controls", role, "requires native object fields")
    keys = set(value)
    if fields - keys or keys - fields - set(optional):
        raise InputContractError(
            "empirical_controls",
            role,
            "model fields differ",
            missing_fields=sorted(fields - keys),
            extra_field_count=len(keys - fields - set(optional)),
        )
    return value


def _schema_contract(schema: TableSchema, role: str) -> None:
    if type(schema) is not TableSchema or any(
        type(getattr(schema, name, None)) is not tuple
        or any(type(column) is not str for column in getattr(schema, name))
        for name in ("columns", "numeric", "categorical")
    ):
        raise InputContractError("empirical_controls", role, "requires native visible schema")


def _empirical_params(params: dict, schema: TableSchema, *, role: str = "params") -> None:
    _mapping(params, {"mechanism", "rounding"}, role)
    if type(params["mechanism"]) is not str or params["mechanism"] not in {
        "bootstrap",
        "marginals",
        "copula",
        "rounded_bootstrap",
    }:
        raise InputContractError(
            "empirical_controls", role, "Unknown empirical control mechanism", field="mechanism"
        )
    _schema_contract(schema, "schema")
    rounding = params["rounding"]
    if type(rounding) is not dict or any(
        type(column) is not str
        or column not in schema.numeric
        or (type(step) is not int and type(step) is not float)
        for column, step in rounding.items()
    ):
        raise InputContractError(
            "empirical_controls", role, "Invalid rounding step", field="rounding"
        )
    try:
        finite_positive = all(np.isfinite(step) and step > 0 for step in rounding.values())
    except (TypeError, OverflowError):
        finite_positive = False
    if not finite_positive:
        raise InputContractError(
            "empirical_controls", role, "Invalid rounding step", field="rounding"
        )


def _saved_state(model: dict) -> tuple[TableSchema, pd.DataFrame, str]:
    base = {"schema", "params", "seed", "records", "formal_privacy_guarantee"}
    _mapping(model, base, "model", optional=("covariance",))
    raw_schema = _mapping(model["schema"], {"columns", "numeric", "categorical"}, "schema")
    if any(
        type(value) is not list or any(type(column) is not str for column in value)
        for value in raw_schema.values()
    ):
        raise InputContractError("empirical_controls", "schema", "requires native column arrays")
    try:
        schema = TableSchema.from_dict(raw_schema)
    except (ValueError, TypeError, KeyError) as error:
        raise InputContractError(
            "empirical_controls", "schema", "invalid visible schema"
        ) from error
    _empirical_params(model["params"], schema, role="model_params")
    mechanism = model["params"]["mechanism"]
    required = base | ({"covariance"} if mechanism == "copula" else set())
    _mapping(model, required, "model")
    if model["formal_privacy_guarantee"] is not None:
        raise InputContractError(
            "empirical_controls", "model", "empirical state has no formal guarantee"
        )
    records = model["records"]
    if type(records) is not list:
        raise InputContractError(
            "empirical_controls", "model_records", "requires native record array"
        )
    for record in records:
        _mapping(record, set(schema.columns), "model_records")
        # pandas to_dict may retain exact NumPy string scalars in object columns.
        # Preserve this legacy fit output without accepting arbitrary str subclasses.
        if any(
            all(
                type(value) is not allowed
                for allowed in (str, int, float, bool, type(None), np.str_)
            )
            for value in record.values()
        ):
            raise InputContractError(
                "empirical_controls", "model_records", "requires native record scalars"
            )
    if mechanism == "copula":
        raw = model["covariance"]
        dimension = len(schema.numeric)
        if (
            not dimension
            or type(raw) is not list
            or len(raw) != dimension
            or any(
                type(row) is not list
                or len(row) != dimension
                or any(type(value) is not int and type(value) is not float for value in row)
                for row in raw
            )
        ):
            raise InputContractError(
                "empirical_controls", "model_covariance", "Invalid empirical copula covariance"
            )
        try:
            covariance = np.asarray(raw, dtype=float)
            valid = (
                np.isfinite(covariance).all()
                and np.allclose(covariance, covariance.T)
                and np.linalg.eigvalsh(covariance).min() >= 0
            )
        except (TypeError, ValueError, OverflowError, np.linalg.LinAlgError):
            valid = False
        if not valid:
            raise InputContractError(
                "empirical_controls", "model_covariance", "Invalid empirical copula covariance"
            )
    try:
        member = pd.DataFrame(records, columns=schema.columns)
        validate(member, schema)
    except (ValueError, TypeError, OverflowError) as error:
        raise InputContractError(
            "empirical_controls", "model_records", "records violate visible schema"
        ) from error
    return schema, member, mechanism


def fit_empirical(
    member: pd.DataFrame,
    schema: TableSchema,
    seed: int,
    params: dict,
) -> dict:
    """Fit diagnostic controls once; raw empirical state remains a private artifact."""
    _empirical_params(params, schema, role="fit_params")
    validate(member, schema)
    covariance = None
    if params["mechanism"] == "copula":
        rows, dimension = len(member), len(schema.numeric)
        if rows < 2 or not dimension:
            raise InputContractError(
                "empirical_controls", "fit_member", "Copula requires two rows and numeric columns",
                rows=rows, minimum_rows=2, numeric_dimensions=dimension,
            )
        z = np.column_stack(
            [norm.ppf(rankdata(member[c]) / (len(member) + 1)) for c in schema.numeric]
        )
        covariance = np.atleast_2d(np.cov(z, rowvar=False))
        expected_shape = (dimension, dimension)
        try:
            valid = covariance.shape == expected_shape and np.isfinite(covariance).all()
        except (TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            raise InputContractError(
                "empirical_controls", "fit_covariance", "Copula requires finite square covariance",
                rows=rows, numeric_dimensions=dimension,
                expected_shape=list(expected_shape), observed_shape=list(covariance.shape),
            )
        covariance = covariance + np.eye(dimension) * 1e-6
        if not np.isfinite(covariance).all():
            raise InputContractError(
                "empirical_controls", "fit_covariance", "Copula requires finite covariance",
                rows=rows, numeric_dimensions=dimension,
            )
    model = {
        "schema": schema.as_dict(),
        "params": copy.deepcopy(params),
        "seed": seed,
        "records": member.to_dict("records"),
        "formal_privacy_guarantee": None,
    }
    if covariance is not None:
        model["covariance"] = covariance.tolist()
    return model


def sample_empirical(model: dict, count: int, seed: int) -> pd.DataFrame:
    """New samples from saved state; sampling never invokes fit."""
    if type(count) is not int or count < 1:
        raise InputContractError(
            "empirical_controls", "sample_count", "Positive sampling count required"
        )
    schema, member, mechanism = _saved_state(model)
    rng = np.random.default_rng(seed)
    release = member.iloc[rng.integers(0, len(member), count)].reset_index(drop=True).copy()
    if mechanism == "bootstrap":
        pass
    elif mechanism == "marginals":
        for column in schema.columns:
            release[column] = member[column].to_numpy()[rng.integers(0, len(member), count)]
    elif mechanism == "copula":
        latent = rng.multivariate_normal(np.zeros(len(schema.numeric)), model["covariance"], count)
        for i, column in enumerate(schema.numeric):
            release[column] = np.quantile(
                member[column], norm.cdf(latent[:, i]), method="inverted_cdf"
            )
    elif mechanism == "rounded_bootstrap":
        for column, step in model["params"]["rounding"].items():
            release[column] = np.round(release[column] / step) * step
    validate(release, schema)
    return release
