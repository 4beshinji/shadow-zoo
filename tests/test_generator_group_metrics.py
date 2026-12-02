"""Literal oracles for project-original O08-W01, independent of report internals."""

import copy
import json
import math

import pytest

from shadow_zoo.generator_group_metrics import (
    FixedGroupQueries,
    GroupPredicate,
    generator_group_report,
    predicate_mask,
)


def definition(expression=None, origin="public_taxonomy", identifier="rare"):
    return {"id": identifier, "version": "fixture-taxonomy-v1", "origin": origin,
            "authority_sha256": "a" * 64,
            "expression": expression or {"column": "g", "equals": "r"}}


def fixture():
    domains = {"g": {"kind": "category", "values": ["r", "c"]},
               "x": {"kind": "number", "bounds": [0, 10]}}
    training = {"rows": [{"g": "r", "x": 0}, {"g": "r", "x": 0},
                         {"g": "c", "x": 10}], "source_ids": ["d0", "d1", "d2"]}
    background = {"rows": [{"g": "c", "x": 5}], "source_ids": ["b0"]}
    control = {"rows": [{"g": "r", "x": 2}, {"g": "c", "x": 6}],
               "source_ids": ["c0", "c1"], "donor_source_ids": ["z0", "z0"]}
    query = {"rows": [training["rows"][0], control["rows"][0], training["rows"][2],
                      control["rows"][1]], "source_ids": ["d0", "c0", "d2", "c1"]}
    predicate = GroupPredicate.create(definition())
    fixed = FixedGroupQueries.prepare(query=query, labels=[1, 0, 1, 0],
                                      predicates=[predicate], columns=tuple(domains))
    return dict(domains=domains, training=training, background=background, control=control,
                generated=[{"g": "r", "x": 0}, {"g": "r", "x": 0},
                           {"g": "c", "x": 6}], fixed_queries=fixed,
                mia_positive=[True, False, False, True], aia_correct=[False, True, True, False],
                utility_correct=[True, False])


def test_literal_four_denominators_and_control_contrasts():
    report = generator_group_report(**fixture())
    group = report["groups"]["rare"]
    assert group["counts"]["D"]["source_unique_count"] == 2
    assert group["counts"]["S"]["generated_rows"] == 2
    assert group["counts"]["S"]["unique_value_rows"] == 1
    assert group["counts"]["S"]["source_unique_count"] is None
    assert group["counts"]["control"]["private_donor_source_unique_count"] == 1
    assert group["pS_minus_pcontrol"] == pytest.approx(1 / 6)
    assert group["train_reference"]["exact_match_rate"] == 1
    assert group["control_reference"]["exact_match_rate"] == 0
    assert group["train_minus_control_exact_rate"] == 1
    assert group["train_reference"]["mean_nearest_distance"] == 0
    assert group["control_reference"]["mean_nearest_distance"] == pytest.approx(.1)
    assert group["train_minus_control_nearest_distance"] == pytest.approx(-.1)
    assert group["marginal_empirical_value_TV_to_control"] == {"g": 0, "x": 1}
    assert group["fixed_query"]["member"]["mia_positive"]["support"] == 1
    assert group["fixed_query"]["nonmember"]["mia_positive"]["support"] == 1
    assert group["independent_control_utility_accuracy"]["rate"] == 1
    assert report["formal_privacy_guarantee"] is None
    assert json.loads(json.dumps(report, allow_nan=False)) == report


def test_s_group_removal_keeps_fixed_query_support_and_aia():
    config = fixture()
    old = generator_group_report(**config)
    config["generated"] = [{"g": "c", "x": 6}] * 3
    new = generator_group_report(**config)
    before, after = old["groups"]["rare"], new["groups"]["rare"]
    assert before["fixed_query"] == after["fixed_query"]
    assert before["independent_control_utility_accuracy"] == after[
        "independent_control_utility_accuracy"]
    assert old["fixed_query_sha256"] == new["fixed_query_sha256"]
    assert after["counts"]["S"]["proportion"]["rate"] == 0
    assert after["counts"]["S"]["present"] is False
    assert after["legality"]["support"] == 0 and after["legality"]["rate"] is None
    assert after["train_reference"]["exact_match_rate"] is None


