"""Independent finite-view numerical audit of the original diagnostic algorithms.

This is an audit probe over actual registered synthetic inputs, not an approval
factory. The source-bound static setting reviews are recorded before connecting
these settings through aia_study.run.
"""

import copy
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from shadow_zoo import aia_study, artifacts
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.methods.aia.tabular.point import predict_attribute_bank
from shadow_zoo.methods.generators.empirical.lifecycle import fit_empirical, sample_empirical


def native_configs():
    template = artifacts.read_json(Path(__file__).parents[1] / "examples/aia_study_v2.json")
    result = []
    for mechanism in ("bootstrap", "marginals", "copula", "rounded_bootstrap"):
        for categorical in (False, True):
            for k in (1, 3):
                config = copy.deepcopy(template)
                config["generators"] = {
                    mechanism: {
                        "adapter": "empirical_controls",
                        "params": {
                            "mechanism": mechanism,
                            "rounding": {"x": 0.5} if mechanism == "rounded_bootstrap" else {},
                        },
                    }
                }
                config["attack"]["params"]["neighbors"] = k
                config["game_signature"]["metric"] = "error" if categorical else "MAE"
                for world in config["worlds"]:
                    world["generator"] = mechanism
                    if categorical:
                        params = world["dataset"]["params"]
                        params["schema"]["numeric"] = ["x"]
                        params["schema"]["categorical"] = ["z", "y"]
                        params["category_levels"]["y"] = ["a", "b"]
                name = f"{mechanism}-{'categorical' if categorical else 'numeric'}-k{k}"
                result.append((name, config))
    return result


def covariance_oracle(records, schema):
    """Average ranks and sample covariance by scalar sums, independent of np.cov."""
    columns = []
    for name in schema.numeric:
        values = [row[name] for row in records]
        ranks = [
            sum(v < target for v in values) + (sum(v == target for v in values) + 1) / 2
            for target in values
        ]
        columns.append([float(norm.ppf(rank / (len(values) + 1))) for rank in ranks])
    means = [math.fsum(column) / len(column) for column in columns]
    return [
        [
            math.fsum(
                (x - means[i]) * (y - means[j]) for x, y in zip(columns[i], columns[j], strict=True)
            )
            / (len(records) - 1)
            + (1e-6 if i == j else 0.0)
            for j in range(len(columns))
        ]
        for i in range(len(columns))
    ]


def sample_oracle(records, schema, params, count, seed, covariance=None):
    rng = np.random.default_rng(seed)
    initial = rng.integers(0, len(records), count)
    rows = [copy.deepcopy(records[i]) for i in initial]
    if params["mechanism"] == "marginals":
        for column in schema.columns:
            indices = rng.integers(0, len(records), count)
            for row, index in zip(rows, indices, strict=True):
                row[column] = records[index][column]
    elif params["mechanism"] == "copula":
        latent = rng.multivariate_normal(np.zeros(len(schema.numeric)), covariance, count)
        for j, column in enumerate(schema.numeric):
            ordered = sorted(row[column] for row in records)
            for row, z in zip(rows, latent[:, j], strict=True):
                u = float(norm.cdf(z))
                rank = min(len(ordered) - 1, max(0, math.ceil(len(ordered) * u) - 1))
                row[column] = ordered[rank]
    elif params["mechanism"] == "rounded_bootstrap":
        for column, step in params["rounding"].items():
            for row in rows:
                row[column] = round(row[column] / step) * step
    return rows


def point_oracle(reference, background, query, schema, task, method, k):
    def mode(values):
        levels = sorted(set(values), key=lambda v: (type(v).__name__, repr(v)))
        return max(levels, key=values.count)

    def combine(values):
        return math.fsum(values) / len(values) if task.target in schema.numeric else mode(values)

    state = {}
    for name in task.known_columns:
        values = [row[name] for row in background]
        if name in schema.numeric:
            mean = math.fsum(values) / len(values)
            scale = math.sqrt(math.fsum((v - mean) ** 2 for v in values) / len(values)) or 1.0
            state[name] = (mean, scale)
        else:
            state[name] = sorted(set(values), key=lambda v: (type(v).__name__, repr(v)))

    def vector(row):
        output = []
        for name in task.known_columns:
            value = row[name]
            if name in schema.numeric:
                mean, scale = state[name]
                output.append((value - mean) / scale)
            else:
                levels = state[name]
                index = levels.index(value) if value in levels else len(levels)
                output.extend(float(i == index) for i in range(len(levels) + 1))
        return output

    donors = reference if method == "release_knn" else background
    if method == "background_constant":
        return [combine([r[task.target] for r in donors])] * len(query)
    ordered = sorted(
        donors,
        key=lambda row: (
            *vector(row),
            type(row[task.target]).__name__,
            repr(row[task.target]),
        ),
    )
    results = []
    for row in query:
        q = vector(row)
        distances = [
            (math.fsum((x - y) ** 2 for x, y in zip(q, vector(d), strict=True)), i)
            for i, d in enumerate(ordered)
        ]
        nearest = [ordered[i][task.target] for _, i in sorted(distances)[:k]]
        results.append(combine(nearest))
    return results


