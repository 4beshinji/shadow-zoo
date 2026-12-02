"""Finite paper oracles for metadata attached to unchanged interval kernels."""

import copy

import numpy as np
import pytest
from shadow_zoo import attribute_evaluation as aia
from shadow_zoo import generalization as g


# NIST score inversion, z=1: c=2*Phi(1)-1, represented to binary64.
# Hand-derived n=1 endpoints and n=4,k=2 endpoints (5 +/- sqrt(5))/10.
@pytest.mark.parametrize(
    "positives,support,expected",
    [(0, 0, None), (0, 1, [0.0, 0.5]), (1, 1, [0.5, 1.0]),
     (2, 4, [0.276393202250021, 0.723606797749979])],
)
def test_nist_hand_derived_wilson_boundaries(positives, support, expected):
    actual = g.rate_interval(positives, support, 0.6826894921370859)
    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected, abs=2e-15, rel=0)
        assert 0 <= actual[0] <= actual[1] <= 1


class FourResamples:
    """The four ordered index pairs for two population deltas."""

    def integers(self, low, high, size):
        assert (low, high, size) == (0, 2, (4, 2))
        return np.array([[0, 0], [0, 1], [1, 0], [1, 1]])


def report_fixture(monkeypatch, *, repeats=(1, 1), minimum_clusters=2, width=0.125):
    monkeypatch.setattr(g.np.random, "default_rng", lambda seed: FourResamples())
    rows = []
    for index, repeat in enumerate(repeats):
        for _ in range(repeat):
            for arm in g.ARMS:
                value = 0.5 if arm == "direct" else (0.25 if index == 0 else 0.75)
                rows.append({
                    "world": f"world{index}", "population": f"p{index}",
                    "family": "bootstrap", "transfer_axis": "new_draw", "arm": arm,
                    "auc": value, "tpr": value, "fpr": value, "threshold": 0.5,
                    "member_positives": 1, "member_support": 2,
                    "nonmember_positives": 0, "nonmember_support": 2,
                    "rare_member_positives": 0, "rare_member_support": 0,
                    "rare_nonmember_positives": 0, "rare_nonmember_support": 0,
                    "conditional_wilson_intervals": {
                        "member": g.rate_interval(1, 2, 0.5),
                        "nonmember": g.rate_interval(0, 2, 0.5),
                        "rare_member": None, "rare_nonmember": None,
                    },
                })
    stats = {"confidence": 0.5, "bootstrap_draws": 4,
             "minimum_clusters": minimum_clusters, "maximum_interval_width": width}
    report = {"metrics": rows,
              "summaries": g.paired_summary(rows, {"statistics": stats, "seed": 7})}
    return report, stats


def contrast(report):
    return next(s for s in report["summaries"] if s["arm"] == "single_world")["contrasts"]["auc"]


def test_four_resample_paper_oracle_retains_realized_noise(monkeypatch):
    report, stats = report_fixture(monkeypatch)
    # Observed population deltas [-a,+a], a=1/4, may include realized release noise.
    # Ordered resample means are [-1/4,0,0,+1/4]. Linear .25/.75 quantiles: +/-1/16.
    assert contrast(report)["interval"] == [-0.0625, 0.0625]
    exported = g.with_interval_semantics(report, stats, query_assumption="fixed_finite_census")
    meta = contrast(exported)["interval_semantics"]
    assert meta["realized_release_noise_may_contribute_to_observed_population_variation"]
    assert not meta["release_noise_component_separately_estimated"]
    assert "threshold_reestimation" in meta["excluded_uncertainty"]
    assert "inner_population_release_regeneration" in meta["excluded_uncertainty"]
    assert "nested_population_release_variance_decomposition" in meta["excluded_uncertainty"]


@pytest.mark.parametrize(
    "minimum_clusters,width,reason,legacy",
    [(2, 0.125, "sufficient_support_and_precision", "inconclusive"),
     (2, 0.0625, "insufficient_precision", "insufficient_support"),
     (3, 0.0625, "insufficient_support", "insufficient_support")],
)
def test_support_precision_and_inclusive_width_boundary(
    monkeypatch, minimum_clusters, width, reason, legacy,
):
    report, stats = report_fixture(monkeypatch, minimum_clusters=minimum_clusters, width=width)
    exported = g.with_interval_semantics(report, stats, query_assumption="unknown")
    assert contrast(exported)["assessment"] == legacy
    assert contrast(exported)["interval_semantics"]["reason_code"] == reason


