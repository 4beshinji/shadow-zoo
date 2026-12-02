"""Hand oracles for opt-in support; no model, workflow or threshold fitting."""

import copy

import numpy as np
import pytest
from shadow_zoo import attribute, attribute_evaluation, generalization, groups, runner
from shadow_zoo import metric_support as support


def identity(index=0, *, population="p", release=None, role="member", target=None):
    return {
        "episode": f"episode-{index}", "fold": index,
        "release": f"release-{index}" if release is None else release,
        "population": population, "family": "family", "method": "method",
        "role": role, "target": target, "condition": None, "pair_identity": f"pair-{index}",
    }


def source(pointer="/0"):
    return {"artifact": {"path": "evaluation-metrics.json", "sha256": "a" * 64,
                         "bytes": 100}, "pointer": pointer}


def leaf(index, positives, count, *, role="member", population="p", queries=None,
         grouped=False, record_count=None):
    if queries is None:
        queries = [f"q-{i}" for i in range(count)]
    metrics = {f"{role}_support": count, f"{role}_positives": positives,
               f"{role}_rate": positives / count if count else None}
    result = runner.describe_membership_support_v2(
        metrics, identity=identity(index, role=role, population=population), grouped=grouped,
        record_count=len(queries) if record_count is None else record_count,
        query_ids=queries, query_scope="fixture-source", source_ref=source(f"/{index}"),
    )
    return result


def test_equal_fold_and_requested_pool_are_distinct_and_preserve_legacy_value():
    leaves = [leaf(0, 2, 2), leaf(1, 0, 8)]
    original_summary = {"mean_tpr": 0.5}
    before = copy.deepcopy(original_summary)
    descriptor = runner.describe_fold_aggregation_v2(
        leaves, metric="tpr", observed_value=original_summary["mean_tpr"],
        summary_source_ref=source("/summaries/0/mean_tpr"),
    )
    assert descriptor["value"] == 0.5
    assert support.requested_pooled_rate(leaves, metric="tpr") is None
    pooled = support.requested_pooled_rate(leaves, metric="tpr", requested=True)
    assert pooled["value"] == 0.2
    assert pooled["numerator"] == 2 and pooled["denominator"] == 10
    assert pooled["metric_id"] != descriptor["metric_id"]
    assert original_summary == before
    assert [(w["numerator"], w["denominator"]) for w in descriptor["weights"]] == [(1, 2)] * 2


def test_metadata_copies_original_summary_instead_of_reimplementing_reducer():
    leaves = [leaf(0, 2, 2), leaf(1, 0, 8)]
    value = 0.5000000000000001
    result = runner.describe_fold_aggregation_v2(
        leaves, metric="tpr", observed_value=value, summary_source_ref=source(),
    )
    assert result["value"] == value
    assert result["value_origin"] == "caller_supplied_existing_summary_not_recomputed"