def audit_native_setting(config):
    """Probe every declared world, target and arm without a production connection."""
    from shadow_zoo.learning import default_learning_registry
    from shadow_zoo.registry import default_registry

    registry, learning = default_registry(), default_learning_registry()
    aia_study.validate_config(config, registry, learning)
    worlds, contract, _ = aia_study._collect(config, registry, learning)
    plan = {"config": config, "contract": contract, "schema": contract["schema"]}
    cases, max_covariance_error, max_prediction_error = 0, 0.0, 0.0
    for world in worlds:
        for index in range(config["pair_targets"]):
            pair = aia_study._pair_from_world(plan, {"sha256": "a" * 64}, world, index)
            context = pair["context"]
            schema = TableSchema.from_dict(context["schema"])
            task = AttributeTask.from_dict(context["attribute"])
            params = context["generator_setting"]["params"]
            for arm in ("included", "excluded"):
                data = pair[arm]
                original = copy.deepcopy(data)
                member = pd.DataFrame(data["records"], columns=schema.columns)
                state = fit_empirical(member, schema, context["fit_seed"], params)
                assert state["records"] == data["records"] and state["params"] == params
                assert state["formal_privacy_guarantee"] is None
                covariance = state.get("covariance")
                if covariance is not None:
                    expected = covariance_oracle(data["records"], schema)
                    error = float(np.abs(np.asarray(expected) - covariance).max())
                    assert error <= 1e-14
                    max_covariance_error = max(max_covariance_error, error)
                generated = sample_empirical(
                    state, context["release_count"], context["sample_seed"]
                )
                expected = sample_oracle(
                    data["records"],
                    schema,
                    params,
                    context["release_count"],
                    context["sample_seed"],
                    covariance,
                )
                assert generated.to_dict("records") == expected
                assert sample_empirical(
                    state, context["release_count"], context["sample_seed"]
                ).equals(generated)
                background = pd.DataFrame(data["background"], columns=schema.columns)
                query = pd.DataFrame(data["query"], columns=task.known_columns)
                for reference in (
                    background,
                    pd.concat([background, generated], ignore_index=True),
                ):
                    actual, metadata = predict_attribute_bank(
                        reference, background, query, schema, task, config["attack"]["params"]
                    )
                    assert metadata["query_target_visible"] is False
                    for method in config["attack"]["outputs"]:
                        predicted = point_oracle(
                            reference.to_dict("records"),
                            data["background"],
                            data["query"],
                            schema,
                            task,
                            method,
                            config["attack"]["params"]["neighbors"],
                        )
                        if task.target in schema.numeric:
                            error = float(np.max(np.abs(np.asarray(predicted) - actual[method])))
                            assert error <= 1e-12
                            max_prediction_error = max(max_prediction_error, error)
                        else:
                            assert actual[method].tolist() == predicted
                assert data == original
                cases += 1
    return {
        "worlds": len(worlds),
        "target_arms": cases,
        "maximum_covariance_absolute_error": max_covariance_error,
        "maximum_prediction_absolute_error": max_prediction_error,
        "source_contract_sha256": artifacts.fingerprint(contract["source_contract"]),
        "sampler_rows_equal": True,
        "same_seed_sample_equal": True,
        "owner_inputs_unchanged": True,
    }


@pytest.mark.parametrize(
    "name,config", native_configs(), ids=lambda v: v if isinstance(v, str) else None
)
def test_registered_native_setting_matches_independent_oracles(name, config):
    result = audit_native_setting(config)
    assert result["target_arms"] == 12


def test_compatibility_facade_preserves_method_names():
    from shadow_zoo.attribute import METHODS as facade_names
    from shadow_zoo.methods.aia.tabular.point import METHODS as owned_names

    assert facade_names is owned_names
    assert facade_names == ("background_constant", "background_knn", "release_knn")
