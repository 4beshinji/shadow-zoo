"""Finite matched-population arithmetic; no real data or fitted methods."""

import copy
import hashlib
import itertools
import json
from fractions import Fraction

import numpy as np
import pytest
from shadow_zoo import artifacts as store
from shadow_zoo import generalization
from shadow_zoo.inference_contracts import KINDS, InferenceContract
from shadow_zoo.inference_statistics import paired_population_interval
from shadow_zoo.methods.common import resampling


def paired_fixture(differences=(0.1, 0.1, 0.1), release_counts=None):
    nodes, edges, observations, rosters, rows = {}, [], [], {}, []

    def node(kind, identity):
        ref = {"kind": kind, "namespace": "private-owner", "id": identity}
        nodes[identity] = {
            "key": ref,
            "definition_sha256": store.fingerprint(identity),
            "details": {},
        }
        return ref

    arms = ["direct", "single_world", "multi_world", "learned_selector"]
    for p, difference in enumerate(differences):
        population = node("population", f"private-population-{p}")
        for r in range((release_counts or [4] * len(differences))[p]):
            world = f"private-world-{p}-{r}"
            record = node("record", world + "-source")
            fit = node("fit", world + "-fit")
            draw = node("draw", world + "-draw")
            sample = node("sample", world + "-sample")
            edges.extend(
                {"child": child, "parent": parent, "relation": "derived_from"}
                for child, parent in [(fit, record), (draw, record), (sample, fit)]
            )
            query = node("query", world + "-query")
            units = {kind: [] for kind in KINDS}
            units.update(
                population=[population],
                query=[query],
                record=[record],
                fit=[fit],
                draw=[draw],
                sample=[sample],
            )
            edges.extend(
                {"child": query, "parent": ref, "relation": "derived_from"}
                for refs in units.values()
                for ref in refs
                if ref != query
            )
            roster = store.fingerprint([record])
            rosters[roster] = [record]
            observations.append(
                {
                    "id": world + "-observation",
                    "world_id": world,
                    "role": "confirmation",
                    "units": units,
                    "source_roster": roster,
                    "unknown_reasons": {
                        k: "fixture unavailable" for k, refs in units.items() if not refs
                    },
                }
            )
            for arm in arms:
                rows.append(
                    {
                        "population": population,
                        "world_id": world,
                        "release_id": f"release-{r}",
                        "occurrence_id": "original",
                        "arm": arm,
                        "query_ids": [query],
                        "metrics": {
                            "auc": 0.25 + (0 if arm == "direct" else difference),
                            "fpr": 0.5 + (0 if arm == "direct" else 2 * difference),
                        },
                    }
                )
    reference = {"path": "sealed.json", "sha256": "a" * 64, "bytes": 2}
    contract = InferenceContract.from_dict(
        {
            "schema_version": "shadow-zoo-inference-contract-v1",
            "analysis_id": "paired-fixture",
            "trusted_inputs": {"plan": reference, "report": reference},
            "estimand": "private estimand",
            "target_law": "private law",
            "conditional_on": [],
            "nodes": list(nodes.values()),
            "relationships": edges,
            "source_rosters": rosters,
            "observations": observations,
            "independence_evidence": {
                "unit": "population",
                "scope": "fixture",
                "state": "unconfirmed",
                "authority": None,
                "revision": None,
                "references": [],
                "reason": "not evidence",
            },
        }
    )
    condition = {
        "fit_model_hashes": sorted(
            n["definition_sha256"] for n in nodes.values() if n["key"]["kind"] == "fit"
        ),
        "calibration_seal": {"path": "private-threshold-seal.json", "sha256": "c" * 64, "bytes": 2},
    }
    return rows, dict(
        contract=contract,
        arms=arms,
        metrics=["auc", "fpr"],
        baseline_arm="direct",
        conditional_on=condition,
        seed=47,
        draws=101,
    )


def entry(output, arm="single_world", metric="auc"):
    return next(
        r for r in output["private"]["results"] if r["arm"] == arm and r["metric"] == metric
    )


def test_paired_three_populations_four_releases_and_shared_arm_metric_indices():
    rows, options = paired_fixture()
    output = paired_population_interval(rows, **options)
    receipt = output["private"]["receipt"]
    assert (receipt["cluster_count"], receipt["release_count"]) == (3, 12)
    assert receipt["index_shape"] == [101, 3]
    assert receipt["conditional_on"] == options["conditional_on"]
    assert receipt["conditional_on_sha256"] == store.fingerprint(options["conditional_on"])
    for arm in options["arms"][1:]:
        assert entry(output, arm)["paired_minus_baseline"] == pytest.approx(0.1)
    for row in output["private"]["results"]:
        differences = next(
            p["differences"]
            for p in output["private"]["population_differences"]
            if p["arm"] == row["arm"] and p["metric"] == row["metric"]
        )
        expected = [
            sum(differences[i] for i in indices) / 3
            for indices in output["private"]["index_matrix"]
        ]
        assert row["bootstrap_distribution"] == pytest.approx(expected)
    assert output["public"]["population_confirmation"] == "not_established"


def test_paired_exhaustive_27_oracle_and_random_hash_repeatability():
    rows, options = paired_fixture((-0.125, 0.25, 0.5), [1, 2, 3])
    output = paired_population_interval(rows, **options, mode="exhaustive")
    oracle_indices = list(itertools.product(range(3), repeat=3))
    oracle = [
        float(sum((Fraction(-1, 8), Fraction(1, 4), Fraction(1, 2))[i] for i in index) / 3)
        for index in oracle_indices
    ]
    assert output["private"]["index_matrix"] == [list(i) for i in oracle_indices]
    assert entry(output)["bootstrap_distribution"] == pytest.approx(oracle)
    assert output["private"]["receipt"]["draw_count"] == 27
    a = paired_population_interval(rows, **options)
    b = paired_population_interval(list(reversed(rows)), **options)
    assert a["private"]["index_matrix"] == b["private"]["index_matrix"]
    assert (
        a["private"]["receipt"]["index_matrix_sha256"]
        == b["private"]["receipt"]["index_matrix_sha256"]
    )
    other = paired_population_interval(rows, **(options | {"seed": 48}))
    assert (
        a["private"]["receipt"]["index_matrix_sha256"]
        != other["private"]["receipt"]["index_matrix_sha256"]
    )
    header = b"zoo-index-v1:101:3:<i8:C\n"
    raw = np.asarray(a["private"]["index_matrix"], dtype="<i8").tobytes()
    assert (
        a["private"]["receipt"]["index_matrix_sha256"] == hashlib.sha256(header + raw).hexdigest()
    )


