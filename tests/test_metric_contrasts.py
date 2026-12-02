"""Finite reporting fixtures only; no model, simulator or private truth access."""

import copy

import pytest
from shadow_zoo.metric_contrasts import MetricContrastError, paired_contrasts
from shadow_zoo.metric_definitions import MetricDefinitionError, definition

H = "a" * 64
REGISTRATION = {
    "analysis_id": "finite-predeclared",
    "plan_sha256": H,
    "direction_reason": "explicit metric-level objective",
    "registration_stage": "pre_confirmation",
}


def observation(
    value=8,
    *,
    query="q1",
    metric="aia.point_prediction.record.mae",
    target="age",
    role="member",
    unit="year",
    state="computed",
    reason=None,
):
    return {
        "identity": {
            "episode": "e1",
            "release": "r-pair1",
            "query": query,
            "target": target,
            "role": role,
        },
        "definition": definition(
            metric,
            target=target,
            role=role,
            game={"game_id": "finite_reporting_fixture"},
        ).as_dict(),
        "value": value,
        "state": state,
        "reason": reason,
        "value_unit": unit,
        "source": {
            "method_id": "method",
            "revision": "1",
            "artifact_sha256": H,
            "information_budget": {"reference": "background_plus_release"},
        },
    }


def contrast(a, b, **kwargs):
    return paired_contrasts(
        a,
        b,
        objective_perspective="attacker",
        direction=kwargs.pop("direction", -1),
        objective_registration=REGISTRATION,
        **kwargs,
    )


def test_key_join_order_loss_gain_and_budget_preserved():
    a = [observation(8), observation(6, query="q2")]
    b = [observation(9, query="q2"), observation(10)]
    b[1]["source"]["information_budget"] = {"reference": "background_only"}
    old_a, old_b = copy.deepcopy(a), copy.deepcopy(b)
    result = contrast(a, b)
    assert [r["delta_native"] for r in result["contrasts"]] == [-2, -3]
    assert [r["gain"] for r in result["contrasts"]] == [2, 3]
    assert result == contrast(list(reversed(a)), list(reversed(b)))
    assert result["contrasts"][0]["baseline_observations"][0]["source"][
        "information_budget"
    ] == {"reference": "background_only"}
    assert (a, b) == (old_a, old_b)
    assert result["coverage"]["computed_pairs"] == 2
    assert result["aggregation_performed"] is False


@pytest.mark.parametrize(
    "metric,role,unit,method,baseline,direction,delta,gain",
    [
        ("aia.point_prediction.record.mae", "member", "year", 8, 10, -1, -2, 2),
        ("aia.point_prediction.record.rmse", "member", "year", 10, 8, -1, 2, -2),
        (
            "aia.point_prediction.record.accuracy",
            "member",
            "fraction",
            0.8,
            0.6,
            1,
            0.2,
            0.2,
        ),
        (
            "aia.point_prediction.group.accuracy",
            "member",
            "fraction",
            0.5,
            0.75,
            1,
            -0.25,
            -0.25,
        ),
        ("mia.membership.record.auroc", "all", "fraction", 0.7, 0.6, 1, 0.1, 0.1),
        ("mia.membership.record.tpr", "member", "fraction", 0, 0.8, 1, -0.8, -0.8),
        ("mia.membership.record.fpr", "nonmember", "fraction", 0, 0.2, -1, -0.2, 0.2),
        ("mia.membership.group.tpr", "member", "fraction", 0.5, 0.25, 1, 0.25, 0.25),
        (
            "utility.downstream_control.record.accuracy",
            "control",
            "fraction",
            0.75,
            0.5,
            1,
            0.25,
            0.25,
        ),
    ],
)
def test_registered_settings(
    metric, role, unit, method, baseline, direction, delta, gain
):
    a = observation(method, metric=metric, role=role, unit=unit)
    b = observation(baseline, metric=metric, role=role, unit=unit)
    row = contrast([a], [b], direction=direction)["contrasts"][0]
    assert row["delta_native"] == pytest.approx(delta)
    assert row["gain"] == pytest.approx(gain)
    assert row["definition"] == a["definition"]


def test_fpr_and_tpr_zero_do_not_create_overall_claim():
    for metric, role, baseline, direction in (
        ("fpr", "nonmember", 0.2, -1),
        ("tpr", "member", 0.8, 1),
    ):
        a = observation(
            0, metric=f"mia.membership.record.{metric}", role=role, unit="fraction"
        )
        b = observation(
            baseline,
            metric=f"mia.membership.record.{metric}",
            role=role,
            unit="fraction",
        )
        result = contrast([a], [b], direction=direction)
        assert result["overall_attack_improved"] is None
        assert result["formal_privacy_guarantee"] is None


