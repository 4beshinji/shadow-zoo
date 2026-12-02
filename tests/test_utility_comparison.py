"""Finite predeclared S02-W02 oracles; do not collect before source-bound grant."""

import copy
import hashlib
import json
from pathlib import Path

import pytest
from shadow_zoo import artifacts, study_contract
from shadow_zoo import utility_comparison as uc

_FIXTURE_PATH = Path(__file__).with_name("utility_comparison_fixtures.py")
_FIXTURE_BYTES = _FIXTURE_PATH.read_bytes()
assert (
    hashlib.sha256(_FIXTURE_BYTES).hexdigest()
    == "1e9747fa96334b5b8dfc5097ee1a06dd6db81b976ffa1d9afe26a5fcfd9194b2"
)
_FIXTURE_NAMESPACE = {"__name__": "s02_synthetic_saved_inputs", "__file__": str(_FIXTURE_PATH)}
exec(compile(_FIXTURE_BYTES, str(_FIXTURE_PATH), "exec", dont_inherit=True), _FIXTURE_NAMESPACE)
FIXTURES = _FIXTURE_NAMESPACE["build_fixtures"]()


def case(name):
    value = copy.deepcopy(FIXTURES[name])
    return value["manifest"], {
        key: bytes.fromhex(raw) for key, raw in value["captured_sources_hex"].items()
    }


def report(name):
    manifest, sources = case(name)
    return uc.summarize_comparison(manifest, captured_sources=sources)


def effect(value, *, common=False, arm=None):
    panel = value["private"]["common_support_auxiliary" if common else "registered"]
    return panel["declared_weighted_contrast"] if arm is None else panel["baseline_contrasts"][arm]


def test_original_population_mean_is_two_point_five():
    value = report("hierarchy.original")
    row = effect(value)
    assert row["value"] == 2.5
    assert [p["value"] for p in row["population_values"]] == [1, 4]
    assert row["interval"]["population_count"] == 2
    assert row["interval"]["outer_component_count"] == 2
    assert value["private"]["registered"]["planned_context_count"] == 3


def test_each_inner_stage_has_its_declared_equal_weight():
    row = effect(report("hierarchy.all_inner_levels"))
    assert [p["value"] for p in row["population_values"]] == [6.25, 0]
    assert row["value"] == 3.125
    assert row["value"] != 3.2


def test_repeated_inner_samples_do_not_inflate_outer_support():
    row = effect(report("hierarchy.repeated_inner_support"))
    assert row["value"] == 2.5
    assert row["interval"]["population_count"] == row["interval"]["outer_component_count"] == 2


def test_maximize_positive_gain_and_minimize_positive_gain_are_distinct():
    assert effect(report("direction.maximize"))["value"] == pytest.approx(0.3)
    assert effect(report("hierarchy.original"))["value"] == 2.5


def test_one_population_has_no_population_interval():
    row = effect(report("support.one_population"))
    assert row["value"] == 1
    assert row["interval"]["value"] is None
    assert row["interval"]["reason"] == "insufficient_support"


@pytest.mark.parametrize("name", ["sources.direct_sharing", "sources.transitive_sharing"])
def test_direct_and_transitive_sharing_use_one_component(name):
    interval = effect(report(name))["interval"]
    assert interval["outer_component_count"] == 1
    assert interval["value"] is None
    assert interval["reason"] == "insufficient_support"


def test_missing_population_does_not_break_a_sharing_path():
    value = report("sources.ineligible_bridge")
    assert effect(value)["value"] is None
    row = effect(value, common=True)
    assert row["value"] == 2.5
    assert row["interval"]["population_count"] == 2
    assert row["interval"]["outer_component_count"] == 1
    assert row["interval"]["value"] is None


@pytest.mark.parametrize("name", ["sources.unknown", "sources.no_independence_evidence"])
def test_unknown_source_or_assumption_keeps_point_but_no_interval(name):
    row = effect(report(name))
    assert row["value"] == 2.5
    assert row["interval"]["value"] is None
    assert row["interval"]["reason"] == "independence_not_established"