@pytest.mark.parametrize("confidence,expected", [(0.5, [-0.25, 0.25]), (0.95, [-0.925, 0.925])])
def test_paired_two_population_linear_percentile_oracle(confidence, expected):
    rows, options = paired_fixture((-1, 1), [1, 1])
    result = paired_population_interval(rows, **options, confidence=confidence, mode="exhaustive")
    assert entry(result)["bootstrap_distribution"] == [-1, 0, 0, 1]
    assert entry(result)["interval"] == pytest.approx(expected)


def test_paired_duplication_occurrence_identity_and_permutation_invariance():
    rows, options = paired_fixture((-0.125, 0.25, 0.5))
    original = paired_population_interval(rows, **options)
    duplicate = [copy.deepcopy(r) | {"occurrence_id": "copy-1"} for r in rows]
    copied = paired_population_interval(rows + duplicate, **options)
    assert original["private"]["results"] == copied["private"]["results"]
    assert copied["private"]["receipt"]["release_count"] == 12
    assert copied["private"]["receipt"]["release_occurrence_count"] == 24
    permuted = paired_population_interval(
        list(reversed(rows)), **(options | {"arms": list(reversed(options["arms"]))})
    )
    assert original["private"]["results"] == permuted["private"]["results"]
    assert original["private"]["index_matrix"] == copied["private"]["index_matrix"]


def test_paired_baseline_swap_sign_and_endpoints():
    rows, options = paired_fixture((-0.125, 0.25, 0.5), [1, 2, 3])
    forward = entry(paired_population_interval(rows, **options, mode="exhaustive"))
    reverse = entry(
        paired_population_interval(
            rows, **(options | {"baseline_arm": "single_world"}), mode="exhaustive"
        ),
        "direct",
    )
    assert reverse["paired_minus_baseline"] == -forward["paired_minus_baseline"]
    assert reverse["bootstrap_distribution"] == [-v for v in forward["bootstrap_distribution"]]
    assert reverse["interval"] == pytest.approx([-forward["interval"][1], -forward["interval"][0]])


@pytest.mark.parametrize(
    "count,state",
    [(0, "no_observations"), (1, "insufficient_support"), (3, "degenerate_diagnostic")],
)
def test_paired_support_and_degenerate_states(count, state):
    rows, options = paired_fixture((0.125,) * count)
    output = paired_population_interval(rows, **options, mode="exhaustive")
    assert entry(output)["state"] == state
    assert (entry(output)["interval"] is None) == (count < 2)
    if count >= 2:
        assert entry(output)["interval"] == [0.125, 0.125]
    assert output["public"]["population_confirmation"] == "not_established"


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate",
        "missing_arm",
        "missing_world",
        "wrong_query",
        "query_type",
        "wrong_pop",
        "unknown_world",
        "nan",
        "infinity",
        "bool",
        "missing_metric",
        "different_copy",
        "partial_copy",
        "relabel_release",
        "overflow",
    ],
)
def test_paired_guards_reject_before_resampling(monkeypatch, mutation):
    rows, options = paired_fixture()
    if mutation == "duplicate":
        rows.append(copy.deepcopy(rows[0]))
    elif mutation == "missing_arm":
        rows.pop()
    elif mutation == "missing_world":
        rows = rows[4:]
    elif mutation == "wrong_query":
        rows[0]["query_ids"] = rows[4]["query_ids"]
    elif mutation == "query_type":
        rows[0]["query_ids"] = []
    elif mutation == "wrong_pop":
        rows[0]["population"] = rows[-1]["population"]
    elif mutation == "unknown_world":
        rows[0]["world_id"] = "unknown"
    elif mutation in ("nan", "infinity", "bool"):
        rows[0]["metrics"]["auc"] = {"nan": float("nan"), "infinity": float("inf"), "bool": True}[
            mutation
        ]
    elif mutation == "missing_metric":
        del rows[0]["metrics"]["auc"]
    elif mutation == "different_copy":
        rows.append(copy.deepcopy(rows[0]) | {"occurrence_id": "copy"})
        rows[-1]["metrics"]["auc"] += 0.1
    elif mutation == "partial_copy":
        rows.append(copy.deepcopy(rows[0]) | {"occurrence_id": "copy"})
    elif mutation == "relabel_release":
        rows.extend(copy.deepcopy(r) | {"release_id": "other"} for r in rows[:4])
    elif mutation == "overflow":
        for row in rows:
            row["metrics"]["auc"] = -1.7e308 if row["arm"] == "direct" else 1.7e308
    calls = []
    original = resampling.bootstrap_indices
    monkeypatch.setattr(
        resampling, "bootstrap_indices", lambda *a, **k: calls.append(True) or original(*a, **k)
    )
    with pytest.raises(ValueError):
        paired_population_interval(rows, **options)
    assert not calls


@pytest.mark.parametrize(
    "mutation",
    [
        "fit_hash",
        "unknown_fit",
        "no_fit",
        "calibration_missing",
        "calibration_hash",
        "calibration_path",
        "extra_condition",
    ],
)
def test_paired_fixed_condition_guards(mutation):
    rows, options = paired_fixture()
    condition = options["conditional_on"]
    if mutation == "fit_hash":
        condition["fit_model_hashes"][0] = "f" * 64
    elif mutation in ("unknown_fit", "no_fit"):
        value = options["contract"].as_dict()
        if mutation == "unknown_fit":
            for n in value["nodes"]:
                if n["key"]["kind"] == "fit":
                    n["definition_sha256"] = None
        else:
            for o in value["observations"]:
                o["units"]["fit"] = []
                o["unknown_reasons"]["fit"] = "not recorded"
        options["contract"] = InferenceContract.from_dict(value)
    elif mutation == "calibration_missing":
        del condition["calibration_seal"]
    elif mutation == "calibration_hash":
        condition["calibration_seal"]["sha256"] = "missing"
    elif mutation == "calibration_path":
        condition["calibration_seal"]["path"] = "../private.json"
    else:
        condition["recalibration"] = True
    with pytest.raises(ValueError):
        paired_population_interval(rows, **options)