def test_old_report_values_threshold_and_truth_reads_are_unchanged_by_opt_in(
    tmp_path, monkeypatch,
):
    """Use the real old score reducer with synthetic sealed-I/O stubs, no method."""
    episodes, records, documents = [], [], {}
    reads, saved = [], {}
    for fold, n in enumerate([2, 8]):
        truth_name, prediction_name = f"truth{fold}.json", f"prediction{fold}.json"
        queries = [f"f{fold}-q{i}" for i in range(n + 2)]
        episodes.append({"id": f"e{fold}", "fold": fold, "split": "evaluation",
                         "leaves": [None, None, None, {"path": truth_name}],
                         "query_ids": queries, "source_ids": queries})
        records.append({"episode": f"e{fold}", "family": "family",
                        "prediction": {"path": prediction_name}})
        documents[truth_name] = {"query_ids": queries, "labels": [1] * n + [0] * 2,
                                 "rare": [False] * (n + 2)}
        documents[prediction_name] = {"scores": {
            "method": ([1.0] * n if fold == 0 else [0.0] * n) + [0.0] * 2,
        }}
    calibration = {"prediction_seal": {"path": "predict-seal.json"},
                   "thresholds": [{"family": "family", "method": "method", "threshold": 0.5}],
                   "fit_selected": "method"}
    plan = {"config": {"schema_version": "fixture-v1", "generator": {"outputs": ["family"]},
                        "attack": {"outputs": ["method"]}, "baseline": "method"},
            "episodes": episodes, "isolation": "trusted"}

    def read_document(_root, record):
        reads.append(record["path"])
        return copy.deepcopy(documents[record["path"]])

    def save(_root, name, value):
        saved[name] = copy.deepcopy(value)
        return {"path": name}

    monkeypatch.setattr(runner, "_verified_predictions", lambda *_: {"records": records})
    monkeypatch.setattr(runner, "_read_seal", lambda *_: copy.deepcopy(calibration))
    monkeypatch.setattr(runner, "_save", save)
    monkeypatch.setattr(runner, "_seal", save)
    monkeypatch.setattr(runner.store, "verify", lambda *_: None)
    monkeypatch.setattr(runner.store, "reference", lambda path, _root: {"path": path.name})
    monkeypatch.setattr(runner.store, "read_json", lambda *_: {"path": "plan.lock.json"})
    monkeypatch.setattr(runner.store, "verified_json", read_document)
    report = runner.score(tmp_path, plan)
    old_report = copy.deepcopy(report)
    old_reads, old_calibration = list(reads), copy.deepcopy(calibration)
    leaves = []
    for row in saved["evaluation-metrics.json"]:
        fold = row["fold"]
        queries = documents[f"truth{fold}.json"]["query_ids"][:-2]
        leaves.append(runner.describe_membership_support_v2(
            row, identity=identity(fold), grouped=False, record_count=len(queries),
            query_ids=queries, query_scope="fixture", source_ref=source(f"/{fold}"),
        ))
    descriptor = runner.describe_fold_aggregation_v2(
        leaves, metric="tpr", observed_value=report["summaries"][0]["mean_tpr"],
        summary_source_ref=source("/summaries/0/mean_tpr"),
    )
    assert descriptor["value"] == report["summaries"][0]["mean_tpr"] == 0.5
    assert report == old_report
    assert reads == old_reads
    assert calibration == old_calibration
    assert support.requested_pooled_rate(leaves, metric="tpr", requested=True)["value"] == 0.2


def test_query_repetition_does_not_increase_unique_or_declared_populations():
    leaves = [leaf(i, 1, 2) for i in range(4)]
    result = runner.describe_fold_aggregation_v2(
        leaves, metric="tpr", observed_value=0.5, summary_source_ref=source(),
    )
    assert result["support"]["extended_scores"] == 8
    assert result["support"]["releases"] == 4
    assert result["support"]["unique_queries"] == 2
    assert result["support"]["declared_populations"] == 1
    assert result["independence_established"] is False
    assert "q-0" not in str(result)


def test_query_scope_prevents_accidental_deduplication_of_unrelated_rosters():
    a = leaf(0, 1, 2)
    b = support.describe_leaf(
        {"tpr": 0.5}, identity=identity(1), unit="record", count=2, record_count=2,
        query_ids=["q-0", "q-1"], query_scope="another-source", source_ref=source("/1"),
        weighting="equal_record", numerator=1,
    )
    assert support.describe_aggregation(
        [a, b], metric="tpr", observed_value=0.5, policy="equal_fold", summary_source_ref=source(),
    )["support"]["unique_queries"] == 4


@pytest.mark.parametrize("numeric", [False, True])
def test_unequal_group_denominator_and_original_formula_are_preserved(numeric):
    ids = ["large"] * 9 + ["small"]
    predictions = np.array([0.0] * 9 + [2.0]) if numeric else np.array(["a"] * 10)
    targets = np.zeros(10) if numeric else np.array(["a"] * 9 + ["b"])
    metrics = groups.attribute_metrics(predictions, targets, ids, numeric)
    original = copy.deepcopy(metrics)
    result = groups.describe_attribute_support_v2(
        metrics, identity=identity(target="target"), numeric=numeric,
        query_ids=[f"r-{i}" for i in range(10)], query_scope="source", source_ref=source(),
    )
    assert metrics == original
    assert result["support"]["unit"] == "group"
    assert result["support"]["count"] == 2
    assert result["support"]["record_count"] == 10
    assert result["numerator"] is None
    if numeric:
        assert result["metrics"] == {"mae": 1.0, "rmse": pytest.approx(np.sqrt(2))}
        assert "sqrt_group_mean" in result["metric_formulas"]["rmse"]
    else:
        assert result["metrics"]["accuracy"] == 0.5
        assert result["record_correct_metadata"] == 9
        with pytest.raises(support.MetricSupportError, match="numerator_not_available"):
            support.requested_pooled_rate([result], metric="accuracy", requested=True)


