from pathlib import Path

import pytest

from shadow_zoo import artifacts, runner


@pytest.fixture
def config():
    value = artifacts.read_json(Path(__file__).parents[1] / "examples/synthetic_mia.json")
    value["fold_counts"] = {"fit": 1, "calibration": 1, "evaluation": 1}
    value["generator"]["outputs"] = ["identity", "background_null"]
    value["generator"]["params"]["families"] = ["identity", "background_null"]
    value["attack"]["outputs"] = ["full_distance", "numeric_distance"]
    value["attack"]["params"]["methods"] = ["full_distance", "numeric_distance"]
    return value


@pytest.fixture(autouse=True)
def fixture_resource_admission(monkeypatch):
    monkeypatch.setattr(
        runner,
        "admission",
        lambda _: {
            "fixture_only": True,
            "effective_workers": 1,
            "threads_per_worker": 1,
        },
    )


@pytest.fixture
def study_group_oracles():
    """Shared hand-calculated tables; expected values never call production code.

    These are post-loader arrays, not a grouped-CSV deduplication fixture.
    Group IDs are artificial labels, not verified physical identities.
    """
    return {
        "singleton": {
            "scores": [0.2, 0.8], "labels": [0, 1], "rare": [False, True],
            "ids": ["g0", "g1"], "mean": [0.2, 0.8], "max": [0.2, 0.8],
            "group_support": 2, "record_support": 2,
        },
        "unequal": {
            "scores": [0, 0.4, 0.8], "labels": [0, 0, 1], "rare": [True, False, False],
            "ids": ["g0", "g0", "g1"], "mean": [0.2, 0.8], "max": [0.4, 0.8],
            "rare_any": [True, False], "rare_all": [False, False], "group_labels": [0, 1],
            "group_support": 2, "record_support": 3,
            "predictions": ["yes", "yes", "no"], "targets": ["yes", "yes", "yes"],
            "correct_records": 2, "row_accuracy": 2 / 3, "group_accuracy": 0.5,
        },
        "unequal_numeric": {
            "predictions": [0, 0, 0, 4], "targets": [0, 0, 0, 0],
            "ids": ["g0", "g0", "g0", "g1"], "group_support": 2, "record_support": 4,
            "row_mae": 1, "group_mae": 2, "group_squared_rmse": 8,
        },
        "nine_plus_one": {
            "predictions": ["yes"] * 9 + ["no"], "targets": ["yes"] * 10,
            "ids": ["g0"] * 9 + ["g1"], "group_support": 2, "record_support": 10,
            "correct_records": 9, "row_accuracy": 0.9, "group_accuracy": 0.5,
        },
        "public_counts": {
            "labels": [1, 1, 0, 0], "add_remove_scores": [3, 3, 2, 2],
            "replacement_scores": [3, 3, 3, 3], "add_remove_auc": 1, "replacement_auc": 0.5,
        },
    }


@pytest.fixture
def aia_pair_payload():
    """Unbound owner-side row replacement; no generator or predictor is executed."""
    import copy

    from shadow_zoo.aia_pairing import WEIGHTING

    game = {
        "schema_version": "zoo-game-signature-v2", "game_id": "row-paired-fixture",
        "split_unit": "record", "split_scope": "within_fold", "membership_unit": "record",
        "membership_inclusion": "single_record", "score_aggregation_unit": "record",
        "independent_cluster_unit": None, "privacy_unit": "record",
        "intervention": "replace_one", "intervention_unit": "record",
        "cardinality_policy": "fixed_records", "count_visibility": "public",
        "donor_law": "aligned_control_position", "query_unit": "record", "query_columns": ["x"],
        "aggregation": "none", "weighting": WEIGHTING, "metric": "MAE",
        "fpr_unit": "not_applicable", "target_fpr": None, "fpr_policy": "not_applicable",
        "identity_scope": "artificial-record-IDs", "entity_namespace": "paired-fixture",
        "unknown_reasons": {"independent_cluster_unit": "No population custody in fixture"},
    }
    sampling = {"schema_version": "aia-sampling-v1",
                "target_population": {"definition": "Artificial member records",
                                      "revision": "fixture-v1",
                                      "selection": "seeded_member_positions"},
                "donor_population": {"definition": "Artificial disjoint control records",
                                     "revision": "fixture-v1",
                                     "selection": "aligned_control_position"}}
    context = {
        "plan_sha256": "a" * 64, "world_id": "world-0", "population_id": "p0",
        "generator_id": "g", "schema": {"columns": ["x", "y"], "numeric": ["x", "y"],
                                          "categorical": []},
        "attribute": {"target": "y", "known_columns": ["x"]}, "game_signature": game,
        "sampling": sampling, "generator_setting": {"adapter": "fixture", "params": {}},
        "attack_setting": {"adapter": "fixture", "params": {}, "outputs": ["constant"]},
        "source_contract_sha256": "b" * 64, "environment_sha256": "c" * 64,
        "target_source_id": "t", "donor_source_id": "d", "fit_seed": 5, "sample_seed": 7,
        "release_count": 4,
    }
    plus = {
        "records": [{"x": 0., "y": 1.}, {"x": 1., "y": 2.}, {"x": 2., "y": 3.}],
        "source_ids": ["t", "s1", "s2"],
        "background": [{"x": 8., "y": 1.}, {"x": 10., "y": 2.}],
        "background_ids": ["b1", "b2"], "query": [{"x": 0.}], "query_ids": ["t"],
        "fit_seed": 5, "sample_seed": 7, "release_count": 4,
    }
    minus = copy.deepcopy(plus)
    minus["records"][0] = {"x": 3., "y": 4.}
    minus["source_ids"][0] = "d"
    return context, plus, minus
