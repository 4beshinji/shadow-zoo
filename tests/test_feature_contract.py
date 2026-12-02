"""AA02 literal semantic fixtures; no fitted learner or live dataset is required."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import feature_contract as facade
from shadow_zoo.feature_contracts import (
    ContractMismatch,
    FeatureBatch,
    FeatureContract,
    FeatureDefinition,
    OutputContract,
    ScoreSemantics,
    SourceDefinition,
    parameter_digest,
    validate_head_roster,
)


def contract(dtype="float64"):
    return FeatureContract(
        methods=(
            FeatureDefinition("a_score", "a", SourceDefinition("a-rev1", "a" * 64),
                              ScoreSemantics("membership", "indicator", "log_ratio",
                                             "higher_is_positive", "identity", "raw_score"),
                              parameter_digest({"bandwidth": 0.5})),
            FeatureDefinition("b_score", "b", SourceDefinition("b-rev1", "b" * 64),
                              ScoreSemantics("membership", "indicator", "distance",
                                             "lower_is_positive", "identity", "raw_score"),
                              parameter_digest({"metric": "euclidean"})),
        ),
        descriptor_names=("a:mean", "a:std", "b:mean", "b:std"),
        source=SourceDefinition("visible-score-assembly-v1", "c" * 64),
        preprocessing_policy="standardize_from_permitted_fit-v1",
        preprocessing_state_sha256="d" * 64,
        dtype=dtype, feature_dimension=2, descriptor_dimension=4,
    )


def batch(spec=None):
    spec = spec or contract()
    return FeatureBatch(spec, np.array([[1, 10], [2, 20]], dtype=spec.dtype),
                        np.array([0.25, 0.5, 3.0, 4.0], dtype=spec.dtype))


def test_canonical_facade_identity_and_declared_order():
    assert facade.FeatureContract is FeatureContract
    assert facade.FeatureBatch is FeatureBatch
    assert facade.OutputContract is OutputContract
    spec = contract()
    assert spec.feature_names == ("a_score", "b_score")
    assert spec.descriptor_names == ("a:mean", "a:std", "b:mean", "b:std")
    x, d = batch(spec).verify_binding(contract())
    np.testing.assert_array_equal(x, [[1, 10], [2, 20]])
    np.testing.assert_array_equal(d, [0.25, 0.5, 3, 4])
    assert len(spec.semantic_sha256) == len(spec.binding_sha256) == 64


def changed_contract(case):
    spec = contract()
    if case == "order":
        return replace(spec, methods=spec.methods[::-1],
                       descriptor_names=("b:mean", "b:std", "a:mean", "a:std"))
    if case == "source":
        return replace(spec, methods=(replace(spec.methods[0], source=SourceDefinition(
            "a-rev2", "e" * 64)), spec.methods[1]))
    if case == "parameter":
        return replace(spec, methods=(replace(spec.methods[0], parameter_sha256=parameter_digest(
            {"bandwidth": 1.0})), spec.methods[1]))
    if case == "preprocessing":
        return replace(spec, preprocessing_state_sha256="e" * 64)
    if case == "target_unit":
        return replace(spec, methods=(replace(spec.methods[0], score=replace(
            spec.methods[0].score, target_unit="percent")), spec.methods[1]))
    if case == "dtype":
        return replace(spec, dtype="float32")
    if case == "assembly_source":
        return replace(spec, source=SourceDefinition("visible-score-assembly-v2", "e" * 64))
    raise AssertionError(case)


@pytest.mark.parametrize("case,field", [
    ("order", "feature.methods"), ("source", "feature.methods"),
    ("parameter", "feature.methods"),
    ("preprocessing", "feature.preprocessing_state_sha256"),
    ("target_unit", "feature.methods"), ("dtype", "feature.dtype"),
    ("assembly_source", "feature.source"),
])
def test_same_shape_mismatch_stops_before_consumer(case, field):
    calls = []
    observed = batch(changed_contract(case))
    with pytest.raises(ContractMismatch, match=field):
        x, descriptor = observed.verify_binding(contract())
        calls.append((x, descriptor))
    assert calls == []
    assert observed._features.shape == (2, 2)
    assert observed._descriptor.shape == (4,)


def test_new_world_semantics_and_binding_are_separate():
    old, new = contract(), changed_contract("preprocessing")
    assert old.semantic_sha256 == new.semantic_sha256
    assert old.binding_sha256 != new.binding_sha256
    new.verify_semantics(old)
    batch(new).verify_binding(new)  # trusted expected state for the legitimate NEW world
    with pytest.raises(ContractMismatch, match="preprocessing_state"):
        batch(new).verify_binding(old)
    assert changed_contract("source").semantic_sha256 != old.semantic_sha256


def test_named_conversion_is_explicit_ordered_and_does_not_cast():
    spec = contract()
    frame = pd.DataFrame({"b_score": [10.0, 20.0], "a_score": [1.0, 2.0]})
    desc = pd.Series({"b:std": 4.0, "a:std": 0.5, "b:mean": 3.0, "a:mean": 0.25})
    x, d = FeatureBatch.from_named_tables(spec, frame, desc, expected=spec).verify_binding(spec)
    np.testing.assert_array_equal(x, [[1, 10], [2, 20]])
    np.testing.assert_array_equal(d, [0.25, 0.5, 3, 4])
    np.testing.assert_array_equal(frame.columns, ["b_score", "a_score"])
    with pytest.raises(ContractMismatch, match="dtype"):
        FeatureBatch.from_named_tables(contract("float32"), frame, desc,
                                       expected=contract("float32"))
    with pytest.raises(ContractMismatch, match="feature.methods"):
        FeatureBatch.from_named_tables(changed_contract("order"), frame, desc, expected=spec)


@pytest.mark.parametrize("bad", ["extra", "missing", "duplicate"])
def test_named_tables_reject_ambiguous_columns(bad):
    spec = contract()
    frame = pd.DataFrame({"a_score": [1.0], "b_score": [2.0]})
    if bad == "extra":
        frame["truth"] = 1.0
    elif bad == "missing":
        frame = frame.drop(columns="a_score")
    else:
        frame.columns = ["a_score", "a_score"]
    desc = pd.Series([1.0, 2.0, 3.0, 4.0], index=spec.descriptor_names)
    with pytest.raises(ContractMismatch, match="batch.feature_names"):
        FeatureBatch.from_named_tables(spec, frame, desc, expected=spec)


def test_named_descriptor_duplicate_or_missing_is_rejected():
    spec = contract()
    frame = pd.DataFrame({"a_score": [1.0], "b_score": [2.0]})
    for names in [("a:mean", "a:std", "b:mean"), ("a:mean",) * 4]:
        desc = pd.Series(np.ones(len(names)), index=names)
        with pytest.raises(ContractMismatch, match="batch.descriptor_names"):
            FeatureBatch.from_named_tables(spec, frame, desc, expected=spec)


def test_owned_arrays_have_no_mutable_caller_alias():
    spec = contract()
    x, d = np.ones((2, 2)), np.ones(4)
    result = FeatureBatch(spec, x, d)
    x[:] = 999
    d[:] = 999
    got, descriptor = result.verify_binding(spec)
    np.testing.assert_array_equal(got, np.ones((2, 2)))
    np.testing.assert_array_equal(descriptor, np.ones(4))
    for array in (got, descriptor):
        with pytest.raises(ValueError):
            array.setflags(write=True)


@pytest.mark.parametrize("x,d,field", [
    (np.ones(2), np.ones(4), "features.ndim"),
    (np.ones((2, 3)), np.ones(4), "features.dimension"),
    (np.ones((2, 2)), np.ones(3), "descriptor.dimension"),
    (np.ones((2, 2), dtype=np.int64), np.ones(4), "features.dtype"),
    (np.array([[np.nan, 1.0]]), np.ones(4), "features.finite"),
    (np.ones((2, 2)), np.array([1.0, 2.0, np.inf, 4.0]), "descriptor.finite"),
])
def test_batch_shape_dtype_and_finite_values(x, d, field):
    with pytest.raises(ContractMismatch, match=field):
        FeatureBatch(contract(), x, d)


def test_logistic_and_selected_output_keep_distinct_meaning():
    logistic = OutputContract.logistic()
    assert logistic.score == ScoreSemantics("membership", "membership_indicator", "1",
                                           "higher_is_positive", "expit", "probability")
    assert logistic.class_order == (0, 1)
    assert logistic.positive_class == 1 and logistic.value_range == (0.0, 1.0)
    selected = OutputContract.selector(contract(), "b_score")
    assert selected.kind == "selected_score"
    assert selected.score.unit == "distance"
    assert selected.score.direction == "lower_is_positive"
    assert selected.score.link == "identity" and selected.score.scale == "raw_score"
    assert selected.tie_rule == "first_declared_feature"
    assert selected.value_range is None
    assert selected.source_feature_id == "b_score"
    selected.verify_binding(OutputContract.selector(contract(), "b_score"))
    with pytest.raises(ContractMismatch, match="output.kind"):
        selected.verify_binding(logistic)
    with pytest.raises(ContractMismatch, match="output.score"):
        changed = replace(selected, score=replace(selected.score, target_unit="years"))
        changed.verify_binding(selected)
    with pytest.raises(ContractMismatch, match="source_feature_id"):
        OutputContract.selector(contract(), "unknown")
    with pytest.raises(ContractMismatch, match="tie_rule"):
        replace(selected, tie_rule="last")


def test_head_roster_is_independent_and_metadata_is_data_only():
    expected = ("member", "control")
    heads = {"member": object(), "control": object(), "__metadata__": {"revision": 1}}
    validate_head_roster(heads, expected)
    for bad in [{**heads, "rogue": object()}, {"member": object()},
                {**heads, "__metadata__": {"hidden_head": object()}},
                {**heads, "__metadata__": {"nan": float("nan")}}]:
        with pytest.raises(ContractMismatch):
            validate_head_roster(bad, expected)
    with pytest.raises(ContractMismatch, match="heads.expected"):
        validate_head_roster(heads, ("member", "member"))


def test_contract_rejects_invalid_roster_version_and_dimensions():
    spec = contract()
    for changes in [{"descriptor_names": ("a:std", "a:mean", "b:mean", "b:std")},
                    {"methods": (spec.methods[0], spec.methods[0])},
                    {"schema_version": "unknown"}, {"feature_dimension": True},
                    {"descriptor_dimension": 3}, {"dtype": "object"},
                    {"preprocessing_state_sha256": "unknown"}]:
        with pytest.raises(ContractMismatch):
            replace(spec, **changes)
    with pytest.raises(TypeError):
        FeatureContract(**{**spec.__dict__, "unknown_field": True})
    with pytest.raises(ContractMismatch):
        replace(OutputContract.logistic(), positive_class=True)


def test_canonical_parameter_types_zero_and_invalid_metadata():
    assert parameter_digest({"x": 1}) != parameter_digest({"x": 1.0})
    assert parameter_digest({"x": -0.0}) == parameter_digest({"x": 0.0})
    assert parameter_digest({"a": 1, "b": 2}) == parameter_digest({"b": 2, "a": 1})
    for parameters in [{"x": 2**53}, {"x": float("nan")}, {"x": object()}, {1: "x"}, {"x": (1, 2)}]:
        with pytest.raises(ContractMismatch):
            parameter_digest(parameters)
    cycle = {}
    cycle["self"] = cycle
    with pytest.raises(ContractMismatch, match="cycle"):
        parameter_digest(cycle)
    with pytest.raises(ContractMismatch):
        validate_head_roster({"h": object(), "__metadata__": cycle}, ("h",))
    with pytest.raises(ContractMismatch):
        replace(OutputContract.logistic(), value_range=(False, True))
    negative_zero = replace(OutputContract.logistic(), value_range=(-0.0, 1.0))
    negative_zero.verify_binding(OutputContract.logistic())
    assert negative_zero.binding_sha256 == OutputContract.logistic().binding_sha256