@pytest.mark.parametrize("numeric", [False, True])
@pytest.mark.parametrize("grouped", [False, True])
@pytest.mark.parametrize("role", ["member", "nonmember", "rare_member", "rare_nonmember"])
def test_all_point_task_role_settings_keep_old_leaf_values(numeric, grouped, role):
    predicted, actual = (np.array([1.0, 3.0]), np.zeros(2)) if numeric else (
        np.array(["a", "a"]), np.array(["a", "b"]),
    )
    metrics = (groups.attribute_metrics(predicted, actual, ["g0", "g1"], numeric)
               if grouped else attribute.attribute_metrics(predicted, actual, numeric))
    old = copy.deepcopy(metrics)
    result = attribute_evaluation.describe_attribute_support_v2(
        metrics, identity=identity(role=role, target="target"), numeric=numeric, grouped=grouped,
        query_ids=["r0", "r1"], query_scope="source", source_ref=source(),
    )
    for name, value in result["metrics"].items():
        assert value == old[name]
    assert metrics == old
    assert result["identity"]["role"] == role


def test_group_mia_uses_group_counts_and_record_query_roster():
    result = leaf(0, 1, 2, grouped=True, queries=[f"r{i}" for i in range(102)])
    assert result["support"]["count"] == 2
    assert result["support"]["record_count"] == 102
    assert result["support"]["unique_queries"] == 102
    assert result["support"]["extended_scores"] == 2


def test_population_release_weights_differ_from_calibration_mixture_without_changing_it():
    leaves = [leaf(0, 1, 5, role="nonmember", population="p0")]
    leaves += [leaf(i, 4, 5, role="nonmember", population="p1") for i in range(1, 4)]
    descriptor = generalization.describe_population_aggregation_v2(
        leaves, metric="fpr", observed_value=0.5, summary_source_ref=source(),
    )
    weights = {item["leaf_key"]: item for item in descriptor["weights"]}
    assert weights[leaves[0]["leaf_key"]]["denominator"] == 2
    assert all(weights[item["leaf_key"]]["denominator"] == 6 for item in leaves[1:])
    mixture = generalization.describe_calibration_support_v2(leaves)
    assert [(p["release_count"], p["mixture_weight"]) for p in mixture["population_mixture"]] == [
        (1, 0.25), (3, 0.75),
    ]
    assert mixture["support"]["unique_queries"] == 5
    assert mixture["support"]["declared_populations"] == 2
    assert mixture["threshold_recomputed"] is False
    assert mixture["population_reweighting_applied"] is False


def test_population_summary_binds_the_unchanged_existing_reducer_value():
    rows = []
    leaves = []
    for i, (population, positives) in enumerate([("p0", 1), ("p1", 4), ("p1", 4), ("p1", 4)]):
        for arm in generalization.ARMS:
            rows.append({"transfer_axis": "axis", "family": "family", "population": population,
                         "arm": arm, "auc": positives / 5, "tpr": positives / 5,
                         "fpr": positives / 5})
        leaves.append(leaf(i, positives, 5, population=population))
    config = {"seed": 42, "statistics": {"bootstrap_draws": 8, "confidence": 0.95,
              "minimum_clusters": 2, "maximum_interval_width": 1.0}}
    original = generalization.paired_summary(rows, config)
    before = copy.deepcopy(original)
    descriptor = generalization.describe_population_aggregation_v2(
        leaves, metric="tpr", observed_value=original[0]["contrasts"]["tpr"]["mean"],
        summary_source_ref=source(),
    )
    assert descriptor["value"] == pytest.approx(0.5)
    assert descriptor["value"] == original[0]["contrasts"]["tpr"]["mean"]
    assert descriptor["value"] != pytest.approx(0.65)
    assert original == before
    assert "interval" not in descriptor
    assert descriptor == generalization.describe_population_aggregation_v2(
        list(reversed(leaves)), metric="tpr", observed_value=descriptor["value"],
        summary_source_ref=source(),
    )


