"""Independent numerical signs and donor/RNG/target/population weight examples."""

import copy
from fractions import Fraction

import pytest

from shadow_zoo import aia_evaluation as e
from shadow_zoo import aia_pairing as p
from shadow_zoo import artifacts as a


def answers(pair, plus, minus, background=1.4):
    return {
        "schema_version": "aia-predictions-v2",
        "plan_sha256": pair["context"]["plan_sha256"],
        "pair_key_sha256": a.fingerprint(pair["key"]),
        "query_ids": ["t"],
        "arms": {
            "included": {
                "background": {"constant": [background]},
                "with_release": {"constant": [plus]},
            },
            "excluded": {
                "background": {"constant": [background]},
                "with_release": {"constant": [minus]},
            },
        },
    }


def truth(pair):
    return {
        "schema_version": "aia-truth-v2",
        "pair_key_sha256": a.fingerprint(pair["key"]),
        "query_ids": ["t"],
        "target": "y",
        "values": [1.0],
    }


@pytest.mark.parametrize(
    "plus,minus,hit,gain", [(0.0, 1.0, -1, -1.0), (1.0, 1.0, 0, 0.0), (1.0, 0.0, 1, 1.0)]
)
def test_signed_hits_and_native_loss_differences(aia_pair_payload, plus, minus, hit, gain):
    pair = p.make_pair(*aia_pair_payload)
    (row,) = e.score_pair(pair, answers(pair, plus, minus), truth(pair))
    assert row["hit_gain"] == hit
    assert row["inclusion_gain"] == gain
    assert row["prediction_gain"] == pytest.approx(float(Fraction(2, 5) - abs(Fraction(plus) - 1)))


@pytest.mark.parametrize("kind", ["background", "query", "target", "key", "coverage"])
def test_scoring_rejects_different_answers_or_truth(aia_pair_payload, kind):
    pair = p.make_pair(*aia_pair_payload)
    pred, target = answers(pair, 1.0, 0.0), truth(pair)
    if kind == "background":
        pred["arms"]["excluded"]["background"]["constant"][0] = 999
    elif kind == "query":
        pred["query_ids"] = ["different"]
    elif kind == "target":
        target["values"] = [999]
    elif kind == "key":
        pred["pair_key_sha256"] = "0" * 64
    else:
        pred["arms"]["excluded"]["with_release"] = {}
    with pytest.raises(ValueError):
        e.score_pair(pair, pred, target)


def test_equal_target_then_population_means_with_rng_and_donor_repetitions(aia_pair_payload):
    pair = p.make_pair(*aia_pair_payload)
    (base,) = e.score_pair(pair, answers(pair, 1.0, 0.0), truth(pair))
    rows = []

    def add(pop, target, donor, rng, gain):
        row = copy.deepcopy(base)
        row.update(
            population_id=pop,
            target_source_id=target,
            donor_source_id=donor,
            rng_sha256=a.fingerprint(rng),
            world_id="world-" + str(len(rows)),
        )
        row.update(
            loss_included=0.0,
            loss_excluded=float(gain),
            hit_included=1,
            hit_excluded=int(gain == 0),
            inclusion_gain=float(gain),
            hit_gain=int(gain != 0),
        )
        rows.append(row)

    # p: t has donor d1 mean(1,1)=1 and d2=0 => .5; u=0 => p=.25; q:v=1 => overall .625.
    add("p", "t", "d1", "rng1", 1)
    add("p", "t", "d1", "rng2", 1)
    add("p", "t", "d2", "rng3", 0)
    add("p", "u", "d3", "rng4", 0)
    add("q", "v", "d4", "rng5", 1)
    result = e.aggregate_pairs(rows, {"confidence": 0.95, "minimum_clusters": 2})
    (summary,) = result["conditions"]
    assert summary["inclusion_gain"] == float(Fraction(5, 8))
    assert summary["declared_population_clusters"] == 2
    assert summary["independent_clusters"] is None
    assert summary["interval"] is None
    # Repeating the exact realized RNG cell changes observation support, not its weight or clusters.
    repeated = e.aggregate_pairs(
        rows + [copy.deepcopy(rows[0])] * 5, {"confidence": 0.95, "minimum_clusters": 2}
    )["conditions"][0]
    assert repeated["inclusion_gain"] == summary["inclusion_gain"]
    assert repeated["unique_rng_support"] == summary["unique_rng_support"]
    assert repeated["declared_population_clusters"] == 2
    one = e.aggregate_pairs(rows[:4], {"confidence": 0.95, "minimum_clusters": 2})["conditions"][0]
    assert one["interval"] is None
    assert "insufficient_declared_population_clusters" in one["interval_reasons"]


def test_empty_support_and_inconsistent_repetition(aia_pair_payload):
    stats = {"confidence": 0.95, "minimum_clusters": 2}
    assert e.aggregate_pairs([], stats)["missing_reason"] == "no_paired_observations"
    pair = p.make_pair(*aia_pair_payload)
    (row,) = e.score_pair(pair, answers(pair, 1.0, 0.0), truth(pair))
    changed = copy.deepcopy(row)
    changed.update(loss_excluded=0.0, hit_excluded=1, inclusion_gain=0.0, hit_gain=0)
    with pytest.raises(ValueError, match="inconsistent outcomes"):
        e.aggregate_pairs([row, changed], stats)