def test_paired_public_boundary_and_input_immutability():
    rows, options = paired_fixture()
    before = store.json_bytes(rows)
    contract_before = options["contract"].sha256
    output = paired_population_interval(rows, **options)
    encoded = json.dumps(output["public"])
    for secret in [
        "private-owner",
        "private-population",
        "private-world",
        "private-threshold",
        "private estimand",
        "single_world",
        "auc",
    ]:
        assert secret not in encoded
    assert "private-owner" in json.dumps(output["private"])
    output["private"]["receipt"]["conditional_on"]["fit_model_hashes"].clear()
    assert options["conditional_on"]["fit_model_hashes"]
    assert store.json_bytes(rows) == before
    assert options["contract"].sha256 == contract_before
    assert (
        paired_population_interval(rows, **options)["public"]["population_confirmation"]
        == "not_established"
    )


def test_paired_v1_arithmetic_and_source_compatibility():
    rows, options = paired_fixture((0.125, 0.25, 0.5), [1, 2, 3])
    config = {
        "seed": 47,
        "statistics": {
            "bootstrap_draws": 101,
            "confidence": 0.95,
            "minimum_clusters": 3,
            "maximum_interval_width": 1,
        },
    }
    old_rows = [
        {
            "population": r["population"]["id"],
            "arm": r["arm"],
            "transfer_axis": "fixture",
            "family": "fixture",
            **r["metrics"],
            "tpr": r["metrics"]["auc"],
        }
        for r in rows
    ]
    old = generalization.paired_summary(old_rows, config)
    new = paired_population_interval(rows, **options)
    for arm in options["arms"]:
        for metric in options["metrics"]:
            expected = next(r for r in old if r["arm"] == arm)["contrasts"][metric]
            assert entry(new, arm, metric)["mean"] == pytest.approx(expected["mean"])
            assert entry(new, arm, metric)["paired_minus_baseline"] == pytest.approx(
                expected["paired_minus_direct"]
            )
            assert entry(new, arm, metric)["interval"] == pytest.approx(expected["interval"])


def test_paired_common_resampling_copy_identity_and_allocation_guards():
    assert resampling.copy_instance_ids(np.array([1, 1])) == [
        {"source_index": 1, "copy_instance": 0},
        {"source_index": 1, "copy_instance": 1},
    ]
    for kwargs in [
        {"cluster_count": 3, "draws": 1, "seed": 0, "mode": "exhaustive", "max_index_cells": 80},
        {"cluster_count": 3, "draws": 2, "seed": 0, "max_index_cells": 5},
        {"cluster_count": True, "draws": 2, "seed": 0},
        {"cluster_count": 3, "draws": 2, "seed": -1},
    ]:
        with pytest.raises(ValueError):
            resampling.bootstrap_indices(**kwargs)
    assert resampling.percentile_interval([-1.7e308, 1.7e308], 0.95) == pytest.approx(
        [-1.615e308, 1.615e308]
    )


def test_paired_shared_query_identity_is_preserved_without_query_resampling():
    rows, options = paired_fixture()
    value = options["contract"].as_dict()
    shared = {}
    for observation in value["observations"]:
        pop = observation["units"]["population"][0]["id"]
        query = shared.setdefault(pop, observation["units"]["query"][0])
        old_query = observation["units"]["query"][0]
        if old_query != query:
            # The actual shared query has the union of declared source/lifecycle parents.
            for edge in value["relationships"]:
                if edge["child"] == old_query:
                    edge["child"] = query
            value["nodes"] = [n for n in value["nodes"] if n["key"] != old_query]
        observation["units"]["query"] = [query]
        for row in rows:
            if row["world_id"] == observation["world_id"]:
                row["query_ids"] = [query]
    value["relationships"] = list(
        {store.fingerprint(e): e for e in value["relationships"]}.values()
    )
    options["contract"] = InferenceContract.from_dict(value)
    result = paired_population_interval(rows, **options)
    assert result["private"]["receipt"]["cluster_count"] == 3
    assert result["private"]["receipt"]["resample_levels"] == ["population"]
    assert result["private"]["receipt"]["index_shape"] == [101, 3]
    assert entry(result)["paired_minus_baseline"] == pytest.approx(0.1)


def test_paired_multiple_query_order_is_exact_not_set_correspondence():
    rows, options = paired_fixture()
    value = options["contract"].as_dict()
    observation = value["observations"][0]
    old_query = observation["units"]["query"][0]
    new_query = old_query | {"id": old_query["id"] + "-second"}
    value["nodes"].append({"key": new_query, "definition_sha256": None, "details": {}})
    value["relationships"].extend(
        e | {"child": new_query} for e in list(value["relationships"]) if e["child"] == old_query
    )
    second = copy.deepcopy(observation)
    second["id"] += "-second"
    second["units"]["query"] = [new_query]
    value["observations"].insert(1, second)
    options["contract"] = InferenceContract.from_dict(value)
    for row in rows[:4]:
        row["query_ids"] = [old_query, new_query]
    paired_population_interval(rows, **options)
    rows[0]["query_ids"].reverse()
    with pytest.raises(ValueError, match="ordered query"):
        paired_population_interval(rows, **options)


def test_paired_full_release_duplication_with_nonconstant_values():
    rows, options = paired_fixture((0.125, 0.25, 0.5), [1, 2, 3])
    for row in rows:
        r = int(row["release_id"].split("-")[-1])
        row["metrics"]["auc"] += r / 16 if row["arm"] == "direct" else r / 8
        row["metrics"]["fpr"] -= r / 32
    before = paired_population_interval(rows, **options, mode="exhaustive")
    extended = rows + [copy.deepcopy(r) | {"occurrence_id": "second"} for r in rows]
    after = paired_population_interval(extended, **options, mode="exhaustive")
    assert before["private"]["results"] == after["private"]["results"]
    assert before["private"]["index_matrix"] == after["private"]["index_matrix"]