def test_class_pair_support_is_not_a_tp_denominator_or_metric_unit_equality():
    descriptor = support.describe_leaf(
        {"auc": 0.7}, identity=identity(), unit="class_pair", count=12, record_count=7,
        query_ids=[f"q{i}" for i in range(7)], query_scope="source", source_ref=source(),
        weighting="strict_win_plus_half_tie_class_pairs", extended_scores=7,
    )
    assert descriptor["support"]["count"] == 12
    assert descriptor["support"]["record_count"] == 7
    assert descriptor["numerator"] is None


def test_support_validation_detaches_and_keeps_declared_population_evidence_separate():
    value = leaf(0, 1, 2)["support"]
    value["independence_evidence_ref"] = "evidence-id"
    result = support.validate_support(value)
    result["count"] = 100
    assert value["count"] == 2
    assert value["declared_populations"] == 1
    assert "independent_population_count" not in value


@pytest.mark.parametrize("field,value", [
    ("count", True), ("record_count", -1), ("unique_queries", 1.5),
    ("releases", float("nan")), ("declared_populations", "2"),
    ("independence_evidence_ref", {}), ("unit", "proportion"),
])
def test_invalid_typed_support_is_rejected(field, value):
    data = leaf(0, 1, 2)["support"]
    data[field] = value
    with pytest.raises(support.MetricSupportError):
        support.validate_support(data)


def test_missing_counts_need_reason_and_are_not_replaced_with_zero():
    data = leaf(0, 1, 2)["support"]
    data["unique_queries"] = None
    with pytest.raises(support.MetricSupportError, match="missing_unavailable_reason"):
        support.validate_support(data)
    data["unavailable_reason"] = "query_roster_missing"
    assert support.validate_support(data)["unique_queries"] is None


def test_missing_population_identity_is_not_invented_or_accepted_for_population_mean():
    item = leaf(0, 1, 2, population=None)
    assert item["support"]["declared_populations"] is None
    assert "population_identity_not_recorded" in item["support"]["unavailable_reason"]
    with pytest.raises(support.MetricSupportError, match="identity_not_recorded"):
        generalization.describe_population_aggregation_v2(
            [item], metric="tpr", observed_value=0.5, summary_source_ref=source(),
        )


def test_zero_support_pool_is_null_and_coverage_retains_missing_leaf():
    item = leaf(0, 0, 0)
    pooled = support.requested_pooled_rate([item], metric="tpr", requested=True)
    assert pooled["value"] is None and pooled["unavailable_reason"] == "zero_support"
    descriptor = runner.describe_fold_aggregation_v2(
        [item], metric="tpr", observed_value=None, summary_source_ref=source(),
    )
    assert descriptor["coverage"] == {"requested": 1, "non_null": 0}


def test_duplicate_leaf_and_mismatched_roles_are_rejected():
    a = leaf(0, 1, 2)
    with pytest.raises(support.MetricSupportError, match="duplicate_leaf_key"):
        runner.describe_fold_aggregation_v2(
            [a, a], metric="tpr", observed_value=0.5, summary_source_ref=source(),
        )
    b = leaf(1, 1, 2, role="nonmember")
    with pytest.raises(support.MetricSupportError):
        runner.describe_fold_aggregation_v2(
            [a, b], metric="tpr", observed_value=0.5, summary_source_ref=source(),
        )


def test_descriptor_inputs_and_outputs_do_not_mutate_old_leaves():
    leaves = [leaf(0, 1, 2), leaf(1, 1, 2)]
    old = copy.deepcopy(leaves)
    result = runner.describe_fold_aggregation_v2(
        leaves, metric="tpr", observed_value=0.5, summary_source_ref=source(),
    )
    result["leaf_values"][0]["identity"]["role"] = "changed"
    assert leaves == old