def test_unknown_game_unit_keeps_descriptive_point_and_raw_game_uncertainty():
    value = report("sources.unknown_game_cluster_unit")
    assessment = value["private"]["canonical_assessment"]
    assert assessment["point_estimation_allowed"] is True
    assert assessment["descriptive_point_status"] == "eligible_from_declared_bindings"
    assert assessment["population_interval"] is None
    assert all(not row["result"]["comparable"] for row in assessment["game_comparisons"])
    assert all(
        row["result"]["unknown_fields"] == ["independent_cluster_unit"]
        for row in assessment["game_comparisons"]
    )
    assert effect(value)["value"] == 2.5
    assert effect(value)["interval"]["value"] is None
    assert effect(value)["interval"]["reason"] == "independence_not_established"


def test_unequal_component_sizes_keep_equal_population_target():
    row = effect(report("interval.unequal_components"))
    assert row["value"] == pytest.approx(10 / 3)
    assert row["interval"]["value"] == [2.75, 4.5]
    assert row["interval"]["resampling"]["replicate_values"] == pytest.approx(
        [1, 10 / 3, 10 / 3, 8]
    )
    assert row["interval"]["population_count"] == 3
    assert row["interval"]["outer_component_count"] == 2


def test_missing_values_are_retained_and_primary_subset_is_not_promoted():
    value = report("missing.primary_and_auxiliary")
    assert effect(value)["value"] is None
    assert effect(value)["reason"] == "incomplete_registered_support"
    assert effect(value, common=True)["value"] == 1
    assert value["public"]["failed_or_nonfinite_record_count"] == 1
    missing = value["private"]["all_registered_results"][1]["arms"]["selected"]
    assert missing["value"] is None
    assert missing["reason"] == "saved_run_failed"


def test_common_auxiliary_intersects_all_registered_arms():
    value = report("missing.all_arm_common_support")
    assert effect(value, arm="selected")["value"] == 1.5
    assert effect(value, arm="additional")["value"] is None
    assert effect(value, common=True, arm="selected")["value"] == 1
    assert effect(value, common=True, arm="additional")["value"] == 2
    assert value["private"]["common_support_auxiliary"]["retained_context_count"] == 1
    assert value["public"]["registered"]["declared_weighted_contrast"]["value"] == 1.5


def test_measured_zero_has_positive_scored_support():
    value = report("status.measured_zero")
    assert effect(value)["status"] == "computed"
    assert effect(value)["value"] == 0
    row = value["private"]["all_registered_results"][0]["arms"]["selected"]
    assert row["value"] == 0 and row["scored_support"] == 1


@pytest.mark.parametrize(
    "name,support,reason",
    [
        ("status.zero_support", 0, "insufficient_support"),
        ("status.unknown_support", None, "support_not_acquired"),
    ],
)
def test_known_zero_and_unknown_support_remain_distinct(name, support, reason):
    value = report(name)
    row = value["private"]["all_registered_results"][0]["arms"]["selected"]
    assert row["value"] is None and row["scored_support"] == support
    assert row["reason"] == reason
    assert effect(value)["value"] is None


def test_typed_infinity_is_not_missing_zero_or_implementation_failure():
    value = report("status.defined_infinity")
    raw = value["private"]["all_registered_results"][0]["arms"]["selected"]
    assert raw["status"] == "computed" and raw["result_tag"] == "positive_infinity"
    assert raw["value"] is None and raw["reason"] is None
    assert effect(value)["value"] is None
    assert effect(value)["reason"] == "typed_infinite_metric_not_supported_by_finite_mean"


def test_numeric_difference_overflow_is_named_without_changing_inputs():
    row = effect(report("numeric.difference_overflow"))
    assert row["status"] == "numeric_failure" and row["value"] is None
    assert row["reason"] == "binary64_overflow"


def test_unrepresentable_positive_mean_is_not_reported_as_measured_zero():
    row = effect(report("numeric.mean_underflow"))
    assert row["status"] == "numeric_failure" and row["value"] is None
    assert row["reason"] == "binary64_underflow"