def test_paired_other_roles_and_oversized_integer_rejected():
    rows, options = paired_fixture()
    value = options["contract"].as_dict()
    value["observations"][0]["role"] = "calibration"
    options["contract"] = InferenceContract.from_dict(value)
    moved_fit = value["observations"][0]["units"]["fit"][0]
    moved_hash = next(n["definition_sha256"] for n in value["nodes"] if n["key"] == moved_fit)
    options["conditional_on"]["fit_model_hashes"].remove(moved_hash)
    with pytest.raises(ValueError, match="correspondence"):
        paired_population_interval(rows, **options)
    rows, options = paired_fixture()
    rows[0]["metrics"]["auc"] = 10**1000
    with pytest.raises(ValueError, match="Finite"):
        paired_population_interval(rows, **options)


@pytest.mark.parametrize(
    "change",
    [
        {"confidence": 0},
        {"confidence": 1},
        {"confidence": float("nan")},
        {"confidence": True},
        {"seed": -1},
        {"seed": True},
        {"draws": 0},
        {"draws": 1.0},
        {"mode": "query"},
        {"baseline_arm": "unknown"},
        {"arms": ["direct", "direct"]},
        {"metrics": []},
    ],
)
def test_paired_invalid_settings_do_not_start_analysis(change):
    rows, options = paired_fixture()
    with pytest.raises(ValueError):
        paired_population_interval(rows, **(options | change))


def test_paired_finite_mean_extremes_subnormal_and_cancellation():
    maximum = float.fromhex("0x1.fffffffffffffp+1023")
    minimum = float.fromhex("0x0.0000000000001p-1022")
    assert resampling.percentile_interval([minimum] * 3, 0.5) == [minimum, minimum]
    assert resampling.percentile_interval([minimum, 2 * minimum, 4 * minimum], 0.5) == [
        2 * minimum,
        3 * minimum,
    ]
    assert resampling.percentile_interval([maximum] * 3, 0.5) == [maximum, maximum]
    assert resampling.finite_mean([maximum] * 3) == maximum
    assert resampling.finite_mean([minimum] * 2) == minimum
    assert resampling.finite_mean([maximum, -maximum, 3 * minimum]) == minimum
    assert resampling.finite_mean([maximum, maximum, -maximum]) == maximum / 3
    rows, options = paired_fixture((0, 0, 0))
    for row in rows:
        row["metrics"]["auc"] = maximum
    result = paired_population_interval(rows, **options)
    assert entry(result)["mean"] == maximum
    assert entry(result)["paired_minus_baseline"] == 0
    for row in rows:
        row["metrics"]["auc"] = minimum
    result = paired_population_interval(rows, **options)
    assert entry(result)["mean"] == minimum
    assert entry(result)["paired_minus_baseline"] == 0


def test_paired_public_and_private_interval_lists_do_not_alias():
    rows, options = paired_fixture()
    result = paired_population_interval(rows, **options)
    expected = copy.deepcopy(result["private"]["results"])
    result["public"]["results"][0]["interval"][0] = 12345
    assert result["private"]["results"] == expected


# B03: literal independent review fixture; original B02 tests above are unchanged.
def auc_fixture(arm="A"):
    pairs = (
        [(1, 0), (101, 100), (201, 200), (300, 301)]
        if arm == "A"
        else [(0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.8, 0.2)]
    )
    return [
        {
            "release_id": f"r{i}",
            "population_id": "p1" if i < 4 else "p2",
            "dataset_id": "d1" if i < 4 else "d2",
            "auc": (1 if i < 4 else 0) if arm == "A" else (0.5 if i < 4 else 1),
            "raw": {
                "query_ids": ["m0", "m1", "n0", "n1"],
                "score_query_ids": ["m0", "m1", "n0", "n1"],
                "labels": [1, 1, 0, 0],
                "scores": [member, member, nonmember, nonmember],
                "game_id": "game-v1",
                "score_scale_id": "shared-owner-scale-v1",
                "score_direction": "higher_is_positive",
            },
        }
        for i, (member, nonmember) in enumerate(pairs, 1)
    ]


def auc_run(rows=None, *, arm="A", estimand="release_macro", corpus_map=None, weights=None):
    from shadow_zoo.inference_statistics import aggregate_auc

    return aggregate_auc(
        auc_fixture(arm) if rows is None else rows,
        analysis_id="auc-fixture",
        estimand=estimand,
        corpus_map=corpus_map or {"d1": "C1", "d2": "C2"},
        weights=weights,
    )


def auc_pair_oracle(rows, release_weights=None):
    positives, negatives = [], []
    for row in rows:
        raw = row["raw"]
        weight = (
            Fraction(1)
            if release_weights is None
            else Fraction(release_weights[row["release_id"]], len(raw["labels"]))
        )
        for label, score in zip(raw["labels"], raw["scores"], strict=True):
            (positives if label else negatives).append((score, weight))
    numerator = sum(
        (
            pw * nw * (1 if p > n else Fraction(1, 2) if p == n else 0)
            for p, pw in positives
            for n, nw in negatives
        ),
        Fraction(),
    )
    denominator = sum((w for _, w in positives), Fraction()) * sum(
        (w for _, w in negatives), Fraction()
    )
    return numerator / denominator


@pytest.mark.parametrize(
    "arm,estimand,expected",
    [
        ("A", "release_macro", 0.75),
        ("B", "release_macro", 0.625),
        ("A", "explicit_pool", 0.5625),
        ("B", "explicit_pool", 0.71875),
        ("A", "corpus_macro", 0.5),
        ("B", "corpus_macro", 0.75),
    ],
)
def test_auc_authoritative_four_release_estimands(arm, estimand, expected):
    output = auc_run(arm=arm, estimand=estimand)
    value = output["private"]
    assert value["status"] == "complete" and value["auc"] == expected
    assert value["counts"]["unique_releases"] == 4
    assert value["counts"]["dataset_ids"] == value["counts"]["corpora"] == 2
    assert value["release_details"][0]["pair_counts"]["raw_pair_count"] == 4
    assert (
        sum(
            Fraction(
                x["normalized_weight_exact"]["numerator"],
                x["normalized_weight_exact"]["denominator"],
            )
            for x in value["weights"]["units"]
        )
        == 1
    )
    if estimand == "explicit_pool":
        counts = value["pool_pair_counts"]
        assert counts["raw_pair_count"] == 64
        assert counts["raw_win_count"] == (36 if arm == "A" else 28)
        assert counts["raw_tie_count"] == (0 if arm == "A" else 36)
        assert value["auc"] == float(auc_pair_oracle(auc_fixture(arm)))