def test_missing_and_duplicate_keys_remain_in_coverage():
    a = [
        observation(),
        observation(query="q2"),
        observation(query="q2"),
        observation(query="q3"),
    ]
    b = [observation(10), observation(10, query="q2"), observation(10, query="q4")]
    result = contrast(a, b)
    assert [r["state"] for r in result["contrasts"]] == [
        "computed",
        "duplicate_pair",
        "missing_baseline",
        "missing_method",
    ]
    assert result["coverage"] == {
        "method_observations": 4,
        "baseline_observations": 3,
        "union_keys": 4,
        "paired_keys": 1,
        "computed_pairs": 1,
        "missing_method": 1,
        "missing_baseline": 1,
        "duplicate_pair": 1,
        "unavailable_value": 0,
    }
    assert result["pairing_complete"] is False
    assert all(r["delta_native"] is None for r in result["contrasts"][1:])


def test_zero_baseline_has_no_epsilon_ratio():
    row = contrast([observation(1)], [observation(0)])["contrasts"][0]
    assert (row["relative_delta"], row["relative_gain"], row["relative_reason"]) == (
        None,
        None,
        "undefined_zero_baseline",
    )
    assert row["delta_native"] == 1


def test_signed_relative_ratio_and_zero_are_not_missing():
    row = contrast([observation(0)], [observation(-2)])["contrasts"][0]
    assert row["delta_native"] == 2
    assert row["relative_delta"] == -1
    assert row["relative_gain"] == 1
    assert row["relative_reason"] is None


def test_negative_direction_flips_interval_endpoints_and_retains_scope():
    a, b = observation(8), observation(10)
    interval = {
        "identity": a["identity"],
        "bounds": [-0.3, -0.1],
        "scope": {
            "estimand": "paired_delta",
            "artifact_sha256": H,
            "conditioned_on": ["fixed_threshold", "observed_releases"],
        },
    }
    row = contrast([a], [b], delta_intervals=[interval])["contrasts"][0]
    assert row["delta_interval"]["bounds"] == [-0.3, -0.1]
    assert row["gain_interval"]["bounds"] == [0.1, 0.3]
    assert row["gain_interval"]["scope"] == interval["scope"]
    assert contrast([a], [b], direction=1, delta_intervals=[interval])["contrasts"][0][
        "gain_interval"
    ]["bounds"] == [-0.3, -0.1]


def test_null_retained_with_reason_and_no_arithmetic():
    a = observation(None, state="unavailable", reason="no_support")
    result = contrast([a], [observation(10)])
    row = result["contrasts"][0]
    assert row["state"] == "unavailable_value" and row["gain"] is None
    assert row["method_observations"][0]["reason"] == "no_support"
    assert result["pairing_complete"] is True
    assert result["coverage"]["unavailable_value"] == 1


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("value_unit", "meter", MetricContrastError),
        ("definition", None, MetricDefinitionError),
        ("value", True, MetricContrastError),
        ("value", float("nan"), MetricContrastError),
        ("value", float("inf"), MetricContrastError),
        ("value", complex(1), MetricContrastError),
    ],
)
def test_invalid_values_units_or_definitions_refused(field, value, expected):
    a = observation()
    a[field] = value
    with pytest.raises(expected):
        contrast([a], [observation(10)])


def test_target_role_identity_and_weighting_mismatch_refused():
    for target, role in (("height", "member"), ("age", "all")):
        with pytest.raises(MetricContrastError, match="identity_mismatch"):
            contrast([observation(target=target, role=role)], [observation(10)])
    a = observation(metric="aia.point_prediction.group.mae")
    with pytest.raises(MetricDefinitionError, match="definition_mismatch"):
        contrast([a], [observation(10)])


def inclusion_observations():
    a, b = observation(), observation(10)
    for row in (a, b):
        row["definition"] = definition(
            "aia.point_prediction.record.mae",
            target="age",
            role="member",
            game={"membership_game": "fixed_size_replace_one"},
        ).as_dict()
    common = {
        "pair_id": "p1",
        "person_id": "same-person",
        "game": "fixed_size_replace_one",
        "unchanged_training_sha256": H,
        "rng_coupling_sha256": H,
        "custody_sha256": H,
    }
    a["inclusion"] = {**common, "arm": "included"}
    b["inclusion"] = {**common, "arm": "excluded"}
    return a, b


def test_same_person_controlled_inclusion_declared_not_certified():
    a, b = inclusion_observations()
    result = contrast([a], [b], contrast_kind="individual_inclusion")
    assert result["contrasts"][0]["gain"] == 2
    assert result["contrasts"][0]["inclusion"]["lineage_authenticated"] is False
    assert result["inclusion_effect_established"] is False