@pytest.mark.parametrize("unit,alias", [
    ("release", "releases"), ("population", "declared_populations"),
])
@pytest.mark.parametrize("count,alias_count,reason,reject", [
    (2, 1, None, True),
    (2, 2, None, False),
    (None, 2, "legacy_identity_or_count_not_recorded", False),
    (2, None, "legacy_identity_or_count_not_recorded", False),
    (0, 0, None, False),
    (0, 1, None, True),
])
def test_known_unit_counter_alias_matches_and_unknown_remains_unknown(
    unit, alias, count, alias_count, reason, reject,
):
    """The12 independent preoracle boundary cases, without inferring any counts."""
    value = {
        "unit": unit, "count": count, "record_count": 5, "unique_queries": 5,
        "extended_scores": 5, "releases": 2, "declared_populations": 2,
        "independence_evidence_ref": "declared-evidence-id", "unavailable_reason": reason,
    }
    value[alias] = alias_count
    before = copy.deepcopy(value)
    if reject:
        with pytest.raises(support.MetricSupportError) as caught:
            support.validate_support(value)
        assert caught.value.reason == "unit_count_mismatch"
        assert caught.value.field == alias
    else:
        result = support.validate_support(value)
        assert result == before
        assert result["count"] is None if count is None else result["count"] == count
        assert result[alias] is None if alias_count is None else result[alias] == alias_count
        assert "independent_population_count" not in result
        assert "independence_established" not in result
        result["count"] = 100
    assert value == before


@pytest.mark.parametrize("unit,count,records,releases,populations", [
    ("group", 2, 10, 12, 3),
    ("class_pair", 6, 5, 2, 2),
])
def test_release_population_alias_checks_do_not_reinterpret_other_units(
    unit, count, records, releases, populations,
):
    """Count keeps its actual unit; group and class-pair controls stay unchanged."""
    value = {
        "unit": unit, "count": count, "record_count": records, "unique_queries": records,
        "extended_scores": records, "releases": releases,
        "declared_populations": populations, "independence_evidence_ref": None,
        "unavailable_reason": None,
    }
    assert support.validate_support(value) == value


def _fold_unit_contract_payload(count, releases, reason):
    return {
        "unit": "fold", "count": count, "record_count": 10, "unique_queries": 10,
        "extended_scores": 10, "releases": releases, "declared_populations": 3,
        "independence_evidence_ref": None, "unavailable_reason": reason,
    }


@pytest.mark.parametrize("count,releases,reason", [
    (2, 1, None),
    (0, 5, None),
    (None, 1, "fold_count_not_recorded"),
    (2, None, "release_identity_not_recorded"),
])
def test_fold_unit_contract_accepts_fold_count_separate_from_releases(count, releases, reason):
    value = _fold_unit_contract_payload(count, releases, reason)
    before = copy.deepcopy(value)
    result = support.validate_support(value)
    assert result == before
    assert result["count"] == count and result["releases"] == releases
    assert result["declared_populations"] == 3
    assert "folds" not in result
    assert "independence_established" not in result
    result["count"] = 100
    assert value == before


@pytest.mark.parametrize("count", [True, -1, 1.5, "2", None])
def test_fold_unit_contract_rejects_invalid_or_unexplained_count(count):
    value = _fold_unit_contract_payload(count, 1, None)
    with pytest.raises(support.MetricSupportError) as caught:
        support.validate_support(value)
    assert caught.value.reason == (
        "missing_unavailable_reason" if count is None else "invalid_count"
    )


def test_fold_unit_contract_rejects_invented_alias_field():
    value = _fold_unit_contract_payload(2, 1, None)
    value["folds"] = 2
    with pytest.raises(support.MetricSupportError) as caught:
        support.validate_support(value)
    assert caught.value.reason == "invalid_shape"


def test_fold_unit_contract_rejects_implicit_plural_unit_alias():
    value = _fold_unit_contract_payload(2, 1, None)
    value["unit"] = "folds"
    with pytest.raises(support.MetricSupportError) as caught:
        support.validate_support(value)
    assert caught.value.reason == "unsupported_unit"