@pytest.mark.parametrize("arm", ["A", "B"])
@pytest.mark.parametrize(
    "estimand", ["release_macro", "population_macro", "corpus_macro", "explicit_pool"]
)
def test_auc_repeat_each_score_twice_preserves_ratio(arm, estimand):
    rows = auc_fixture(arm)
    before = auc_run(rows, estimand=estimand)
    for row in rows:
        raw = row["raw"]
        for key in ("labels", "scores"):
            raw[key] = [v for v in raw[key] for _ in range(2)]
        raw["query_ids"] = [f"{q}:copy{i}" for q in raw["query_ids"] for i in range(2)]
        raw["score_query_ids"] = raw["query_ids"].copy()
    after = auc_run(rows, estimand=estimand)
    assert after["private"]["auc"] == before["private"]["auc"]
    assert after["private"]["release_details"][0]["pair_counts"]["raw_pair_count"] == 16
    if estimand == "explicit_pool":
        assert after["private"]["pool_pair_counts"]["raw_pair_count"] == 256


@pytest.mark.parametrize("arm", ["A", "B"])
def test_auc_strict_release_transform_preserves_macro_but_offsets_change_pool(arm):
    rows = auc_fixture(arm)
    before = {
        e: auc_run(rows, estimand=e)["private"]["auc"]
        for e in ("release_macro", "corpus_macro", "explicit_pool")
    }
    for row in rows:
        scores = row["raw"]["scores"]
        row["raw"]["scores"] = [2 * (score - min(scores)) for score in scores]
    for estimand in ("release_macro", "corpus_macro"):
        assert auc_run(rows, estimand=estimand)["private"]["auc"] == before[estimand]
    assert auc_run(rows, estimand="explicit_pool")["private"]["auc"] != before["explicit_pool"]


def test_auc_population_release_order_and_explicit_normalization():
    rows = auc_fixture()
    for row, population in zip(rows, ["p0", "p0", "p1", "p2"], strict=True):
        row["population_id"] = population
    result = auc_run(rows, estimand="population_macro")["private"]
    assert result["auc"] == float(Fraction(2, 3))
    assert [x["release_count"] for x in result["macro_units"]] == [2, 1, 1]
    weighted = auc_run(rows, estimand="population_macro", weights={"p0": 1, "p1": 2, "p2": 3})[
        "private"
    ]
    assert weighted["auc"] == 0.5 and weighted["weights"]["input_weight_total"] == 6
    corpus = auc_run(rows, estimand="corpus_macro", weights={"C1": 3, "C2": 1})["private"]
    release = auc_run(rows, weights={"r1": 1, "r2": 1, "r3": 1, "r4": 3})["private"]
    assert corpus["auc"] == 0.75 and release["auc"] == 0.5
    reordered = auc_run(list(reversed(rows)), estimand="population_macro")["private"]
    assert reordered["auc"] == result["auc"] and reordered["macro_units"] == result["macro_units"]


@pytest.mark.parametrize(
    "estimand", ["release_macro", "population_macro", "corpus_macro", "explicit_pool"]
)
def test_auc_aliases_do_not_create_corpora_or_release_votes(estimand):
    rows = auc_fixture()
    for row in copy.deepcopy(rows[:3]):
        row["dataset_id"] = "d1-alias"
        rows.append(row)
    value = auc_run(rows, estimand=estimand, corpus_map={"d1": "C1", "d1-alias": "C1", "d2": "C2"})[
        "private"
    ]
    assert value["auc"] == auc_run(estimand=estimand)["private"]["auc"]
    assert value["counts"] == {
        "input_release_rows": 7,
        "unique_releases": 4,
        "dataset_ids": 3,
        "corpora": 2,
        "populations": 2,
        "coalesced_alias_rows": 3,
    } | ({"query_incidences": 16} if estimand == "explicit_pool" else {})


def test_auc_explicit_pool_query_vs_release_mass_weighting_and_ties():
    rows = auc_fixture("B")
    raw = rows[-1]["raw"]
    raw["labels"] *= 2
    raw["scores"] *= 2
    raw["query_ids"] = [str(i) for i in range(8)]
    raw["score_query_ids"] = raw["query_ids"].copy()
    default = auc_run(rows, estimand="explicit_pool")["private"]
    assert default["auc"] == float(auc_pair_oracle(rows))
    assert default["weights"]["units"][-1]["normalized_weight"] == 0.4
    weights = {"r1": 1, "r2": 2, "r3": 3, "r4": 4}
    weighted = auc_run(rows, estimand="explicit_pool", weights=weights)["private"]
    assert weighted["auc"] == float(auc_pair_oracle(rows, weights))
    assert weighted["weight_unit"] == "release_mixture_mass"
    assert default["weight_unit"] == "query_incidence"
    assert weighted["weights"]["input_weight_total"] == 10


def test_auc_summary_only_macros_do_not_fabricate_raw_pair_support():
    rows = auc_fixture()
    for row in rows:
        row["raw"] = None
    assert auc_run(rows)["private"]["auc"] == 0.75
    assert all(x["pair_counts"] is None for x in auc_run(rows)["private"]["release_details"])
    assert (
        auc_run(rows, estimand="explicit_pool")["private"]["reason"] == "pool_requires_raw_scores"
    )