@pytest.mark.parametrize(
    "field",
    [
        "person_id",
        "pair_id",
        "rng_coupling_sha256",
        "unchanged_training_sha256",
        "game",
        "arm",
        "custody_sha256",
    ],
)
def test_inclusion_differences_refused(field):
    a, b = inclusion_observations()
    b["inclusion"][field] = "b" * 64 if "sha256" in field else "different"
    with pytest.raises(MetricContrastError, match="invalid_inclusion_pair"):
        contrast([a], [b], contrast_kind="individual_inclusion")


def test_member_nonmember_different_person_is_not_inclusion():
    a, b = (
        observation(),
        observation(10, metric="aia.nonmember_prediction.record.mae", role="nonmember"),
    )
    with pytest.raises(MetricContrastError, match="identity_mismatch"):
        contrast([a], [b], contrast_kind="individual_inclusion")
    a, b = inclusion_observations()
    del a["inclusion"]
    with pytest.raises(MetricContrastError, match="missing_inclusion_evidence"):
        contrast([a], [b], contrast_kind="individual_inclusion")


@pytest.mark.parametrize("bounds", [[1, -1], [float("inf"), 1], [0], [False, 1]])
def test_invalid_delta_interval_refused(bounds):
    a = observation()
    interval = {
        "identity": a["identity"],
        "bounds": bounds,
        "scope": {"estimand": "paired_delta", "artifact_sha256": H},
    }
    with pytest.raises(MetricContrastError):
        contrast([a], [observation(10)], delta_intervals=[interval])


def test_unknown_registry_version_and_incomplete_objective_refused():
    a = observation()
    a["definition"]["revision"] = 999
    with pytest.raises(MetricDefinitionError, match="unsupported_definition"):
        contrast([a], [observation(10)])
    with pytest.raises(MetricContrastError, match="invalid_objective"):
        paired_contrasts(
            [],
            [],
            objective_perspective="attacker",
            direction=-1,
            objective_registration={},
        )


def test_overflow_refused_without_nonfinite_output():
    with pytest.raises(MetricContrastError, match="invalid_value"):
        contrast([observation(1e308)], [observation(-1e308)])


def test_group_or_wrong_game_is_not_individual_inclusion():
    a, b = inclusion_observations()
    for row in (a, b):
        row["definition"] = definition(
            "aia.point_prediction.group.mae",
            target="age",
            role="member",
            game={"membership_game": "fixed_size_replace_one"},
        ).as_dict()
    with pytest.raises(MetricContrastError, match="definition_scope"):
        contrast([a], [b], contrast_kind="individual_inclusion")
    a, b = inclusion_observations()
    for row in (a, b):
        row["definition"] = definition(
            "aia.point_prediction.record.mae",
            target="age",
            role="member",
            game={"membership_game": "other_game"},
        ).as_dict()
    with pytest.raises(MetricContrastError, match="definition_game"):
        contrast([a], [b], contrast_kind="individual_inclusion")


@pytest.mark.parametrize(
    "perspective,direction", [("attacker", -1), ("data_user", -1), ("defender", 1)]
)
def test_explicit_perspective_kept_with_registered_direction(perspective, direction):
    result = paired_contrasts(
        [observation(8)],
        [observation(10)],
        objective_perspective=perspective,
        direction=direction,
        objective_registration=REGISTRATION,
    )
    assert result["objective_perspective"] == perspective
    assert result["direction"] == direction
    assert result["objective_registration"] == REGISTRATION
    assert result["context_authenticated"] is False
    assert result["formal_privacy_guarantee"] is None


def test_empty_input_is_not_a_complete_comparison():
    result = contrast([], [])
    assert result["pairing_complete"] is False
    assert result["coverage"]["union_keys"] == 0


@pytest.mark.parametrize("direction", [True, 0, 2, -1.0, "-1"])
def test_direction_native_sign_only(direction):
    with pytest.raises(MetricContrastError, match="invalid_objective"):
        contrast([], [], direction=direction)


def test_interval_scope_not_replaced_by_marginal_endpoint_difference():
    a = observation()
    interval = {
        "identity": a["identity"],
        "bounds": [-0.3, -0.1],
        "scope": {"estimand": "marginal_method", "artifact_sha256": H},
    }
    with pytest.raises(MetricContrastError, match="estimand"):
        contrast([a], [observation(10)], delta_intervals=[interval])
    interval["scope"]["estimand"] = "paired_delta"
    with pytest.raises(MetricContrastError, match="pair_coverage"):
        contrast([], [observation(10)], delta_intervals=[interval])
    with pytest.raises(MetricContrastError, match="pair_coverage"):
        contrast([a], [observation(10)], delta_intervals=[interval, interval])