@pytest.mark.parametrize("count", [0, 1, 19, 20, 21])
def test_small_and_zero_support_intervals(count):
    config = fixture()
    config["generated"] = [{"g": "r", "x": 0}] * count
    group = generator_group_report(**config)["groups"]["rare"]
    metric = group["legality"]
    assert metric["support"] == count
    assert metric["sufficiency"] == ("zero_support" if not count else
                                      "small_support" if count < 20 else "sufficient")
    if count:
        # Independently known Wilson all-success endpoints: n/(n+z²), 1.
        assert metric["interval"][0] == pytest.approx(count / (count + 3.841458820694124))
        assert metric["interval"][1] == pytest.approx(1)
    else:
        assert metric["interval"] is None and metric["rate"] is None


def test_empty_group_support_and_no_donor_trace():
    config = fixture()
    fixed = json.loads(config["fixed_queries"].encoded)
    absent = GroupPredicate.create(definition({"column": "g", "equals": "absent"}))
    config["fixed_queries"] = FixedGroupQueries.prepare(
        query=fixed["query"], labels=fixed["labels"], predicates=[absent], columns=("g", "x"))
    del config["control"]["donor_source_ids"]
    group = generator_group_report(**config)["groups"]["rare"]
    for key in ("D", "B", "control"):
        assert group["counts"][key]["source_unique_count"] == 0
    assert group["counts"]["control"]["private_donor_source_unique_count"] is None
    assert group["pS_minus_pcontrol"] == 0
    assert group["fixed_query"]["member"]["mia_positive"]["rate"] is None
    assert group["independent_control_utility_accuracy"]["rate"] is None


def test_unique_value_rows_are_not_source_ids():
    config = fixture()
    # Same source repeated: row support changes, source count does not.
    config["training"]["rows"].append({"g": "r", "x": 0})
    config["training"]["source_ids"].append("d0")
    result = generator_group_report(**config)["groups"]["rare"]["counts"]
    assert result["D"]["rows"] == 3 and result["D"]["source_unique_count"] == 2
    assert result["S"]["generated_rows"] == 2 and result["S"]["unique_value_rows"] == 1


def test_full_copy_and_independent_identical_value_are_distinct_estimands():
    config = fixture()
    config["generated"] = copy.deepcopy(config["training"]["rows"])
    config["control"]["rows"][0] = {"g": "r", "x": 0}
    fixed = json.loads(config["fixed_queries"].encoded)
    fixed["query"]["rows"][1] = {"g": "r", "x": 0}
    config["fixed_queries"] = FixedGroupQueries.prepare(
        query=fixed["query"], labels=fixed["labels"],
        predicates=[GroupPredicate.create(definition())], columns=("g", "x"))
    group = generator_group_report(**config)["groups"]["rare"]
    assert group["train_reference"]["exact_match_rate"] == 1
    assert group["control_reference"]["exact_match_rate"] == 1
    assert group["train_minus_control_exact_rate"] == 0
    assert group["fixed_query"]["member"]["mia_positive"]["rate"] == 1
    assert group["fixed_query"]["nonmember"]["mia_positive"]["rate"] == 0


def test_intersection_and_hidden_target_permissions():
    expression = {"all_of": [{"column": "g", "equals": "r"}, {"column": "x", "equals": 0}]}
    predicate = GroupPredicate.create(definition(expression, origin="evaluator_hidden_target"))
    rows = [{"g": "r", "x": 0}, {"g": "r", "x": 2}, {"g": "c", "x": 0}]
    assert predicate_mask(predicate, rows, ("g", "x"), audience="evaluator") == [True, False, False]
    with pytest.raises(ValueError, match="hidden target"):
        predicate_mask(predicate, rows, ("g", "x"), audience="attack")
    with pytest.raises(ValueError, match="hidden target"):
        FixedGroupQueries.prepare(query={"rows": rows, "source_ids": ["a", "b", "c"]},
                                  labels=[1, 0, 0], predicates=[predicate], columns=("g", "x"),
                                  audience="attack")
    config = fixture()
    fixed = json.loads(config["fixed_queries"].encoded)
    config["fixed_queries"] = FixedGroupQueries.prepare(
        query=fixed["query"], labels=fixed["labels"], predicates=[predicate], columns=("g", "x"))
    group = generator_group_report(**config)["groups"]["rare"]
    assert group["fixed_query"]["member"]["mia_positive"]["support"] == 1
    assert group["fixed_query"]["nonmember"]["mia_positive"]["support"] == 0
    assert group["counts"]["control"]["source_unique_count"] == 0