@pytest.mark.parametrize(
    "name",
    [
        "identity.fixed_release_S",
        "identity.query_order",
        "identity.metric_direction",
        "identity.role_unit_truth",
        "identity.process_T_difference",
        "identity.metric_unit",
        "identity.truth_binding",
    ],
)
def test_canonical_identity_rejections_are_preserved(name):
    with pytest.raises(study_contract.ComparisonValidationError):
        report(name)


def test_generator_release_treatment_is_not_rejected_as_fixed_S():
    value = report("identity.process_S_treatment")
    assert value["public"]["point_estimation_allowed"] is True
    assert value["public"]["equal_information_ranking"] is False
    assert effect(value)["value"] == 2.5


def test_explicit_generator_knowledge_difference_is_not_equal_information_rank():
    value = report("identity.explicit_knowledge_budget_contrast")
    assert value["public"]["point_estimation_allowed"] is True
    assert value["public"]["equal_information_ranking"] is False
    assert effect(value)["value"] == 2.5


def test_unknown_budget_never_produces_a_numeric_effect():
    value = report("identity.unknown_required_budget")
    assert value["public"]["point_estimation_allowed"] is False
    assert value["public"]["registered"] is None
    assert value["public"]["common_support_auxiliary"] is None
    assert value["private"]["canonical_assessment"]["unknown_fields"]


@pytest.mark.parametrize(
    "name,reason",
    [
        ("identity.duplicate_cell_or_query", "duplicate_identity"),
        ("numeric.lossy_integer", "lossy_native_integer"),
        ("numeric.nonfinite_or_bool", "invalid_numeric_value"),
        ("source.hash_or_size", "source_hash_mismatch"),
        ("source.size_mismatch", "source_size_mismatch"),
        ("source.strict_JSON", "invalid_saved_metric_JSON"),
        ("source.overflow_JSON", "invalid_saved_metric_JSON"),
    ],
)
def test_adapter_and_byte_guard_refusals(name, reason):
    with pytest.raises(uc.UtilityComparisonError) as error:
        report(name)
    assert error.value.reason_code == reason


@pytest.mark.parametrize("name", ["hierarchy.original", "sources.unknown_game_cluster_unit"])
def test_only_one_canonical_call_and_assessment_is_detached(monkeypatch, name):
    original = study_contract.validate_comparisons
    calls = []

    def observed(*args, **kwargs):
        result = original(*args, **kwargs)
        calls.append(copy.deepcopy(result))
        return result

    monkeypatch.setattr(study_contract, "validate_comparisons", observed)
    value = report(name)
    assert len(calls) == 1
    assert value["private"]["canonical_assessment"] == calls[0]["assessments"][0]
    value["private"]["canonical_assessment"]["reason_codes"].append("caller-mutated")
    assert "caller-mutated" not in calls[0]["assessments"][0]["reason_codes"]


def test_unknown_population_roster_never_becomes_measured_zero():
    value = report("support.zero_population")
    panel = value["private"]["registered"]
    assert panel is None or panel["declared_weighted_contrast"]["value"] is None


def test_source_hashes_and_versioned_derivation_recompute_without_refit():
    manifest, sources = case("source.derived_version")
    before_manifest, before_sources = copy.deepcopy(manifest), dict(sources)
    value = uc.summarize_comparison(manifest, captured_sources=sources)
    assert manifest == before_manifest and sources == before_sources
    assert value["schema_version"] == uc.REPORT_VERSION
    assert value["manifest_sha256"] == artifacts.fingerprint(manifest)
    assert value["derivation_id"] == "derived.source.derived_version"
    for reference in value["parent_source_refs"]:
        raw = sources[reference["sha256"]]
        assert hashlib.sha256(raw).hexdigest() == reference["sha256"]
        assert len(raw) == reference["bytes"]


def test_public_projection_has_no_private_linkage_or_resampling_transcript():
    value = report("projection.private_graph")
    raw = artifacts.json_bytes(value["public"]).decode()
    for private in (
        "p0",
        "p1",
        "source.p0",
        "source.p1",
        "p0.f0.s0.q0",
        "replicate_values",
        "projected_components",
    ):
        assert private not in raw
    assert "query_context_id" not in raw and "prediction_ref" not in raw