@pytest.mark.parametrize(
    "change,reason",
    [
        ("unknown_scale", "unknown_pool_score_scale"),
        ("mixed_scale", "mixed_pool_score_scales"),
        ("unknown_game", "unknown_pool_game"),
        ("mixed_game", "mixed_pool_games"),
        ("direction", "unknown_or_unsupported_score_direction"),
        ("query_order", "ordered_query_alignment_mismatch"),
        ("query_duplicate", "invalid_query_roster"),
        ("labels_bool", "invalid_binary_labels"),
        ("labels_two", "invalid_binary_labels"),
        ("scores_nan", "nonfinite_or_nonnumeric_score"),
        ("scores_huge", "nonfinite_or_nonnumeric_score"),
        ("score_missing", "incomplete_raw_fields"),
        ("length", "raw_length_mismatch"),
        ("auc_mismatch", "summary_raw_auc_mismatch"),
        ("same_dataset", "duplicate_release_dataset"),
        ("alias_conflict", "conflicting_release_alias"),
        ("auc_bool", "invalid_auc"),
    ],
)
def test_auc_rejection_reasons_are_structured(change, reason):
    rows, mapping = auc_fixture(), {"d1": "C1", "d2": "C2"}
    raw = rows[0]["raw"]
    if change == "unknown_scale":
        raw["score_scale_id"] = "unknown"
    elif change == "mixed_scale":
        raw["score_scale_id"] = "other-native-scale"
    elif change == "unknown_game":
        raw["game_id"] = None
    elif change == "mixed_game":
        raw["game_id"] = "different-game"
    elif change == "direction":
        raw["score_direction"] = "lower_is_positive"
    elif change == "query_order":
        raw["score_query_ids"].reverse()
    elif change == "query_duplicate":
        raw["query_ids"][1] = raw["query_ids"][0]
    elif change == "labels_bool":
        raw["labels"][0] = True
    elif change == "labels_two":
        raw["labels"][0] = 2
    elif change == "scores_nan":
        raw["scores"][0] = float("nan")
    elif change == "scores_huge":
        raw["scores"][0] = 10**10000
    elif change == "score_missing":
        del raw["scores"]
    elif change == "length":
        raw["scores"].pop()
    elif change == "auc_mismatch":
        rows[0]["auc"] = 0.9
    elif change == "auc_bool":
        rows[0]["auc"] = True
    elif change == "same_dataset":
        rows.append(copy.deepcopy(rows[0]))
    elif change == "alias_conflict":
        row = copy.deepcopy(rows[0])
        row["dataset_id"] = "alias"
        row["population_id"] = "different"
        rows.append(row)
        mapping["alias"] = "C1"
    result = auc_run(rows, estimand="explicit_pool", corpus_map=mapping)
    assert result["private"]["status"] == "rejected" and result["public"]["auc"] is None
    assert result["private"]["reason"] == reason
    store.json_bytes(result)


@pytest.mark.parametrize(
    "weight,reason",
    [
        (True, "invalid_weight"),
        (-1, "negative_weight"),
        (float("nan"), "invalid_weight"),
        (float("inf"), "invalid_weight"),
        (0, "zero_weight_total"),
        (float.fromhex("0x1.fffffffffffffp+1023"), "nonfinite_weight_total"),
    ],
)
def test_auc_weight_total_guards(weight, reason):
    result = auc_run(weights={f"r{i}": weight for i in range(1, 5)})["private"]
    assert result["reason"] == reason and result["status"] == "rejected"


@pytest.mark.parametrize("estimand", [None, {}, "inferred_pool"])
def test_auc_unknown_estimand_is_not_inferred(estimand):
    assert auc_run(estimand=estimand)["public"]["reason"] == "unknown_estimand"


def test_auc_single_class_release_vs_global_and_zero_effective_class():
    rows = auc_fixture()[:2]
    for i, row in enumerate(rows):
        row["auc"] = None
        row["raw"]["labels"] = [i] * 4
    assert (
        auc_run(rows, estimand="explicit_pool", corpus_map={"d1": "C1"})["private"]["status"]
        == "complete"
    )
    assert auc_run(rows, corpus_map={"d1": "C1"})["private"]["reason"] == "missing_release_auc"
    result = auc_run(
        rows, estimand="explicit_pool", corpus_map={"d1": "C1"}, weights={"r1": 1, "r2": 0}
    )["private"]
    assert result["reason"] == "requires_two_positive_weight_classes"
    assert result["pool_pair_counts"]["positive_count"] == 4
    for row in rows:
        row["raw"]["labels"] = [0] * 4
    assert (
        auc_run(rows, estimand="explicit_pool", corpus_map={"d1": "C1"})["private"]["reason"]
        == "requires_two_positive_weight_classes"
    )


def test_auc_extreme_native_integer_order_and_weighted_half_ties():
    from shadow_zoo.methods.common.auc_aggregation import pair_count_auc

    assert pair_count_auc([1, 0], [2**53 + 1, 2**53])["auc"] == 1
    assert pair_count_auc([1, 0], [1.7e308, -1.7e308])["auc"] == 1
    assert pair_count_auc([1, 0], [float.fromhex("0x0.0000000000001p-1022"), 0])["auc"] == 1
    value = pair_count_auc(
        [1, 1, 0, 0],
        [0.5, 0.8, 0.5, 0.2],
        weights=[Fraction(1, 10), Fraction(2, 10), Fraction(3, 10), Fraction(4, 10)],
    )
    assert value["raw_win_count"] == 3 and value["raw_tie_count"] == 1
    assert value["auc_exact"] == {"numerator": 13, "denominator": 14}


def test_auc_macro_weights_and_mapping_rosters_and_missing_auc_are_not_dropped():
    assert auc_run(weights={"r1": 1})["public"]["reason"] == "weight_roster_mismatch"
    assert auc_run(corpus_map={"d1": "C1"})["public"]["reason"] == "missing_corpus_mapping"
    assert (
        auc_run(corpus_map={"d1": "C1", "d2": "C2", "unused": "C3"})["public"]["reason"]
        == "corpus_map_roster_mismatch"
    )
    rows = auc_fixture()
    rows[0]["raw"] = None
    rows[0]["auc"] = None
    assert (
        auc_run(rows, weights={"r1": 0, "r2": 1, "r3": 1, "r4": 1})["public"]["reason"]
        == "missing_release_auc"
    )


def test_auc_private_public_are_detached_and_labels_scores_not_exported():
    rows = auc_fixture()
    before = copy.deepcopy(rows)
    result = auc_run(rows, estimand="explicit_pool")
    assert rows == before

    def strings(value):
        if type(value) is dict:
            return set(value) | set().union(*(strings(v) for v in value.values()))
        if type(value) is list:
            return set().union(*(strings(v) for v in value))
        return {value} if type(value) is str else set()

    assert set(result["public"]) == {
        "schema_version",
        "estimand",
        "status",
        "reason",
        "auc",
        "counts",
        "identity_authentication",
        "score_scale_validity",
        "population_confirmation",
        "analysis_id_sha256",
        "weights_sha256",
        "private_sha256",
    }
    assert not {
        "m0",
        "n0",
        "game-v1",
        "shared-owner-scale-v1",
        "C1",
        "d1",
        "scores",
        "labels",
    } & strings(result["public"])
    result["public"]["counts"]["corpora"] = 999
    assert result["private"]["counts"]["corpora"] == 2
    result["private"]["release_details"][0]["dataset_ids"].append("changed")
    assert auc_run(rows)["private"]["release_details"][0]["dataset_ids"] == ["d1"]