def test_illegal_generated_rows_remain_and_distance_uses_unit_scale():
    config = fixture()
    config["generated"] = [{"g": "r", "x": -10}, {"g": "r", "x": "wrong"},
                           {"g": "r", "x": 10**1000}]
    group = generator_group_report(**config)["groups"]["rare"]
    assert group["counts"]["S"]["generated_rows"] == 3
    assert group["legality"]["successes"] == 0 and group["legality"]["rate"] == 0
    assert group["train_reference"]["mean_nearest_distance"] == .5


def replacement(config):
    return {"training": {"rows": [{"g": "r", "x": 0}, {"g": "c", "x": 8},
                                     {"g": "c", "x": 10}],
                         "source_ids": ["d0", "new", "d2"]},
            "generated": [{"g": "c", "x": 8}] * 3,
            "mia_positive": [False] * 4, "aia_correct": [True] * 4,
            "utility_correct": [False, True], "pair_id": "literal-pair-v1",
            "fixed_context_sha256": "f" * 64}


def test_one_source_replacement_has_fixed_original_query_and_literal_deltas():
    config = fixture()
    config["replacement"] = replacement(config)
    report = generator_group_report(**config)
    pair = report["replacement"]
    delta = pair["deltas_replacement_minus_original"]["rare"]
    assert delta["pS"] == pytest.approx(-2 / 3)
    assert delta["control_utility_accuracy"] == -1
    assert delta["member_aia_correct_rate"] == 1
    assert delta["exact_match_to_original_D_rate"] is None
    assert report["fixed_query_sha256"] == pair["paired_report"]["fixed_query_sha256"]
    assert pair["paired_report"]["groups"]["rare"]["fixed_query"]["member"][
        "aia_correct"]["support"] == 1


@pytest.mark.parametrize("change", ["same_ids", "changed_shared", "two_replacements", "budget",
                                   "overlap", "duplicate", "context", "outcome"])
def test_invalid_replacement_rejected(change):
    config = fixture()
    pair = replacement(config)
    if change == "same_ids":
        pair["training"]["source_ids"] = ["d0", "d1", "d2"]
    elif change == "changed_shared":
        pair["training"]["rows"][0]["x"] = 1
    elif change == "two_replacements":
        pair["training"]["source_ids"][0] = "newer"
    elif change == "budget":
        pair["generated"].pop()
    elif change == "overlap":
        pair["training"]["source_ids"][1] = "b0"
    elif change == "duplicate":
        pair["training"]["rows"][1] = pair["training"]["rows"][0]
        pair["training"]["source_ids"][1] = "d0"
    elif change == "context":
        pair["fixed_context_sha256"] = "x"
    else:
        pair["utility_correct"] = [1, 0]
    config["replacement"] = pair
    with pytest.raises(ValueError):
        generator_group_report(**config)


@pytest.mark.parametrize("expression", [{"unknown": 3}, {"all_of": []},
                                        {"all_of": [{"all_of": []}]},
                                        {"column": "g", "equals": None},
                                        {"column": "g", "equals": float("nan")},
                                        {"all_of": [{"column": "g", "equals": "r"}] * 2}])
def test_unknown_predicates_rejected(expression):
    with pytest.raises(ValueError):
        GroupPredicate.create(definition(expression))