def test_explicit_random_seed_receipt_is_reproducible():
    first = effect(report("interval.random_deterministic"))["interval"]["resampling"]
    second = effect(report("interval.random_deterministic"))["interval"]["resampling"]
    assert first["seed"] == 11 and first["draws"] == 32
    assert first["index_matrix_sha256"] == second["index_matrix_sha256"]


def test_resource_refusal_preserves_point_and_next_execution_condition():
    row = effect(report("interval.resource_condition"))
    assert row["value"] == 2.5
    assert row["interval"]["status"] == "not_run"
    assert row["interval"]["reason"] == "resampling_allocation_budget"
    assert row["interval"]["next_condition"]


def tree(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def test_new_public_artifact_preserves_entire_saved_source_tree(tmp_path):
    manifest, sources = case("writer.new_destination")
    value = uc.summarize_comparison(manifest, captured_sources=sources)
    root = tmp_path / "old-run"
    root.mkdir()
    for reference in value["parent_source_refs"]:
        path = root / reference["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(sources[reference["sha256"]])
    before = tree(root)
    output = tmp_path / "new-versioned-report.json"
    receipt = uc.write_derived_comparison(output, value, source_roots=[root])
    assert tree(root) == before
    raw = output.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == receipt["sha256"]
    saved = json.loads(raw)
    assert saved["schema_version"] == uc.REPORT_VERSION
    assert "private" not in saved and "parent_source_refs" not in saved
    with pytest.raises(uc.UtilityComparisonError):
        uc.write_derived_comparison(output, value, source_roots=[root])
    assert output.read_bytes() == raw and tree(root) == before


@pytest.mark.parametrize("mode", ["inside", "ancestor", "symlink", "extra_public_field"])
def test_writer_refusals_make_no_source_change(tmp_path, mode):
    value = report("writer.new_destination")
    root = tmp_path / "old-run"
    root.mkdir()
    (root / "keep").write_bytes(b"frozen")
    output = tmp_path / "new.json"
    if mode == "inside":
        output = root / "new.json"
    elif mode == "ancestor":
        output = tmp_path
    elif mode == "symlink":
        link = tmp_path / "alias"
        link.symlink_to(root, target_is_directory=True)
        output = link / "new.json"
    else:
        value["public"]["raw_truth"] = [1, 0]
    before = tree(root)
    with pytest.raises(uc.UtilityComparisonError):
        uc.write_derived_comparison(output, value, source_roots=[root])
    assert tree(root) == before


def test_population_missing_reasons_do_not_leak_from_another_population():
    value = report("missing.failed_and_other_population_infinity")
    registered = value["private"]["registered"]
    rows = [
        registered["absolute"]["selected"],
        registered["baseline_contrasts"]["selected"],
        registered["declared_weighted_contrast"],
    ]
    for row in rows:
        assert row["value"] is None
        assert row["reason"] == "typed_infinite_metric_not_supported_by_finite_mean"
        assert [p["reason"] for p in row["population_values"]] == [
            "incomplete_registered_support",
            "typed_infinite_metric_not_supported_by_finite_mean",
        ]
    raw = value["private"]["all_registered_results"]
    assert raw[0]["arms"]["selected"]["reason"] == "saved_run_failed"
    assert raw[1]["arms"]["selected"]["status"] == "computed"
    assert raw[1]["arms"]["selected"]["result_tag"] == "positive_infinity"


def test_mixed_subnormal_percentile_endpoint_uses_binary64_rounding():
    row = effect(report("interval.mixed_subnormal_endpoint"))
    assert row["value"] == 5e-324
    interval = row["interval"]
    assert interval["status"] == "computed" and interval["reason"] is None
    assert interval["resampling"]["replicate_values"] == [
        -5e-324,
        5e-324,
        5e-324,
        1.5e-323,
    ]
    assert interval["value"] == [0.0, 1e-323]