def test_missing_baseline_budget_is_not_inferred():
    a = observation()
    a["source"]["information_budget"] = {}
    with pytest.raises(MetricContrastError, match="information_budget"):
        contrast([observation(8)], [a])


def test_error_diagnostics_do_not_echo_private_identifiers():
    a = observation(query="private-person-secret")
    a["value_unit"] = "private-unit-secret"
    with pytest.raises(MetricContrastError) as error:
        contrast([a], [observation(10, query="private-person-secret")])
    assert "private" not in str(error.value)
    assert error.value.reason == "unit_mismatch"


@pytest.mark.parametrize(
    "metric,role",
    [
        ("mia.membership.record.mean_fold_auroc", "all"),
        ("mia.membership.record.mean_fold_tpr", "member"),
        ("mia.membership.record.mean_fold_fpr", "nonmember"),
        ("mia.membership.group.mean_fold_auroc", "all"),
        ("mia.membership.group.mean_fold_tpr", "member"),
        ("mia.membership.group.mean_fold_fpr", "nonmember"),
        ("mia.membership.record.mean_population_auroc", "all"),
        ("mia.membership.record.mean_population_tpr", "member"),
        ("mia.membership.record.mean_population_fpr", "nonmember"),
        ("mia.membership.record.tpr", "rare_member"),
        ("mia.membership.record.fpr", "rare_nonmember"),
        ("mia.membership.group.tpr", "rare_member"),
        ("mia.membership.group.fpr", "rare_nonmember"),
    ],
)
def test_aggregate_estimands_and_rare_roles_kept_without_reaggregation(metric, role):
    a = observation(0.75, metric=metric, role=role, unit="fraction")
    b = observation(0.5, metric=metric, role=role, unit="fraction")
    result = contrast([a], [b], direction=1)
    row = result["contrasts"][0]
    assert row["delta_native"] == 0.25
    assert row["definition"] == a["definition"]
    assert result["aggregation_performed"] is False


@pytest.mark.parametrize(
    "prefix,unit,metric,role",
    [
        (prefix, unit, metric, role)
        for prefix, role in (
            ("aia.point_prediction", "member"),
            ("aia.nonmember_prediction", "nonmember"),
        )
        for unit in ("record", "group")
        for metric in ("mae", "rmse", "error")
    ],
)
def test_legacy_aia_equal_fold_estimands_preserve_definition(
    prefix, unit, metric, role
):
    metric_id = f"{prefix}.{unit}.mean_fold_{metric}"
    native_unit = "fraction" if metric == "error" else "year"
    a = observation(0.25, metric=metric_id, role=role, unit=native_unit)
    b = observation(0.5, metric=metric_id, role=role, unit=native_unit)
    result = contrast([a], [b])
    assert result["contrasts"][0]["gain"] == 0.25
    assert result["contrasts"][0]["definition"]["weighting"] == "equal_fold"
    assert result["aggregation_performed"] is False


def test_unrepresentable_integer_not_silently_rounded_to_zero_delta():
    with pytest.raises(MetricContrastError, match="unrepresentable_integer"):
        contrast([observation(2**53 + 1)], [observation(2**53)])
    row = contrast([observation(2**53)], [observation(2**53 - 1)])["contrasts"][0]
    assert row["delta_native"] == 1
    assert row["gain"] == -1
    assert type(row["delta_native"]) is int


def test_unrepresentable_integer_difference_also_refused():
    with pytest.raises(MetricContrastError, match="unrepresentable_integer"):
        contrast([observation(2**53)], [observation(-(2**53 - 1))])


@pytest.mark.parametrize(
    "metric",
    [
        "aia.point_prediction.record.mean_fold_mae",
        "aia.point_prediction.record.mean_rmse",
    ],
)
def test_record_aggregate_not_relabelled_as_individual_inclusion(metric):
    a, b = inclusion_observations()
    for row in (a, b):
        row["definition"] = definition(
            metric,
            target="age",
            role="member",
            game={"membership_game": "fixed_size_replace_one"},
        ).as_dict()
    with pytest.raises(MetricContrastError, match="definition_scope"):
        contrast([a], [b], contrast_kind="individual_inclusion")
    assert (
        contrast(
            [{k: v for k, v in a.items() if k != "inclusion"}],
            [{k: v for k, v in b.items() if k != "inclusion"}],
        )["contrasts"][0]["gain"]
        == 2
    )