@pytest.mark.parametrize("estimand", ["release_macro", "explicit_pool"])
def test_auc_legacy_trapezoid_one_ulp_is_not_a_summary_contradiction(estimand):
    rows = auc_fixture()[:1]
    raw = rows[0]["raw"]
    raw["query_ids"] = raw["score_query_ids"] = [str(i) for i in range(5)]
    raw["labels"], raw["scores"] = [1, 1, 0, 0, 0], [0, 0, 0, 0, 1]
    rows[0]["auc"] = 0.33333333333333337
    result = auc_run(rows, estimand=estimand, corpus_map={"d1": "C1"})["private"]
    assert result["status"] == "complete"
    assert result["auc"] == (
        0.33333333333333337 if estimand == "release_macro" else float(Fraction(1, 3))
    )
    detail = result["release_details"][0]
    assert detail["summary_auc"] == 0.33333333333333337
    assert detail["pair_counts"]["auc_exact"] == {"numerator": 1, "denominator": 3}
    assert detail["summary_raw_consistency"]["status"] == "within_declared_rounding_tolerance"


@pytest.mark.parametrize("steps,accepted", [(0, True), (4, True), (5, False)])
def test_auc_explicit_ulp_boundary_and_score_representation(steps, accepted):
    import math

    from shadow_zoo.methods.common.auc_aggregation import AggregationError, summary_consistency

    summary = float(Fraction(1, 3))
    for _ in range(steps):
        summary = math.nextafter(summary, 1)
    if accepted:
        result = summary_consistency(summary, float(Fraction(1, 3)))
        assert result["max_ulps"] == 4
    else:
        with pytest.raises(AggregationError, match="summary_raw_auc_mismatch"):
            summary_consistency(summary, float(Fraction(1, 3)))
    assert (
        auc_run(estimand="explicit_pool")["private"]["pool_pair_counts"]["score_representation"]
        == "native_python_int_or_binary64"
    )


# B05: finite zero-FP arithmetic; all preceding B02/B03 tests remain unchanged.
@pytest.mark.parametrize("target,expected", [(0.01, 299), (0.001, 2995), (0.0001, 29956)])
def test_zero_fp_required_native_support(target, expected):
    from shadow_zoo.inference_statistics import required_zero_fp_support

    assert required_zero_fp_support(target, 0.05) == expected


def test_zero_fp_native_endpoints_and_exact_boundary_cases():
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper

    assert zero_fp_upper(0, 100, 0.05) == pytest.approx(0.029513049607039935, rel=1e-15)
    assert zero_fp_upper(0, 1, 0.05) == pytest.approx(0.95, abs=1e-15)
    assert required_zero_fp_support(0.25, 27 / 64) == 3
    assert required_zero_fp_support(0.5, 2**-29) == 29


def test_zero_fp_accepts_numpy_integrals_and_lossless_real_probabilities():
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper

    expected = zero_fp_upper(0, 100, 0.05)
    assert zero_fp_upper(np.int32(0), np.int64(100), np.float64(0.05)) == expected
    assert zero_fp_upper(0, 100, np.float32(0.05)) == zero_fp_upper(0, 100, float(np.float32(0.05)))
    assert zero_fp_upper(0, 100, Fraction(1, 8)) == zero_fp_upper(0, 100, 0.125)
    assert required_zero_fp_support(Fraction(1, 4), Fraction(27, 64)) == 3
    assert required_zero_fp_support(np.float32(0.5), np.float64(2**-29)) == 29
    # A Python float already denotes its actual binary64, including float0.1.
    assert zero_fp_upper(0, 100, 0.1) > 0
    assert zero_fp_upper(0, 100, Fraction.from_float(0.1)) == zero_fp_upper(0, 100, 0.1)
    assert zero_fp_upper(0, np.int64(2**63 - 1), 0.05) > 0
    assert 0 < zero_fp_upper(0, 10**310, 0.05) < 1e-309


@pytest.mark.parametrize(
    "fp_count,support",
    [
        (False, 100), (True, 100), (0, True), (0, False), (0.0, 100), (0, 100.0),
        (1, 100), (-1, 100), (0, 0), (0, -1), (0, Fraction(100)),
    ],
)
def test_zero_fp_invalid_counts_are_domain_errors(fp_count, support):
    from shadow_zoo.inference_statistics import zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialInputError

    with pytest.raises(BinomialInputError):
        zero_fp_upper(fp_count, support, 0.05)


@pytest.mark.parametrize(
    "value",
    [
        False, True, np.bool_(False), 0, 1, -0.1, 1.1,
        float("nan"), float("inf"), -float("inf"), "0.05", None,
    ],
)
@pytest.mark.parametrize("field", ["alpha", "target"])
def test_zero_fp_invalid_probability_domains(value, field):
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialInputError

    with pytest.raises(BinomialInputError):
        if field == "alpha":
            zero_fp_upper(0, 100, value)
        else:
            required_zero_fp_support(value, 0.05)


def test_zero_fp_decimal_is_not_the_declared_real_domain():
    from decimal import Decimal

    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialInputError

    with pytest.raises(BinomialInputError):
        zero_fp_upper(0, 100, Decimal("0.05"))
    with pytest.raises(BinomialInputError):
        required_zero_fp_support(Decimal("0.01"), 0.05)


@pytest.mark.parametrize("value", [Fraction(1, 10), Fraction(1, 10**1000), 1 - Fraction(1, 2**200)])
@pytest.mark.parametrize("field", ["alpha", "target"])
def test_zero_fp_valid_real_not_binary64_is_numerical_failure(value, field):
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialNumericalError

    with pytest.raises(BinomialNumericalError) as caught:
        if field == "alpha":
            zero_fp_upper(0, 100, value)
        else:
            required_zero_fp_support(value, 0.05)
    assert caught.value.details == {
        "status": "numerical_failure", "reason": "binary64_probability_not_lossless"
    }
    assert not isinstance(caught.value, ValueError)


