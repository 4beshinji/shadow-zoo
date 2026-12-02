"""Evaluator-owned finite counterexamples; no method execution or score helper reuse."""

from fractions import Fraction as F
from itertools import product

import pytest


def accuracy(rows, field):
    if not rows:
        return {"support": 0, "value": None, "missing_reason": "no_targets"}
    return {"support": len(rows), "value": sum(F(r[field] == r["y"]) for r in rows) / len(rows),
            "missing_reason": None}


def pair_effect(rows, label_type="inclusion_arm"):
    # This is an oracle fixture reader, not the future production contrast API.
    if label_type != "inclusion_arm" or any(set(r) != {"target", "loss_plus", "loss_minus"}
                                             for r in rows):
        raise ValueError("Inclusion contrasts require paired arm losses, not attribute accuracy")
    return [r["loss_minus"] - r["loss_plus"] for r in rows]


def pairwise_auc(member_scores, control_scores):
    # Enumerate ties exactly rather than calling the code under evaluation.
    return sum(F(a > b) + F(a == b, 2) for a in member_scores for b in control_scores) / (
        len(member_scores) * len(control_scores)
    )


def test_background_sufficiency_gives_perfect_prediction_without_inclusion_effect():
    rows = [{"y": x, "background": x, "included": x, "excluded": x} for x in (0, 1)]
    assert accuracy(rows, "included")["value"] == 1
    assert accuracy(rows, "background")["value"] == 1
    assert pair_effect([{"target": str(i), "loss_plus": F(0), "loss_minus": F(0)}
                        for i in range(2)]) == [0, 0]
    assert pairwise_auc([0, 0], [0, 0]) == F(1, 2)


def test_id_only_release_identifies_membership_but_not_independent_coin_attribute():
    rows = []
    member_scores, control_scores = [], []
    for member_id, query_id, y0, y1 in product((0, 1), repeat=4):
        y = (y0, y1)[query_id]
        present = query_id == member_id
        rows.append({"y": y, "background": 0, "included": 0, "excluded": 0})
        (member_scores if present else control_scores).append(int(present))
    assert len(rows) == 16
    assert accuracy(rows, "included")["value"] == F(1, 2)
    assert pairwise_auc(member_scores, control_scores) == 1
    assert all(r["included"] == r["excluded"] == r["background"] for r in rows)


def test_independent_rounding_labels_are_separate_from_membership_labels():
    # The publication uses an independent reference draw and ignores membership.
    rows = []
    confusion = {(true, predicted): 0 for true, predicted in product((0, 1), repeat=2)}
    members, controls = [], []
    for processing, z, member, y in product((0, 1), (F(1, 4), F(3, 4)), (0, 1), (0, 1)):
        released = int(z > F(1, 2)) if processing else z
        predicted_processing = int(released in (0, 1))
        confusion[processing, predicted_processing] += 1
        # Even this perfect processing classifier carries no membership information.
        (members if member else controls).append(predicted_processing)
        rows.append({"y": y, "background": 0, "included": 0, "excluded": 0})
    assert len(rows) == 16
    assert confusion == {(0, 0): 8, (0, 1): 0, (1, 0): 0, (1, 1): 8}
    assert pairwise_auc(members, controls) == F(1, 2)
    assert accuracy(rows, "included")["value"] == F(1, 2)
    assert all(r["included"] == r["excluded"] for r in rows)


def test_minority_disclosure_preserves_exposed_target_distribution_and_support():
    rows, contrasts = [], []
    for target, y in product(range(10), (0, 1)):
        prediction = y if target == 0 else 0
        rows.append({"target": target, "y": y, "background": 0, "included": prediction})
        contrasts.append({"target": str(target), "loss_plus": F(prediction != y),
                          "loss_minus": F(0 != y)})
    effects = pair_effect(contrasts)
    assert accuracy(rows, "included")["value"] == F(11, 20)
    assert accuracy(rows, "background")["value"] == F(1, 2)
    assert sum(effects) / len(effects) == F(1, 20)
    per_target = [sum(effects[2 * t:2 * t + 2]) / 2 for t in range(10)]
    assert per_target == [F(1, 2)] + [F(0)] * 9
    exposed = [r for r in rows if r["target"] == 0]
    assert accuracy(exposed, "included") == {"support": 2, "value": F(1), "missing_reason": None}
    assert len({r["target"] for r in exposed}) == 1
    assert len({r["target"] for r in rows}) == 10
    assert pairwise_auc([1] + [0] * 9, [0] * 10) == F(11, 20)


def test_no_support_is_missing_not_a_zero_effect_or_chance_accuracy():
    assert accuracy([], "included") == {"support": 0, "value": None, "missing_reason": "no_targets"}
    assert pair_effect([]) == []


@pytest.mark.parametrize("wrong", [
    {"target": "t", "accuracy": F(1)},
    {"target": "t", "loss_plus": F(0)},
    {"target": "t", "mia_label": 1, "processing_label": 0},
])
def test_unpaired_accuracy_or_other_label_cannot_be_used_as_an_inclusion_effect(wrong):
    with pytest.raises(ValueError, match="paired arm losses"):
        pair_effect([wrong])
    with pytest.raises(ValueError, match="paired arm losses"):
        pair_effect([{"target": "t", "loss_plus": F(0), "loss_minus": F(1)}],
                    label_type="attribute_target")
