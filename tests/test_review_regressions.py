"""Counterexamples from the 2026-10-18 cross-cutting review."""

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import runner
from shadow_zoo.contracts import AttributeTask, TableSchema
from shadow_zoo.csv_reading import read_csv, read_options
from shadow_zoo.experiment_matrix import expand
from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.learning import fit_empirical, fit_logistic, sample_empirical
from shadow_zoo.method_audit import MethodAudits, contract_hash
from shadow_zoo.methods import api, configured
from shadow_zoo.methods.backends import MethodBackends, using_backends
from shadow_zoo.methods.common.tabular import QI

from .test_clinical_methods import ROLES, SCHEMA, frame, params
from .test_method_audit import audited as audit_fixture


@pytest.mark.parametrize("content", [
    b"x,y\n1,2,3\n", b"x,y\n1,2\n3,4,5\n", b"x,y\n1\n", b"x,y\n1,2\n\n3,4\n",
])
def test_csv_rejects_record_width_and_blank_records(content):
    with pytest.raises(InputContractError, match="record width"):
        read_csv(content, read_options(None, ("x", "y")), role="train")


def test_csv_preserves_quoted_delimiters_and_multiline_records():
    table = read_csv(
        b'x,y\n"a,b","line one\nline two"\n', read_options(None, ("x", "y")), role="train"
    )
    assert table.to_dict("records") == [{"x": "a,b", "y": "line one\nline two"}]


def test_audit_owns_its_document_and_exposes_independent_views(tmp_path):
    root, contract, document = audit_fixture.__wrapped__(tmp_path)
    audit = MethodAudits(document, root)
    expected = audit.require({"method": contract})
    document["reviews"]["review"]["static_comparison_completed"] = False
    audit.reviews["review"]["verdict"] = "repair_required"
    audit.methods["method"]["contract_sha256"] = "0" * 64
    audit.document["reviews"].clear()
    assert audit.require({"method": contract}) == expected
    assert expected["audit_sha256"] == contract_hash(audit.document)


def test_empirical_fit_detaches_nested_parameters_and_replays_identically():
    schema = TableSchema(("x",), ("x",), ())
    p = {"mechanism": "rounded_bootstrap", "rounding": {"x": 2.0}}
    model = fit_empirical(pd.DataFrame({"x": [1., 3., 5.]}), schema, 1, p)
    expected = sample_empirical(model, 8, 2)
    p["mechanism"] = "marginals"
    p["rounding"]["x"] = 100.
    pd.testing.assert_frame_equal(sample_empirical(model, 8, 2), expected)


@pytest.mark.parametrize("fault", ["mechanism", "rounding", "record_columns", "extra_field"])
def test_empirical_sample_rejects_invalid_saved_state(fault):
    schema = TableSchema(("x",), ("x",), ())
    model = fit_empirical(
        pd.DataFrame({"x": [1., 3., 5.]}), schema, 1, {"mechanism": "bootstrap", "rounding": {}}
    )
    if fault == "mechanism":
        model["params"]["mechanism"] = "unknown"
    elif fault == "rounding":
        model["params"]["rounding"] = {"x": -1}
    elif fault == "record_columns":
        model["records"][0]["hidden"] = 1
    else:
        model["other_model"] = {}
    with pytest.raises(ValueError):
        sample_empirical(model, 3, 2)


@pytest.mark.parametrize("labels", [
    [0.9, 0.9, 1.9, 1.9], [0., np.nan, 1., 1.], ["0", "0", "1", "1"], [[0], [0], [1], [1]],
])
def test_logistic_checks_labels_before_integer_conversion(labels):
    with pytest.raises(ValueError, match="training examples"):
        fit_logistic([{"features": [[0.], [1.], [2.], [3.]], "labels": labels}], 1,
                     {"regularization": 1.})


def test_logistic_accepts_exact_binary_float_labels_without_changing_fit():
    example = {"features": [[0.], [1.], [2.], [3.]], "labels": [0., 0., 1., 1.]}
    actual = fit_logistic([example], 1, {"regularization": 1.})
    example["labels"] = [0, 0, 1, 1]
    assert fit_logistic([example], 1, {"regularization": 1.}) == actual