def test_zero_fp_wide_real_is_not_silently_rounded():
    from shadow_zoo.inference_statistics import zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialNumericalError

    value = np.longdouble("0.1")
    if value.as_integer_ratio() == float(value).as_integer_ratio():
        assert zero_fp_upper(0, 100, value) == zero_fp_upper(0, 100, float(value))
    else:
        with pytest.raises(BinomialNumericalError, match="binary64_probability_not_lossless"):
            zero_fp_upper(0, 100, value)


def test_zero_fp_monotonicity_tiny_positive_and_huge_count_failure():
    import math

    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialNumericalError

    endpoints = [zero_fp_upper(0, n, 0.05) for n in (10, 100, 1000)]
    assert 1 > endpoints[0] > endpoints[1] > endpoints[2] > 0
    assert zero_fp_upper(0, 100, 0.01) > zero_fp_upper(0, 100, 0.1)
    assert required_zero_fp_support(0.001, 0.05) > required_zero_fp_support(0.01, 0.05)
    minimum = math.ulp(0.0)
    assert 0 < zero_fp_upper(0, 100, minimum) < 1
    assert required_zero_fp_support(minimum, 0.05) > 10**300
    with pytest.raises(BinomialNumericalError):
        zero_fp_upper(0, 1, minimum)
    with pytest.raises(BinomialNumericalError):
        zero_fp_upper(0, 10**10000, 0.05)


def test_zero_fp_shared_count_normalizer_has_explicit_zero_policy():
    from shadow_zoo.methods.common.binomial import BinomialInputError
    from shadow_zoo.methods.common.binomial_inputs import normalize_count

    assert normalize_count(np.int64(0), "support") == 0
    assert type(normalize_count(np.int64(100), "support")) is int
    assert normalize_count(10**1000, "support") == 10**1000
    with pytest.raises(BinomialInputError):
        normalize_count(0, "support", allow_zero=False)
    with pytest.raises(BinomialInputError):
        normalize_count(-1, "support")


def test_zero_fp_preserves_public_n_and_q_keyword_api():
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper

    assert zero_fp_upper(fp_count=0, n=100, alpha=0.05) == zero_fp_upper(0, 100, 0.05)
    assert required_zero_fp_support(q=0.01, alpha=0.05) == 299


def test_zero_fp_lossy_integral_subclass_conversion_is_rejected():
    from shadow_zoo.inference_statistics import zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialInputError
    from shadow_zoo.methods.common.binomial_inputs import normalize_count

    class ReturnsZero(int):
        def __int__(self):
            return 0

    class ReturnsOne(int):
        def __int__(self):
            return 1

    class EqualityAlsoLies(ReturnsZero):
        def __eq__(self, other):
            return True

        def __ne__(self, other):
            return False

    for count in (ReturnsZero(1), ReturnsOne(2), EqualityAlsoLies(1)):
        with pytest.raises(BinomialInputError):
            normalize_count(count, "count")
    with pytest.raises(BinomialInputError):
        zero_fp_upper(ReturnsZero(1), 100, 0.05)
    with pytest.raises(BinomialInputError):
        zero_fp_upper(0, ReturnsOne(100), 0.05)
    with pytest.raises(BinomialInputError):
        zero_fp_upper(0, ReturnsOne(0), 0.05)


def test_zero_fp_integral_sign_is_checked_before_conversion():
    from shadow_zoo.methods.common.binomial import BinomialInputError
    from shadow_zoo.methods.common.binomial_inputs import normalize_count

    class MustNotConvert(int):
        def __int__(self):
            raise AssertionError("Out-of-domain actual values must fail before conversion")

        def __lt__(self, other):
            return False

    with pytest.raises(BinomialInputError):
        normalize_count(MustNotConvert(-1), "support")
    with pytest.raises(BinomialInputError):
        normalize_count(MustNotConvert(0), "support", allow_zero=False)


def test_zero_fp_honest_integral_subclasses_preserve_exact_counts():
    from shadow_zoo.methods.common.binomial_inputs import normalize_count

    class HonestInteger(int):
        pass

    assert normalize_count(HonestInteger(0), "support") == 0
    assert normalize_count(HonestInteger(10**1000), "support") == 10**1000
    assert type(normalize_count(HonestInteger(100), "support")) is int


@pytest.mark.parametrize("failure", [TypeError, ValueError, OverflowError])
@pytest.mark.parametrize("field", ["alpha", "target"])
def test_zero_fp_valid_real_blocked_float_transport_is_numerical_failure(failure, field):
    from shadow_zoo.inference_statistics import required_zero_fp_support, zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialNumericalError

    class BlockedFloat(float):
        def __float__(self):
            raise failure("Blocked Real transport")

    with pytest.raises(BinomialNumericalError) as caught:
        if field == "alpha":
            zero_fp_upper(0, 100, BlockedFloat(0.05))
        else:
            required_zero_fp_support(BlockedFloat(0.01), 0.05)
    assert caught.value.details == {
        "status": "numerical_failure", "reason": "binary64_probability_not_lossless"
    }
    assert isinstance(caught.value.__cause__, failure)
    assert not isinstance(caught.value, ValueError)


@pytest.mark.parametrize("failure", [TypeError, ValueError, OverflowError])
@pytest.mark.parametrize("field", ["fp_count", "support"])
def test_zero_fp_blocked_integral_transport_is_input_error(failure, field):
    from shadow_zoo.inference_statistics import zero_fp_upper
    from shadow_zoo.methods.common.binomial import BinomialInputError

    class BlockedInteger(int):
        def __int__(self):
            raise failure("Blocked Integral transport")

    with pytest.raises(BinomialInputError) as caught:
        if field == "fp_count":
            zero_fp_upper(BlockedInteger(0), 100, 0.05)
        else:
            zero_fp_upper(0, BlockedInteger(100), 0.05)
    assert caught.value.details == {
        "status": "rejected", "reason": "invalid_input",
        "field": "fp_count_zero_required" if field == "fp_count" else "support",
    }
    assert isinstance(caught.value.__cause__, failure)
    assert isinstance(caught.value, ValueError)
