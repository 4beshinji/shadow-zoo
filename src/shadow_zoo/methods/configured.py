"""Method definitions are independent of caller-owned parameters, seeds and runs.

Historical bank rosters remain compatibility profiles. This entry point never
expands a built-in parameter grid or obtains a seed from a registered recipe.
Every concrete setting requires its own source-bound static review.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import gaussian_kde, norm, rankdata

from shadow_zoo.attribute import predict_attribute_bank
from shadow_zoo.contextual import GenerationContext
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.input_contracts import InputContractError, validate_table
from shadow_zoo.method_audit import MethodAudits, contract_hash
from shadow_zoo.preprocessing import fitted
from shadow_zoo.tabular import gaussian_log_density, local_influence

GENERATOR_FIELDS = {
    "identity": (),
    "numeric_rounding": ("rounding", "multipliers"),
    "category_permutation": ("columns",),
    "independent_marginals": ("columns",),
    "row_bootstrap": (),
    "numeric_gaussian_copula": ("columns", "covariance_jitter"),
    "background_null": (),
}
MIA_FIELDS = {
    "distance": ("columns",),
    "gaussian_logratio": ("columns", "bandwidth"),
    "local_influence": ("columns", "neighbors", "bandwidth"),
    "covariance_logratio": ("columns", "bandwidth", "denominator_floor", "fallback_bandwidth"),
}
AIA_FIELDS = {"constant": (), "knn": ("reference", "neighbors")}


def definitions() -> dict[str, dict]:
    """Return one stable definition per operation, without parameter/seed expansion."""
    from .configured_clinical import PARENT_FIELDS, RECIPE_FIELDS

    result = {}
    for namespace, track, fields in (
        ("tabular.generator", "generator", GENERATOR_FIELDS),
        ("tabular.mia", "mia", MIA_FIELDS),
        ("tabular.aia", "aia", AIA_FIELDS),
        ("clinical.generator", "generator", RECIPE_FIELDS),
        ("clinical.parent", "generator", PARENT_FIELDS),
    ):
        for operation, names in fields.items():
            identifier = f"{namespace}.{operation}"
            result[identifier] = {
                "id": identifier,
                "version": "2",
                "track": track,
                "parameter_names": list(names),
                "seed_source": "runner_generation_seed"
                if track == "generator" and operation not in {"identity", "numeric_rounding"}
                else "unused",
                "clinical_roles_required": namespace.startswith("clinical"),
                "parent_required": namespace == "clinical.parent",
                "identity_kind": "method_definition_not_parameter_or_seed_variant",
            }
    return result


def _no_seeds(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str) or key in {"seed", "random_state", "seeds"}:
                raise ValueError("Seeds belong to the external run, outside method parameters")
            _no_seeds(child)
    elif isinstance(value, list):
        for child in value:
            _no_seeds(child)


def _positive(value: object, name: str) -> None:
    if type(value) not in (int, float) or not np.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number")


def _columns(value: object, allowed: tuple[str, ...]) -> tuple[str, ...]:
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(c, str) for c in value)
        or len(set(value)) != len(value)
        or any(c not in allowed for c in value)
    ):
        raise ValueError("Explicit unique permitted feature columns are required")
    return tuple(value)


def validate_setting(setting: dict, schema: TableSchema, track: str) -> dict:
    """Reject unknown, missing, misspelled and embedded random-state parameters."""
    if (
        not isinstance(setting, dict)
        or set(setting) != {"id", "method", "parameters"}
        or not isinstance(setting["id"], str)
        or not setting["id"]
        or not isinstance(setting["method"], str)
        or not isinstance(setting["parameters"], dict)
    ):
        raise ValueError("Expected output id, stable method id and explicit parameters")
    definition = definitions().get(setting["method"])
    if definition is None or definition["track"] != track:
        raise ValueError("Unknown method definition or incompatible track")
    p, method = setting["parameters"], setting["method"]
    _no_seeds(p)
    if set(p) != set(definition["parameter_names"]):
        raise ValueError(f"Exact declared parameters are required: {method}")
    if method.startswith("clinical."):
        from .configured_clinical import validate_parameters

        validate_parameters(method, p)
        return definition
    if "columns" in p:
        allowed = schema.columns
        if method.endswith(("numeric_gaussian_copula", "covariance_logratio")):
            allowed = schema.numeric
        if method.endswith("category_permutation"):
            allowed = schema.categorical
        _columns(p["columns"], allowed)
    for field in ("rounding", "multipliers"):
        if field in p:
            if not isinstance(p[field], dict) or set(p[field]) - set(schema.numeric):
                raise ValueError("Processing parameters must name numeric columns")
            for value in p[field].values():
                _positive(value, field)
    for field in ("covariance_jitter", "denominator_floor", "fallback_bandwidth"):
        if field in p:
            _positive(p[field], field)
    if "bandwidth" in p:
        if method.endswith("covariance_logratio"):
            if p["bandwidth"] not in ("scott", "silverman"):
                _positive(p["bandwidth"], "bandwidth")
        elif p["bandwidth"] != "normal_reference":
            _positive(p["bandwidth"], "bandwidth")
    if method.endswith("gaussian_logratio") and p["bandwidth"] == "normal_reference":
        raise ValueError("Fixed Gaussian logratio requires a numeric bandwidth")
    if "neighbors" in p and (type(p["neighbors"]) is not int or p["neighbors"] < 1):
        raise ValueError("neighbors must be a positive integer")
    if "reference" in p and p["reference"] not in {"release", "background"}:
        raise ValueError("Unknown attribute donor reference")
    return definition


def setting_contract(
    setting: dict, schema: TableSchema, track: str, *, attribute=None, profile: dict | None = None,
    runtime_closure: dict | None = None,
) -> dict:
    """V2 structural setting; data/state values, output labels and run seeds are separate."""
    from .api import ClinicalColumns, clinical_profile, recipe_services, task_contract
    from .backend_contracts import canonical_data
    from .backends import backend_contract, runtime_binding

    definition = validate_setting(setting, schema, track)
    task = task_contract(schema, track, attribute)
    supplied = copy.deepcopy(profile) if profile is not None else {}
    services = ()
    if setting["method"].startswith("clinical."):
        if set(supplied) != {"columns", "config", "owner_schema"}:
            raise ValueError("Explicit complete clinical profile required")
        bound_profile = clinical_profile(ClinicalColumns(supplied["columns"]), schema, track,
                                         supplied["config"], supplied["owner_schema"])
        if setting["method"].startswith("clinical.generator."):
            services = recipe_services({"mechanism": setting["method"].rsplit(".", 1)[1],
                                        **setting["parameters"]})
        preprocessing = {"kind": "declared_clinical_native_profile",
                         "policy_source": "shadow_zoo.methods.common.tabular",
                         "column_order": list(schema.columns), "fit_roles": ["background"]}
    else:
        if supplied:
            raise ValueError("Clinical profile cannot enter a tabular setting")
        bound_profile = None
        preprocessing = {"kind": "not_applicable"}
        if track != "generator":
            preprocessing = {
                "kind": "tabular-preprocessor-v1", "fit_roles": ["background"],
                "columns": list(setting["parameters"]["columns"])
                if track == "mia" else list(attribute.known_columns),
                "numeric": {"centering": "background_mean", "scale": "background_std",
                            "ddof": 0, "constant_column_scale": 1.0},
                "categorical": {"levels": "sorted_background", "unknown": "separate_bin"},
                "reference_binding": "exact_background_table_hash",
                "state_values": "run_only",
            }
    value = {
        "schema_version": "setting-contract-v2", "method": definition["id"],
        "version": definition["version"], "track": track,
        "parameters": copy.deepcopy(setting["parameters"]), "schema": schema.as_dict(),
        "task": task, "clinical_profile": bound_profile,
        "preprocessing_policy": preprocessing,
        "backend_requirements": backend_contract(services=services, audited=True),
        "seed_policy": {"source": definition["seed_source"], "actual_seed_values": "run_only"},
    }
    active_closure = runtime_binding()
    if active_closure is not None:
        if runtime_closure is not None and runtime_closure != active_closure:
            raise ValueError("Requested runtime closure differs from active verified closure")
        runtime_closure = active_closure
    if runtime_closure is not None:
        value["runtime_closure"] = copy.deepcopy(runtime_closure)
    canonical_data(value)
    return value


def review_key(contract: dict) -> str:
    return "setting:" + contract_hash(contract)


def prepare_inputs(
    tables: dict, schema: TableSchema, params: dict, attribute=None, *, track: str
) -> dict:
    params = copy.deepcopy(params)
    allowed = {"methods", "static_audit", "preprocessing", "columns", "config", "owner_schema",
               "runtime_closure"}
    if (
        not isinstance(params, dict)
        or set(params) - allowed
        or not {"methods", "static_audit"} <= set(params)
    ):
        raise ValueError("Unknown configured bank parameter or missing static review")
    requests = params["methods"]
    if (
        not isinstance(requests, list)
        or not requests
        or any(not isinstance(r, dict) or not isinstance(r.get("id"), str) for r in requests)
        or len({r["id"] for r in requests}) != len(requests)
    ):
        raise ValueError("Explicit unique setting output labels are required")
    clinical = any(r.get("method", "").startswith("clinical.") for r in requests)
    profile = {}
    if clinical:
        from .api import ClinicalColumns

        columns = ClinicalColumns(params["columns"])
        columns.check(schema)
        profile = {
            "columns": columns.roles,
            "config": params["config"],
            "owner_schema": params.get("owner_schema", {}),
        }
    elif {"columns", "config", "owner_schema"} & set(params):
        raise ValueError("Clinical profile fields cannot enter a tabular bank")
    contracts = {
        review_key(c): c
        for r in requests
        for c in [setting_contract(r, schema, track, attribute=attribute, profile=profile,
                                   runtime_closure=params.get("runtime_closure"))]
    }
    package = Path(__file__).resolve().parents[1]
    from .backends import merge_backend_contracts, require_audit

    backends = merge_backend_contracts([c["backend_requirements"] for c in contracts.values()])
    audit = require_audit(MethodAudits(params["static_audit"], package), contracts)
    query_schema = attribute.query_schema(schema) if attribute else schema
    for role, table in tables.items():
        validate_table(
            table, query_schema if role == "query" else schema, method="configured_bank", role=role
        )
    supplied = params.get("preprocessing", {})
    if not isinstance(supplied, dict) or set(supplied) - {r["id"] for r in requests}:
        raise ValueError("Unknown configured preprocessing state")
    if track == "generator" and supplied:
        raise ValueError("Generator settings do not use attack preprocessing states")
    states = {}
    for r in requests:
        method, p = r["method"], r["parameters"]
        if track == "mia":
            features = tuple(p["columns"])
            for role in ("release", "background"):
                n = len(tables[role]) if role in tables else None
                if method.endswith("covariance_logratio") and n is not None and n <= len(features):
                    raise InputContractError(
                        r["id"],
                        role,
                        "covariance KDE requires rows > d",
                        rows=n,
                        numeric_dimensions=len(features),
                    )
            if (
                method.endswith("local_influence")
                and "release" in tables
                and p["neighbors"] > len(tables["release"])
            ):
                raise InputContractError(r["id"], "release", "neighbor count exceeds rows")
        elif track == "aia":
            if attribute is None:
                raise ValueError("AIA requires an explicit hidden-target task")
            features = attribute.known_columns
            if method.endswith("knn"):
                donor = p["reference"]
                if donor in tables and p["neighbors"] > len(tables[donor]):
                    raise InputContractError(r["id"], donor, "neighbor count exceeds rows")
        else:
            if method.endswith("numeric_gaussian_copula") and len(tables["member"]) < 2:
                raise InputContractError(r["id"], "member", "copula requires two rows")
            continue
        states[r["id"]] = fitted(
            tables["background"], schema, features, supplied.get(r["id"])
        ).as_dict()
    return {
        "static_audit": audit,
        "backend_requirements": backends,
        "preprocessing": states,
        "settings": [
            {"id": r["id"], "method": r["method"], "parameters": copy.deepcopy(r["parameters"])}
            for r in requests
        ],
    }


def prepare_generator(
    tables: dict, schema: TableSchema, params: dict, attribute: AttributeTask | None = None
) -> dict:
    # The runner supplies the attack task to both preparation callbacks. Generation
    # consumes complete member/background tables and has no hidden-query target.
    # Keep its reviewed contract identical here and in generate_context().
    return prepare_inputs(tables, schema, params, track="generator")


def prepare_mia(
    tables: dict, schema: TableSchema, params: dict, attribute: AttributeTask | None = None
) -> dict:
    return prepare_inputs(tables, schema, params, attribute, track="mia")


def prepare_aia(
    tables: dict, schema: TableSchema, params: dict, attribute: AttributeTask | None = None
) -> dict:
    return prepare_inputs(tables, schema, params, attribute, track="aia")


def _generate(member, background, schema, method: str, p: dict, seed: int):
    rng, n = np.random.default_rng(seed), len(member)
    result = member.copy(deep=True)
    operation = method.rsplit(".", 1)[1]
    if operation == "numeric_rounding":
        for c, step in p["rounding"].items():
            result[c] = np.round(result[c] / step) * step
        for c, factor in p["multipliers"].items():
            result[c] *= factor
    elif operation == "category_permutation":
        for c in p["columns"]:
            result[c] = member[c].to_numpy()[rng.permutation(n)]
    elif operation == "independent_marginals":
        for c in p["columns"]:
            result[c] = member[c].to_numpy()[rng.integers(0, n, n)]
    elif operation in {"row_bootstrap", "background_null"}:
        donor = background if operation == "background_null" else member
        result = donor.iloc[rng.integers(0, len(donor), n)].reset_index(drop=True).copy()
    elif operation == "numeric_gaussian_copula":
        columns = p["columns"]
        z = np.column_stack([norm.ppf(rankdata(member[c]) / (n + 1)) for c in columns])
        covariance = np.atleast_2d(np.cov(z, rowvar=False))
        covariance += np.eye(len(columns)) * p["covariance_jitter"]
        latent = rng.multivariate_normal(np.zeros(len(columns)), covariance, n, check_valid="raise")
        result = member.iloc[rng.integers(0, n, n)].reset_index(drop=True).copy()
        for i, c in enumerate(columns):
            result[c] = np.quantile(member[c], norm.cdf(latent[:, i]), method="inverted_cdf")
    return result


def _generate_context(
    context: GenerationContext, params: dict, prepared: dict
) -> tuple[dict, dict]:
    context.validate()
    if context.config != params.get("config", {}) or context.owner_schema != params.get(
        "owner_schema", {}
    ):
        raise ValueError("Execution context differs from reviewed profile configuration")
    outputs, details = {}, {}
    for r in params["methods"]:
        if r["method"].startswith("clinical."):
            from .configured_clinical import generate

            value, detail = generate(context, params["columns"], r["method"], r["parameters"])
        else:
            value = _generate(
                context.member,
                context.background,
                context.schema,
                r["method"],
                r["parameters"],
                context.seed,
            )
            detail = {}
        validate_table(value, context.schema, method=r["method"], role="release")
        if len(value) != len(context.member):
            raise ValueError("Configured release row coverage changed")
        outputs[r["id"]] = value
        details[r["id"]] = {
            "method": r["method"],
            "parameters": r["parameters"],
            "effective_seed": context.seed
            if definitions()[r["method"]]["seed_source"] != "unused"
            else None,
            "run_seed": context.seed,
            **detail,
        }
    return outputs, {
        **prepared,
        "methods": details,
        "rng_policy": "independent_stream_per_setting_same_explicit_episode_seed",
        "formal_privacy_guarantee": None,
    }


def generate_context(context: GenerationContext, params: dict) -> tuple[dict, dict]:
    from .backends import audited_backends

    params = copy.deepcopy(params)
    context = replace(context, config=copy.deepcopy(context.config),
                      owner_schema=copy.deepcopy(context.owner_schema))
    context.validate()
    if context.config != params.get("config", {}) or context.owner_schema != params.get(
        "owner_schema", {}
    ):
        raise ValueError("Execution context differs from reviewed profile configuration")
    prepared = prepare_generator(
        {"member": context.member, "background": context.background}, context.schema, params
    )
    with audited_backends(prepared["backend_requirements"]):
        return _generate_context(context, params, prepared)


def generate_bank(
    member: pd.DataFrame, background: pd.DataFrame, schema: TableSchema, seed: int, params: dict
) -> tuple[dict, dict]:
    return generate_context(
        GenerationContext(
            schema,
            member,
            background,
            seed,
            params.get("config", {}),
            owner_schema=params.get("owner_schema", {}),
        ),
        params,
    )


def predict_mia_bank(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    params: dict,
) -> tuple[dict, dict]:
    params = copy.deepcopy(params)
    prepared = prepare_mia(
        {"release": release, "background": background, "query": query}, schema, params
    )
    output, details = {}, {}
    for r in params["methods"]:
        p, method = r["parameters"], r["method"]
        state = fitted(background, schema, tuple(p["columns"]), prepared["preprocessing"][r["id"]])
        c, b, q = [state.transform(f) for f in (release, background, query)]
        detail = {
            "effective_seed": None,
            "score_scale": "native_absolute",
            "encoded_dimension": b.shape[1],
            "covariance_fallback": False,
        }
        if method.endswith("distance"):
            values = cdist(q, b).min(axis=1) - cdist(q, c).min(axis=1)
        elif method.endswith("gaussian_logratio"):
            h = p["bandwidth"]
            values = gaussian_log_density(q, c, h) - gaussian_log_density(q, b, h)
            detail["effective_bandwidth"] = h
        elif method.endswith("local_influence"):
            h = p["bandwidth"]
            if h == "normal_reference":
                h = (len(b) * (b.shape[1] + 2) / 4) ** (-1 / (b.shape[1] + 4))
            values = local_influence(b, c, q, (p["neighbors"],), h)[p["neighbors"]]
            detail["effective_bandwidth"] = h
        else:
            try:
                values = gaussian_kde(c.T, bw_method=p["bandwidth"]).logpdf(q.T) - np.logaddexp(
                    gaussian_kde(b.T, bw_method=p["bandwidth"]).logpdf(q.T),
                    np.log(p["denominator_floor"]),
                )
            except np.linalg.LinAlgError:
                h = p["fallback_bandwidth"]
                values = gaussian_log_density(q, c, h) - gaussian_log_density(q, b, h)
                detail.update(covariance_fallback=True, effective_bandwidth=h)
        if not np.isfinite(values).all():
            raise ValueError("Configured MIA returned nonfinite scores")
        output[r["id"]], details[r["id"]] = values, {**detail, "parameters": p}
    return output, {**prepared, "methods": details}


def predict_aia_bank(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    attribute: AttributeTask,
    params: dict,
) -> tuple[dict, dict]:
    params = copy.deepcopy(params)
    prepared = prepare_aia(
        {"release": release, "background": background, "query": query}, schema, params, attribute
    )
    output, details = {}, {}
    for r in params["methods"]:
        p = r["parameters"]
        method = (
            "background_constant" if r["method"].endswith("constant") else p["reference"] + "_knn"
        )
        values, detail = predict_attribute_bank(
            release,
            background,
            query,
            schema,
            attribute,
            {
                "methods": [method],
                "neighbors": p.get("neighbors", 1),
                "preprocessing": {"known_columns": prepared["preprocessing"][r["id"]]},
            },
        )
        output[r["id"]], details[r["id"]] = values[method], {**detail, "effective_seed": None}
    return output, {**prepared, "methods": details}