def test_unknown_column_rejected_and_typed_values_not_silently_equated():
    unknown = GroupPredicate.create(definition({"column": "secret", "equals": 1}))
    with pytest.raises(ValueError, match="unknown predicate column"):
        predicate_mask(unknown, [{"g": "r"}], ("g",), audience="attack")
    typed = GroupPredicate.create(definition({"column": "x", "equals": 1}))
    assert predicate_mask(typed, [{"x": 1}, {"x": 1.0}, {"x": True}], ("x",),
                          audience="attack") == [True, False, False]


@pytest.mark.parametrize("case", ["D_control_overlap", "B_D_overlap", "source_mutation",
                                 "source_illegal", "query_label", "query_row", "mask_tamper",
                                 "query_columns", "label_bool", "outcome_int", "utility_length",
                                 "min_bool", "min_zero", "S_schema", "S_null", "S_nan",
                                 "domain_zero_width", "domain_inf_width", "domain_huge",
                                 "category_duplicate", "unexpected_donor", "donor_alignment"])
def test_invalid_inputs_rejected(case):
    config = fixture()
    fixed = json.loads(config["fixed_queries"].encoded)
    if case == "D_control_overlap":
        config["control"]["source_ids"][0] = "d0"
    elif case == "B_D_overlap":
        config["background"]["source_ids"][0] = "d0"
    elif case == "source_mutation":
        config["training"]["source_ids"][1] = "d0"
        config["training"]["rows"][1]["x"] = 1
    elif case == "source_illegal":
        config["background"]["rows"][0]["x"] = 99
    elif case == "query_label":
        fixed["labels"][0] = 0
    elif case == "query_row":
        fixed["query"]["rows"][0]["x"] = 1
    elif case == "mask_tamper":
        fixed["masks"]["rare"][0] = False
    elif case == "query_columns":
        fixed["columns"] = ["x", "g"]
    elif case == "label_bool":
        fixed["labels"][0] = True
    elif case == "outcome_int":
        config["mia_positive"][0] = 1
    elif case == "utility_length":
        config["utility_correct"] = []
    elif case == "min_bool":
        config["min_support"] = True
    elif case == "min_zero":
        config["min_support"] = 0
    elif case == "S_schema":
        config["generated"][0]["extra"] = 0
    elif case == "S_null":
        config["generated"][0]["x"] = None
    elif case == "S_nan":
        config["generated"][0]["x"] = math.nan
    elif case == "domain_zero_width":
        config["domains"]["x"]["bounds"] = [0, 0]
    elif case == "domain_inf_width":
        config["domains"]["x"]["bounds"] = [-1e308, 1e308]
    elif case == "domain_huge":
        config["domains"]["x"]["bounds"] = [0, 10**1000]
    elif case == "category_duplicate":
        config["domains"]["g"]["values"] = ["r", "r"]
    elif case == "unexpected_donor":
        config["training"]["donor_source_ids"] = ["a"] * 3
    else:
        config["control"]["donor_source_ids"] = ["a"]
    if case in {"query_label", "query_row", "mask_tamper", "query_columns", "label_bool"}:
        config["fixed_queries"] = FixedGroupQueries(json.dumps(fixed, sort_keys=True,
                                                               separators=(",", ":")))
    with pytest.raises(ValueError):
        generator_group_report(**config)


def test_original_objects_are_not_mutated():
    config = fixture()
    before = copy.deepcopy(config)
    generator_group_report(**config)
    assert config == before


def test_huge_illegal_int_and_float_reference_clip_without_overflow():
    config = fixture()
    config["training"]["rows"][0]["x"] = .5
    fixed = json.loads(config["fixed_queries"].encoded)
    fixed["query"]["rows"][0]["x"] = .5
    config["fixed_queries"] = FixedGroupQueries.prepare(
        query=fixed["query"], labels=fixed["labels"],
        predicates=[GroupPredicate.create(definition())], columns=("g", "x"))
    config["generated"] = [{"g": "r", "x": 10**1000}]
    group = generator_group_report(**config)["groups"]["rare"]
    assert group["legality"]["support"] == 1
    assert group["legality"]["rate"] == 0
    assert group["train_reference"]["mean_nearest_distance"] == .5
