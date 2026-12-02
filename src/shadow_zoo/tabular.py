"""Mixed-table controls and MIA estimators, parameterized by visible schema.

The formulas preserve the Adult transfer pilot's score and RNG conventions.
These are estimator adapters, not reproductions of original research pipelines.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.special import logsumexp
from scipy.stats import gaussian_kde, norm, rankdata
from sklearn.metrics import roc_auc_score

from .contracts import TableSchema
from .input_contracts import check_contracts, generator_contracts, mia_contracts, validate_table
from .preprocessing import fitted

GENERATORS = (
    "identity",
    "numeric_rounding",
    "category_permutation",
    "independent_marginals",
    "row_bootstrap",
    "numeric_gaussian_copula",
    "background_null",
)
ATTACKS = (
    "full_distance",
    "numeric_distance",
    "full_density",
    "numeric_logratio",
    "gen_lra_onehot_k1",
    "gen_lra_onehot_k10",
    "domias_numeric_covariance",
)


def validate(frame: pd.DataFrame, schema: TableSchema) -> None:
    validate_table(frame, schema)


def encode(
    background: pd.DataFrame, frames: list, schema: TableSchema, columns: tuple[str, ...]
) -> list[np.ndarray]:
    """Fit scales/categories to visible background only, with an unknown bin."""
    state = fitted(background, schema, columns)
    return [state.transform(frame) for frame in frames]


def prepare_mia_inputs(
    tables: dict[str, pd.DataFrame], schema: TableSchema, params: dict, attribute=None
) -> dict:
    if set(params) not in ({"methods"}, {"methods", "preprocessing"}):
        raise ValueError("Attack bank parameters differ")
    methods = params["methods"]
    if (
        not isinstance(methods, list) or not methods or len(set(methods)) != len(methods)
        or set(methods) - set(ATTACKS)
    ):
        raise ValueError("Unknown or duplicate MIA estimator")
    contracts = check_contracts(mia_contracts(methods), tables, schema)
    for role, frame in tables.items():
        validate_table(frame, schema, method="/".join(methods), role=role)
    columns = {"full": schema.columns}
    if set(methods) & {"numeric_distance", "numeric_logratio", "domias_numeric_covariance"}:
        columns["numeric"] = schema.numeric
    supplied = params.get("preprocessing", {})
    if set(supplied) - set(columns):
        raise ValueError("Unexpected preprocessing state")
    states = {
        name: fitted(tables["background"], schema, features, supplied.get(name)).as_dict()
        for name, features in columns.items()
    }
    return {"contracts": contracts, "preprocessing": states}


def prepare_generator_inputs(
    tables: dict[str, pd.DataFrame], schema: TableSchema, params: dict, attribute=None
) -> dict:
    if set(params) != {"families", "rounding", "multipliers"}:
        raise ValueError("Generator bank parameters differ")
    families = params["families"]
    if (
        not isinstance(families, list) or not families or len(set(families)) != len(families)
        or set(families) - set(GENERATORS)
    ):
        raise ValueError("Unknown or duplicate generator")
    contracts = check_contracts(generator_contracts(params["families"]), tables, schema)
    for role, frame in tables.items():
        validate_table(frame, schema, method="/".join(params["families"]), role=role)
    return {"contracts": contracts}


def gaussian_log_density(query: np.ndarray, reference: np.ndarray, bandwidth: float) -> np.ndarray:
    normalizer = query.shape[1] * np.log(bandwidth * np.sqrt(2 * np.pi))
    return np.concatenate(
        [
            logsumexp(
                -cdist(query[i : i + 128], reference, "sqeuclidean") / (2 * bandwidth**2), axis=1
            )
            - np.log(len(reference))
            - normalizer
            for i in range(0, len(query), 128)
        ]
    )


def local_influence(
    reference: np.ndarray,
    release: np.ndarray,
    query: np.ndarray,
    neighbors: tuple[int, ...],
    bandwidth: float,
) -> dict[int, np.ndarray]:
    release = release[np.lexsort(release.T[::-1])]
    base = gaussian_log_density(release, reference, bandwidth)
    normalizer = release.shape[1] * np.log(bandwidth * np.sqrt(2 * np.pi))
    results = {k: [] for k in neighbors}
    for start in range(0, len(query), 128):
        distance = cdist(query[start : start + 128], release, "sqeuclidean")
        selected = np.argsort(distance, axis=1, kind="stable")[:, : max(neighbors)]
        kernel = -np.take_along_axis(distance, selected, axis=1) / (2 * bandwidth**2)
        change = np.logaddexp(np.log(len(reference)), kernel - normalizer - base[selected])
        cumulative = np.cumsum(change - np.log(len(reference) + 1), axis=1)
        for k in neighbors:
            results[k].append(cumulative[:, k - 1])
    return {k: np.concatenate(parts) for k, parts in results.items()}


def predict_bank(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    schema: TableSchema,
    params: dict,
) -> tuple[dict, dict]:
    """Accept visible tables only; higher native scores indicate membership."""
    if set(params) not in ({"methods"}, {"methods", "preprocessing"}):
        raise ValueError("Attack bank parameters differ")
    methods = params["methods"]
    if not methods or len(set(methods)) != len(methods) or set(methods) - set(ATTACKS):
        raise ValueError("Unknown or duplicate MIA estimator")
    prepared = prepare_mia_inputs(
        {"release": release, "background": background, "query": query}, schema, params
    )
    numeric_methods = {"numeric_distance", "numeric_logratio", "domias_numeric_covariance"}
    if numeric_methods.intersection(methods) and not schema.numeric:
        raise ValueError("Numeric estimator requires numeric columns")
    state = fitted(background, schema, schema.columns, prepared["preprocessing"]["full"])
    c, b, q = [state.transform(f) for f in (release, background, query)]
    scores, fallback = {}, False
    if "full_distance" in methods:
        scores["full_distance"] = cdist(q, b).min(axis=1) - cdist(q, c).min(axis=1)
    if "full_density" in methods:
        scores["full_density"] = gaussian_log_density(q, c, 0.75) - gaussian_log_density(q, b, 0.75)
    if numeric_methods.intersection(methods):
        state = fitted(background, schema, schema.numeric, prepared["preprocessing"]["numeric"])
        cn, bn, qn = [state.transform(f) for f in (release, background, query)]
        if "numeric_distance" in methods:
            scores["numeric_distance"] = cdist(qn, bn).min(axis=1) - cdist(qn, cn).min(axis=1)
        if "numeric_logratio" in methods:
            scores["numeric_logratio"] = gaussian_log_density(qn, cn, 0.75) - gaussian_log_density(
                qn, bn, 0.75
            )
        if "domias_numeric_covariance" in methods:
            try:
                scores["domias_numeric_covariance"] = gaussian_kde(cn.T).logpdf(
                    qn.T
                ) - np.logaddexp(gaussian_kde(bn.T).logpdf(qn.T), np.log(1e-10))
            except np.linalg.LinAlgError:
                scores["domias_numeric_covariance"] = gaussian_log_density(
                    qn, cn, 0.75
                ) - gaussian_log_density(qn, bn, 0.75)
                fallback = True
    neighbors = tuple(k for k in (1, 10) if f"gen_lra_onehot_k{k}" in methods)
    if neighbors:
        bandwidth = (len(b) * (b.shape[1] + 2) / 4) ** (-1 / (b.shape[1] + 4))
        scores.update(
            {
                f"gen_lra_onehot_k{k}": values
                for k, values in local_influence(b, c, q, neighbors, bandwidth).items()
            }
        )
    return {method: scores[method] for method in methods}, {
        "encoded_dimension": b.shape[1],
        "DOMIAS_covariance_fallback": fallback,
        "encoding": "background_only_SD_onehot_unknown_bin",
        "score_scale": "native_absolute_scores_no_query_relative_midranks",
        "pipeline_scope": "estimator_adapters_not_original_research_pipeline_reproduction",
        "input_contracts": prepared["contracts"],
        "preprocessing": prepared["preprocessing"],
    }


def generate_bank(
    member: pd.DataFrame, background: pd.DataFrame, schema: TableSchema, seed: int, params: dict
) -> tuple[dict, dict]:
    """Generate schema-preserving controls using only member/background inputs."""
    if set(params) != {"families", "rounding", "multipliers"}:
        raise ValueError("Generator bank parameters differ")
    families = params["families"]
    if not families or len(set(families)) != len(families) or set(families) - set(GENERATORS):
        raise ValueError("Unknown or duplicate generator")
    prepared = prepare_generator_inputs(
        {"member": member, "background": background}, schema, params
    )
    for name in ("rounding", "multipliers"):
        if set(params[name]) - set(schema.numeric) or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v) or v <= 0
            for v in params[name].values()
        ):
            raise ValueError("Invalid numeric processing parameter")
    rng, n = np.random.default_rng(seed), len(member)
    rounded = member.copy()
    for column, step in params["rounding"].items():
        rounded[column] = np.round(rounded[column] / step) * step
    for column, factor in params["multipliers"].items():
        rounded[column] *= factor
    permuted, independent = member.copy(), member.copy()
    for column in schema.categorical:
        permuted[column] = member[column].to_numpy()[rng.permutation(n)]
    for column in schema.columns:
        independent[column] = member[column].to_numpy()[rng.integers(0, n, n)]
    bootstrap = member.iloc[rng.integers(0, n, n)].reset_index(drop=True)
    copula = None
    if schema.numeric and n >= 2:
        z = np.column_stack([norm.ppf(rankdata(member[c]) / (n + 1)) for c in schema.numeric])
        covariance = np.atleast_2d(np.cov(z, rowvar=False)) + np.eye(len(schema.numeric)) * 1e-6
        latent = rng.multivariate_normal(
            np.zeros(len(schema.numeric)), covariance, n, check_valid="raise"
        )
        copula = member.iloc[rng.integers(0, n, n)].reset_index(drop=True).copy()
        for index, column in enumerate(schema.numeric):
            copula[column] = np.quantile(
                member[column].to_numpy(), norm.cdf(latent[:, index]), method="inverted_cdf"
            )
    elif "numeric_gaussian_copula" in families:
        raise ValueError("Numeric copula requires numeric columns")
    results = {
        "identity": member.copy(),
        "numeric_rounding": rounded,
        "category_permutation": permuted,
        "independent_marginals": independent,
        "row_bootstrap": bootstrap,
        "numeric_gaussian_copula": copula,
        "background_null": background.iloc[rng.integers(0, len(background), n)].reset_index(
            drop=True
        ),
    }
    return {family: results[family] for family in families}, {
        "rng_convention": "shared_bank_order_Adult_pilot_v1",
        "covariance_jitter": 1e-6,
        "formal_privacy_guarantee": None,
        "input_contracts": prepared["contracts"],
    }


def calibrate_threshold(scores: np.ndarray, fpr: float) -> float:
    if scores.ndim != 1 or not scores.size or not np.isfinite(scores).all() or not 0 < fpr < 1:
        raise ValueError("Invalid calibration scores or FPR")
    return float(np.quantile(scores, 1 - fpr, method="higher"))


def membership_metrics(
    scores: np.ndarray, labels: np.ndarray, threshold: float, rare: np.ndarray
) -> dict:
    predicted, member, nonmember = scores > threshold, labels == 1, labels == 0
    result = {
        "auc": float(roc_auc_score(labels, scores)),
        "tpr": float(predicted[member].mean()),
        "fpr": float(predicted[nonmember].mean()),
    }
    for name, mask in (
        ("member", member),
        ("nonmember", nonmember),
        ("rare_member", member & rare),
        ("rare_nonmember", nonmember & rare),
    ):
        result[f"{name}_support"] = int(mask.sum())
        result[f"{name}_positives"] = int(predicted[mask].sum())
        result[f"{name}_rate"] = float(predicted[mask].mean()) if mask.any() else None
    return result