def test_one_cluster_has_no_population_interval(monkeypatch):
    report, stats = report_fixture(monkeypatch, repeats=(1,), minimum_clusters=1)
    exported = g.with_interval_semantics(report, stats, query_assumption="unknown")
    assert contrast(exported)["interval"] is None
    assert contrast(exported)["interval_semantics"]["reason_code"] == "insufficient_support"
    assert contrast(exported)["interval_semantics"]["cluster_count"] == 1


def test_duplicate_release_and_unequal_counts_keep_equal_population_weight(monkeypatch):
    report, stats = report_fixture(monkeypatch, repeats=(3, 1))
    assert contrast(report)["paired_minus_direct"] == 0.0
    before = copy.deepcopy(report)
    evidence = {"path": "provenance.json", "sha256": "a" * 64, "bytes": 123}
    exported = g.with_interval_semantics(
        report, stats, query_assumption="unknown", independence_evidence_ref=evidence,
    )
    meta = contrast(exported)["interval_semantics"]
    assert meta["cluster_count"] == 2
    assert meta["population_weighting"] == "equal_population_means"
    assert meta["observed_release_counts_by_population_and_arm"] == {
        "p0": {"direct": 3, "single_world": 3}, "p1": {"direct": 1, "single_world": 1},
    }
    assert meta["population_independence_evidence_ref"] == evidence
    assert not meta["population_independence_verified_here"]
    assert report == before
    # Removing exactly the new metadata restores every legacy numerical/assessment field.
    exported.pop("interval_semantics_export")
    for row in exported["metrics"]:
        row.pop("conditional_interval_semantics")
    for summary in exported["summaries"]:
        for item in summary["contrasts"].values():
            item.pop("interval_semantics")
    assert exported == before


@pytest.mark.parametrize("assumption", ["fixed_finite_census", "iid_bernoulli_model", "unknown"])
def test_query_model_and_zero_support_are_explicit(monkeypatch, assumption):
    report, stats = report_fixture(monkeypatch)
    exported = g.with_interval_semantics(report, stats, query_assumption=assumption)
    row = exported["metrics"][0]["conditional_interval_semantics"]
    assert row["rare_member"]["interval"] is None
    assert row["rare_member"]["reason_code"] == "insufficient_support"
    assert row["nonmember"]["conditioned_on"]["threshold"]["fixed"]
    assert row["nonmember"]["query_sampling_assumptions"]["declaration"] == assumption
    assert not row["nonmember"]["formal_privacy_or_unknown_population_guarantee"]
    if assumption == "fixed_finite_census":
        assert row["nonmember"]["included_uncertainty"] == []
        interpretation = row["nonmember"]["query_sampling_assumptions"]["wilson_interpretation"]
        assert interpretation.startswith("reference_")


@pytest.mark.parametrize("loss", ["mae", "error"])
@pytest.mark.parametrize("grouped", [False, True])
@pytest.mark.parametrize("empty", [False, True])
def test_legacy_aia_null_maps_without_promoting_folds(loss, grouped, empty):
    row = {"primary_loss": loss, "mean_loss": None if empty else 0.5,
           "support": 0 if empty else 8,
           "paired_loss_minus_baseline": [None, None] if empty else [0.1, -0.1], "interval": None,
           "interval_reason": "record_partitions_not_independent_populations"}
    report = {"summaries": [row], "utility": {"summaries": [copy.deepcopy(row)]}}
    if grouped:
        report["group_evaluation"] = {"unit": "group"}
    original = copy.deepcopy(report)
    exported = aia.with_interval_semantics(report, query_assumption="unknown")
    meta = exported["summaries"][0]["interval_semantics"]
    assert meta["reason_detail"] == row["interval_reason"]
    assert meta["record_partition_count"] == 2
    assert meta["cluster_count"] is meta["confidence"] is meta["interval"] is None
    assert report == original
    assert exported["summaries"][0]["mean_loss"] == original["summaries"][0]["mean_loss"]


@pytest.mark.parametrize("assumption", ["undeclared", None, []])
def test_undeclared_query_model_rejected(monkeypatch, assumption):
    report, stats = report_fixture(monkeypatch)
    with pytest.raises(ValueError, match="query sampling"):
        g.with_interval_semantics(report, stats, query_assumption=assumption)


def test_metadata_export_rejects_reannotation(monkeypatch):
    report, stats = report_fixture(monkeypatch)
    exported = g.with_interval_semantics(report, stats, query_assumption="unknown")
    with pytest.raises(ValueError, match="already"):
        g.with_interval_semantics(exported, stats, query_assumption="unknown")