def test_matrix_rejects_alias_indices_and_duplicate_expanded_configurations():
    shared = ["x"]
    matrix = {
        "schema_version": "shadow-zoo-matrix-v1",
        "base": {"generator": {"params": {"methods": [
            {"parameters": {"columns": shared}}, {"parameters": {"columns": shared}},
        ]}}, "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1}},
        "parameters": [], "partition_seeds": [1], "processing_seeds": [1],
    }
    path = ["generator", "params", "methods", 0, "parameters", "columns"]
    matrix["parameters"] = [
        {"path": path + [0], "values": ["x", "y"]},
        {"path": path + [-1], "values": ["x", "y"]},
    ]
    with pytest.raises(ValueError, match="Axes"):
        expand(matrix)
    matrix["parameters"][1]["path"] = [
        "generator", "params", "methods", 1, "parameters", "columns", 0,
    ]
    with pytest.raises(ValueError, match="duplicate experiment"):
        expand(matrix)


def test_clinical_config_change_requires_a_distinct_review():
    requests = [{"id": "identity", "mechanism": "recipe",
                 "parameters": {"mechanism": "identity"}}]
    p = params(requests, "generator", config={
        "schema": {"ranges": {}}, "population": {"age_range": [40, 74]},
    })
    api.authorize(p, SCHEMA, "generator")
    p["config"]["population"]["age_range"] = [60, 60]
    with pytest.raises(ValueError, match="no static audit"):
        api.generate_bank(frame(12, 1), frame(24, 2), SCHEMA, 91, p)


def _nearest_a(episode):
    return [3.] * len(episode.query)


def _nearest_b(episode):
    return [4.] * len(episode.query)


def test_clinical_backend_change_requires_a_distinct_review():
    from .test_audit_backend_binding import _binding

    requests = [{"id": "nearest", "mechanism": "baseline",
                 "parameters": {"setting": "aia_reference_1nn"}}]
    task = AttributeTask(ROLES.roles["time"], tuple(ROLES.roles[c] for c in QI))
    c, b, q = frame(24, 1), frame(32, 2), frame(3, 3).loc[:, task.known_columns]
    with using_backends(MethodBackends(
        nearest_time=_nearest_a, bindings=(_binding(_nearest_a),)
    )):
        p = params(requests, "aia")
        values, _ = api.predict_aia_bank(c, b, q, SCHEMA, task, p)
    np.testing.assert_array_equal(values["nearest"], [3., 3., 3.])
    with using_backends(MethodBackends(
        nearest_time=_nearest_b, bindings=(_binding(_nearest_b),)
    )):
        with pytest.raises(ValueError, match="no static audit"):
            api.predict_aia_bank(c, b, q, SCHEMA, task, p)
    with using_backends(MethodBackends(nearest_time=lambda _: np.zeros(3))):
        with pytest.raises(ValueError, match="importable"):
            api.authorize(p, SCHEMA, "aia", task)


def _release_a(member, background, recipe, config):
    return member.copy(deep=True)


def _release_b(member, background, recipe, config):
    return member.iloc[::-1].copy(deep=True)


def test_configured_clinical_contract_also_binds_backend():
    from .test_audit_backend_binding import _binding

    request = {"id": "identity", "method": "clinical.generator.identity", "parameters": {}}
    profile = {"columns": ROLES.roles, "owner_schema": {}, "config": {
        "schema": {"ranges": {}}, "population": {"age_range": [40, 74]},
    }}
    original = configured.setting_contract(request, SCHEMA, "generator", profile=profile)
    # Only reachable services belong to the setting. Runner environment still
    # records the full backend context and refuses its change on resume below.
    with using_backends(MethodBackends(nearest_time=_nearest_a)):
        unchanged = configured.setting_contract(request, SCHEMA, "generator", profile=profile)
    assert unchanged == original
    # Contract metadata only: these sentinels do not execute or replace copula.
    request = {"id": "copula", "method": "clinical.generator.reference_copula", "parameters": {}}
    with using_backends(MethodBackends(
        generate_release=_release_a, bindings=(_binding(_release_a, "generate_release"),)
    )):
        first = configured.setting_contract(request, SCHEMA, "generator", profile=profile)
    with using_backends(MethodBackends(
        generate_release=_release_b, bindings=(_binding(_release_b, "generate_release"),)
    )):
        changed = configured.setting_contract(request, SCHEMA, "generator", profile=profile)
    assert changed != first
    assert set(first["backend_requirements"]["bindings"]) == {"activate", "generate_release"}


def test_resume_rejects_backend_change_even_when_predictions_could_be_cached(config, tmp_path):
    with using_backends(MethodBackends(nearest_time=_nearest_a)):
        runner.run(config, tmp_path, until="prepare")
    with using_backends(MethodBackends(nearest_time=_nearest_b)):
        with pytest.raises(ValueError, match="environment changed"):
            runner.run(config, tmp_path, until="prepare")
