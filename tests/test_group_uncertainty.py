"""Finite M09 estimands and actual sealed v2 report integration, without model fits.

Handwritten synthetic canaries and explicit assumption records do not authenticate
people/facilities or establish empirical coverage. Numerical expectations below
are independent literal arithmetic, not outputs copied from estimator helpers.
"""

from __future__ import annotations

import copy
import hashlib
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import group_protocol as gp
from shadow_zoo import group_uncertainty as gu
from shadow_zoo import runner, worker
from shadow_zoo.contracts import Adapter, HierarchicalDatasetBundle, Registry, TableSchema
from shadow_zoo.method_audit import contract_hash
from shadow_zoo.methods.common import hierarchical_resampling as sampler
from shadow_zoo.methods.common import hierarchical_statistics as stats

ALL_SETTINGS = [f"{s}-{w}-{c}" for s in ("C", "H", "FH", "FP") for w in "PF" for c in "KR"]


def _spec(
    *, task="aia", numeric=True, settings=None, metric=None, role=None, draws=4, mode="exhaustive"
):
    return {
        "task": task,
        "numeric": numeric,
        "settings": settings or ["C-F-K"],
        "metrics": [metric or ("auc" if task == "mia" else "mae" if numeric else "error")],
        "roles": [role or ("all" if task == "mia" else "member")],
        "contrasts": [
            {
                "id": "difference",
                "arms": [{"arm": "base", "coefficient": 1}, {"arm": "attack", "coefficient": -1}],
            }
        ],
        "arms": ["base", "attack"],
        "rare_rule": "any",
        "score_aggregation": "mean",
        "score_unit": "person",
        "confidence": 0.5,
        "bootstrap_seed": 8,
        "bootstrap_draws": draws,
        "mode": mode,
        "max_index_cells": 200000,
        "interval_method": "percentile",
        "quantile_method": "linear",
        "invalid_replicate_policy": "fail_interval",
        "target_fpr": 0.25 if task == "mia" else None,
        "calibration_rule": "higher-quantile-strict-gt-person-v1",
        "independence": {
            s: {"state": "available", "reason": "artificial design assumption"}
            for s in ("C", "H", "FH", "FP")
        },
    }


def _batch(values, *, labels=None, levels=None, rare=None, targets=None, arm="base", task="aia"):
    levels = levels or {
        "facility": ["F1", "F2"],
        "household": ["H1", "H2"],
        "person": ["P1", "P2"],
        "record": ["r1", "r2"],
    }
    n = len(values)
    return {
        "world_id": "fixture",
        "release_id": "release",
        "seed_id": "seed",
        "arm": arm,
        "query_ids": levels["record"].copy(),
        "levels": copy.deepcopy(levels),
        "labels": [1] * n if labels is None else labels,
        "rare": [True] * n if rare is None else rare,
        "values": values,
        "targets": None if task == "mia" else ([0] * n if targets is None else targets),
        "threshold": 0.5 if task == "mia" else None,
    }


def _pair(base, attack, **kwargs):
    return [_batch(base, **kwargs), _batch(attack, arm="attack", **kwargs)]


@pytest.mark.parametrize("confidence,expected", [(0.5, [-0.25, 0.25]), (0.95, [-0.925, 0.925])])
def test_two_original_clusters_full_four_indices(confidence, expected):
    spec = _spec()
    spec["confidence"] = confidence
    result = stats.analyze(_pair([0, 1], [1, 0]), spec=spec)
    row = result["analyses"][0]
    assert row["distribution"] == [-1, 0, 0, 1]
    assert row["point_estimate"] == 0
    assert row["interval"] == pytest.approx(expected)
    assert row["independent_clusters"] == row["observed_cluster_labels"] == 2
    assert row["attempted_replicates"] == 4 and row["invalid_replicates"] == 0


def test_same_valid_baseline_has_all_zero_distribution():
    row = stats.analyze(_pair([0, 1], [0, 1]), spec=_spec())["analyses"][0]
    assert row["distribution"] == [0] * 4
    assert row["interval"] == [0, 0]


def test_all_four_attempts_one_undefined_auc_invalidates_interval_even_identical_arms():
    levels = {
        "facility": ["F1", "F2", "F2"],
        "household": ["H1", "H2", "H3"],
        "person": ["P1", "P2", "P3"],
        "record": ["r1", "r2", "r3"],
    }
    obs = _pair([0.9, 0.9, 0.1], [0.9, 0.9, 0.1], labels=[1, 1, 0], levels=levels, task="mia")
    row = stats.analyze(obs, spec=_spec(task="mia"))["analyses"][0]
    assert row["point_estimate"] == 0
    assert row["interval"] is None and row["interval_reason"] == "invalid_replicate"
    assert row["attempted_replicates"] == 4 and row["invalid_replicates"] == 1
    assert sum(row["invalid_reason_counts"].values()) == 1


def test_retained_facility_copy_keeps_rows_and_parent_instance_paths():
    rows = sampler.tree_rows(
        {
            "facility": ["F1", "F2", "F2"],
            "household": ["H1", "H2", "H2"],
            "person": ["P1", "P2", "P2"],
            "record": ["r1", "r2", "r3"],
        }
    )
    draws = sampler.make_transcripts(rows, scheme="C", draws=4, seed=8, mode="exhaustive")
    assert [len(x["evaluation"]) for x in draws["transcripts"]] == [2, 3, 3, 4]
    last = draws["transcripts"][-1]["evaluation"]
    assert len({tuple(x["person_copy"]) for x in last}) == 2
    assert [x["origin"]["record"] for x in last].count("r2") == 2
    assert len({tuple(x["copy_path"]) for x in last}) == 4


@pytest.mark.parametrize("scheme", ["C", "FH"])
def test_retained_partial_role_rosters_never_alias_distinct_origins(scheme):
    left = [{"facility": "F", "household": "H", "person": "B", "record": "left-B"}]
    right = [
        {"facility": "F", "household": "H", "person": "A", "record": "right-A"},
        {"facility": "F", "household": "H", "person": "B", "record": "right-B"},
    ]
    tx = sampler.make_transcripts(
        left, scheme=scheme, calibration_rows=right, draws=1, seed=0, mode="exhaustive"
    )["transcripts"][0]
    by_person = {r["origin"]["person"]: r["person_copy"] for r in tx["calibration"]}
    assert tx["evaluation"][0]["person_copy"] == by_person["B"]
    assert tx["evaluation"][0]["person_copy"] != by_person["A"]


def test_partial_coupling_exact_masses_and_uniform_sequence_marginals():
    law = sampler.categorical_coupling(["A", "B"], ["B", "C", "D"])
    masses = {(a, b): p for a, b, p in law}
    assert masses == {
        ("B", "B"): Fraction(1, 3),
        ("A", "C"): Fraction(1, 4),
        ("A", "D"): Fraction(1, 4),
        ("B", "C"): Fraction(1, 12),
        ("B", "D"): Fraction(1, 12),
    }
    for a in ("A", "B"):
        assert sum(p for (x, _), p in masses.items() if x == a) == Fraction(1, 2)
    for b in ("B", "C", "D"):
        assert sum(p for (_, y), p in masses.items() if y == b) == Fraction(1, 3)


@pytest.mark.parametrize("scheme", ["FH", "FP"])
def test_one_fixed_facility_with_two_independent_child_units_is_sufficient(scheme):
    levels = {
        "facility": ["fixed", "fixed"],
        "household": ["h1", "h2"],
        "person": ["p1", "p2"],
        "record": ["r1", "r2"],
    }
    row = stats.analyze(
        _pair([0, 1], [1, 0], levels=levels), spec=_spec(settings=[f"{scheme}-F-K"])
    )["analyses"][0]
    assert row["independent_clusters"] == 2
    assert row["distribution"] == [-1, 0, 0, 1]
    assert row["interval"] == [-0.25, 0.25]


def test_full_tree_weights_before_role_conditioning_are_not_facility_role_means():
    levels = {
        "facility": ["F1"] * 2 + ["F2"] * 4,
        "household": [f"h{i}" for i in range(6)],
        "person": [f"p{i}" for i in range(6)],
        "record": [f"r{i}" for i in range(6)],
    }
    obs = _pair([0, 0, 1, 0, 0, 0], [0] * 6, labels=[1, 0, 1, 0, 0, 0], levels=levels)
    row = stats.analyze(obs, spec=_spec())["analyses"][0]
    assert row["point_estimate"] == pytest.approx(1 / 3)
    assert row["point_estimate"] != 0.5


def test_person_rare_any_all_does_not_drop_nonrare_rows_inside_person():
    levels = {
        "facility": ["F1", "F1", "F2"],
        "household": ["H1", "H1", "H2"],
        "person": ["P1", "P1", "P2"],
        "record": ["r1", "r2", "r3"],
    }
    obs = _pair([0, 10, 0], [0, 0, 0], levels=levels, rare=[True, False, False])
    spec = _spec(role="rare_member")
    result = stats.analyze(obs, spec=spec)["analyses"][0]
    assert result["point_estimate"] == 5
    spec["rare_rule"] = "all"
    empty = stats.analyze(obs, spec=spec)["analyses"][0]
    assert empty["point_estimate"] is None and "original_metric_undefined" in empty["reasons"]


def test_release_seed_macro_mean_and_four_explicit_paired_arms():
    obs = []
    for release, seeds in (("r0", [1, 3]), ("r1", [-1])):
        for seed, delta in enumerate(seeds):
            for arm, values in (
                ("base", [2 + delta] * 2),
                ("attack", [2] * 2),
                ("plus", [0] * 2),
                ("minus", [0] * 2),
            ):
                batch = _batch(values, arm=arm)
                batch.update(release_id=release, seed_id=str(seed))
                obs.append(batch)
    spec = _spec()
    spec["arms"] += ["plus", "minus"]
    spec["contrasts"][0]["arms"] += [
        {"arm": "plus", "coefficient": 1},
        {"arm": "minus", "coefficient": -1},
    ]
    row = stats.analyze(obs, spec=spec)["analyses"][0]
    assert row["point_estimate"] == 0.5  # mean(mean(1,3),-1), not pooled1.
    assert row["independent_clusters"] == 2


@pytest.mark.parametrize("bad", ["duplicate", "missing_arm", "query_order", "record_order"])
def test_pair_corruption_rejects_before_resampling(monkeypatch, bad):
    obs = _pair([0, 1], [1, 0])
    if bad == "duplicate":
        obs.append(copy.deepcopy(obs[0]))
    elif bad == "missing_arm":
        obs.pop()
    elif bad == "query_order":
        obs[1]["query_ids"].reverse()
    else:
        obs[1]["levels"]["record"].reverse()
    monkeypatch.setattr(sampler, "make_transcripts", lambda *a, **k: pytest.fail("draw reached"))
    with pytest.raises(ValueError):
        stats.analyze(obs, spec=_spec())


def test_unknown_evidence_keeps_original_point_without_claiming_independence():
    spec = _spec()
    spec["independence"]["C"] = {"state": "unknown", "reason": "owner evidence missing"}
    row = stats.analyze(_pair([0, 1], [1, 0]), spec=spec)["analyses"][0]
    assert row["point_estimate"] == 0 and row["interval"] is None
    assert row["interval_reason"] == "independent_cluster_evidence_unknown"
    assert row["observed_cluster_labels"] == 2 and row["independent_clusters"] is None
    assert row["attempted_replicates"] == 0


def _declaration(task="mia"):
    game = {
        "schema_version": "zoo-game-signature-v2",
        "game_id": "m09-canary-" + task,
        "split_unit": "household",
        "split_scope": "all_roles",
        "membership_unit": "person",
        "membership_inclusion": "all_records",
        "score_aggregation_unit": "person",
        "independent_cluster_unit": "facility",
        "privacy_unit": "person",
        "intervention": "observational_membership",
        "intervention_unit": "person",
        "cardinality_policy": "fixed_membership_units",
        "count_visibility": "public",
        "donor_law": "not_applicable",
        "query_unit": "record",
        "query_columns": ["x", "y"] if task == "mia" else ["x"],
        "aggregation": "mean" if task == "mia" else "mean_record_loss",
        "weighting": "equal_group_within_fold",
        "metric": "AUROC" if task == "mia" else "MAE",
        "fpr_unit": "person" if task == "mia" else "not_applicable",
        "target_fpr": 0.25 if task == "mia" else None,
        "fpr_policy": "higher-quantile-strict-gt-v1" if task == "mia" else "not_applicable",
        "identity_scope": "synthetic-m09",
        "entity_namespace": "m09-canary",
        "unknown_reasons": {},
    }
    levels = ["record", "person", "household", "facility"]
    return {
        "schema_version": gp.VERSION,
        "game_signature": game,
        "entity_levels": levels,
        "parent_edges": [
            {"child_level": a, "parent_level": z, "edge_type": "tree_parent"}
            for a, z in zip(levels, levels[1:])
        ],
        "level_namespaces": {x: "canary-" + x for x in levels},
        "identity_scope": {
            "scope_id": "synthetic-m09",
            "entity_namespace": "m09-canary",
            "issuer": "artificial fixture",
            "canonicalization": "exact",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "time_scope": {
            "scope_id": "fixture",
            "description": "one synthetic snapshot",
            "evidence_state": "declared",
            "reason": "",
            "evidence_refs": [],
        },
        "budget_unit": "person",
        "budget_policy": "exact",
    }


def _canary_dataset(params):
    partitions, level_ids, source_ids = {}, {}, {}
    for split, count in (("train", 12), ("test", 6)):
        rows, levels = [], {k: [] for k in ("record", "person", "household", "facility")}
        for person in range(count):
            for visit in range(2):
                rows.append({"x": float(person), "y": float(visit + 1)})
                for key, value in (
                    ("record", f"{split}-r{person}-{visit}"),
                    ("person", f"{split}-p{person}"),
                    ("household", f"{split}-h{person}"),
                    ("facility", f"f{person % 2}"),
                ):
                    levels[key].append(value)
        partitions[split] = pd.DataFrame(rows)
        level_ids[split] = levels
        source_ids[split] = levels["record"]
    return HierarchicalDatasetBundle(
        TableSchema(("x", "y"), ("x", "y"), ()),
        partitions,
        source_ids,
        {"fixture": True},
        level_ids,
    )


def _canary_generator(member, background, schema, seed, params):
    return {"identity": member.copy()}, {"fixture": True, "fits": 0}


def _canary_attack(release, background, query, schema, *args):
    task = args[0] if len(args) == 2 else None
    assert list(query) == (["x"] if task else ["x", "y"])
    return {"zero": np.zeros(len(query)), "one": np.ones(len(query))}, {"fixture": True}


def _registry():
    registry = Registry()
    for kind, name, function in (
        ("dataset", "m09-data", _canary_dataset),
        ("generator", "m09-generator", _canary_generator),
        ("attack", "m09-attack", _canary_attack),
    ):
        registry.register(kind, Adapter(name, "m09-canary-v1", function))
    return registry


def _uncertainty_config(task, *, settings=None):
    return {
        "schema_version": gu.VERSION,
        "analysis_id": "finite-m09",
        "spec_sha256": gu.SPEC_SHA256,
        "settings": settings or ["C-P-K", "C-F-K", "C-P-R", "FH-P-K", "FP-P-K"],
        "metrics": ["auc"] if task == "mia" else ["mae"],
        "roles": ["all"] if task == "mia" else ["member"],
        "contrasts": [
            {
                "id": "zero-minus-one",
                "kind": "observational_method_contrast",
                "direction": "zero-loss-minus-one-loss" if task == "aia" else "auc-difference",
                "arms": [
                    {"arm": "base", "family": "identity", "method": "zero", "coefficient": 1},
                    {"arm": "attack", "family": "identity", "method": "one", "coefficient": -1},
                ],
            }
        ],
        "sampling_frame": None,
        "confidence": 0.5,
        "bootstrap_seed": 8,
        "bootstrap_draws": 4,
        "mode": "random",
        "max_index_cells": 200000,
        "interval_method": "percentile",
        "quantile_method": "linear",
        "invalid_replicate_policy": "fail_interval",
        "calibration_rule": "higher-quantile-strict-gt-person-v1",
    }


def _configuration(task):
    config = {
        "schema_version": f"shadow-zoo-{task}-group-v2",
        "task": f"release_{task}_group",
        "dataset": {"adapter": "m09-data", "params": {}},
        "generator": {"adapter": "m09-generator", "params": {}, "outputs": ["identity"]},
        "attack": {"adapter": "m09-attack", "params": {}, "outputs": ["zero", "one"]},
        "member_count": 2,
        "background_count": 2,
        "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
        "partition_seed": 4,
        "processing_seed": 9,
        "baseline": "zero",
        "rare": None,
        "group": {"aggregation": "mean", "rare_aggregation": "any"},
        "group_protocol": _declaration(task),
        "allocation": {"max_states": 50000},
        "group_audit": {
            "schema_version": "method-connection-audit-v1",
            "methods": {},
            "reviews": {},
        },
    }
    if task == "mia":
        config["target_fpr"] = 0.25
    else:
        config.update(
            attribute={"target": "y", "known_columns": ["x"]}, background_source="episode"
        )
    return config


def _frame(root, config):
    root.mkdir(exist_ok=True)
    bundle = _canary_dataset({})
    protocol = gp.validate_setting(config, bundle.schema)
    assignment = gp.allocate(
        bundle,
        protocol,
        gp.runner_slots(config),
        seed=config["partition_seed"],
        max_states=config["allocation"]["max_states"],
    )
    rosters = {
        level: sorted({r["level_ids"][level] for s in assignment["slots"] for r in s["rows"]})
        for level in protocol.levels
    }
    proof = runner._save(
        root,
        "owner-fixture-evidence.json",
        {
            "original_spec": "Handwritten synthetic two-facility toy; conditional assumptions only",
            "physical_authentication": False,
            "coverage_validated": False,
        },
    )
    frame = {
        "schema_version": gu.FRAME_VERSION,
        "frame_id": "synthetic-frame",
        "dataset_sha256": assignment["dataset_sha256"],
        "group_protocol_sha256": protocol.sha256,
        "sampling_design": {},
        "independence_evidence": {},
        "unit_rosters": rosters,
        "unknown_reasons": [],
    }
    for scheme in ("C", "H", "FH", "FP"):
        frame["sampling_design"][scheme] = {
            "unit": "facility"
            if scheme in ("C", "H")
            else "household"
            if scheme == "FH"
            else "person",
            "conditional_on": "none" if scheme in ("C", "H") else "fixed_facility",
            "resample_levels": {
                "C": ["facility"],
                "H": ["facility", "household", "person"],
                "FH": ["household"],
                "FP": ["person"],
            }[scheme],
        }
        frame["independence_evidence"][scheme] = {
            "state": "owner_reviewed",
            "reason": "Finite synthetic assumption, not physical proof",
            "evidence_refs": [proof],
            "source_roster_sha256": store.fingerprint(rosters),
        }
    return runner._save(root, "sampling-frame.json", frame)


def _audit(config, registry):
    """Test-only source-bound review; numerical/visibility probes are separate evidence."""
    sources = runner.source_contract(runner.source_files(registry, config))
    contract = gp.connection_contract(config, _canary_dataset({}).schema, sources)
    digest = contract_hash(contract)
    runtime = [
        {"path": row["label"].removeprefix("shadow_zoo/"), "sha256": row["sha256"]}
        for row in sources
        if row["label"].startswith("shadow_zoo/")
    ]
    spec_path = Path(__file__).parents[1] / "docs/group_uncertainty_protocol.md"
    assert hashlib.sha256(spec_path.read_bytes()).hexdigest() == gu.SPEC_SHA256
    reviews = {}
    ids = config.get("group_uncertainty", {}).get("settings", ["group-v2-no-uncertainty"])
    for setting in ids:
        reviews[setting] = {
            "verdict": "documented_adaptation"
            if setting.startswith("H-")
            else "first_party_original",
            "static_comparison_completed": True,
            "implementation_symbols": [
                "hierarchical_resampling",
                "hierarchical_statistics.analyze",
                "group_uncertainty.evaluate_report",
                "runner.score",
            ],
            "primary_references": [
                {
                    "locator": "group_uncertainty_protocol.md M09-W02追加仕様",
                    "sha256": gu.SPEC_SHA256,
                }
            ],
            "comparisons": [
                {
                    "reference_locator": "M09-W02 specification: " + setting,
                    "implementation_locator": "methods/common hierarchy kernels and sealed adapter",
                    "finding": (
                        "Explicit weights/paired draws/calibration/invalid policy; "
                        "artificial canaries only"
                    ),
                }
            ],
            "differences": [
                "Zoo estimator specification; no paper pipeline/coverage/physical identity claim"
            ],
            "runtime_sources": runtime,
            "dynamic_required": False,
            "dynamic_scope": (
                "Finite synthetic test connection; independently source-bound "
                "numerical probes recorded separately"
            ),
        }
    config["group_audit"] = {
        "schema_version": "method-connection-audit-v1",
        "methods": {"group-v2:" + digest: {"contract_sha256": digest, "reviews": list(reviews)}},
        "reviews": reviews,
    }
    return config


@pytest.mark.parametrize("task", ["mia", "aia"])
def test_actual_native_v2_report_receipt_hidden_payload_and_resume(tmp_path, monkeypatch, task):
    config, registry = _configuration(task), _registry()
    config["group_uncertainty"] = _uncertainty_config(task)
    root = tmp_path / "run"
    config["group_uncertainty"]["sampling_frame"] = _frame(root, config)
    _audit(config, registry)
    original, payloads = worker.compute, []

    def spy(payload, function):
        payloads.append(copy.deepcopy(payload))
        assert not (
            {
                "truth",
                "labels",
                "group_uncertainty",
                "sampling_frame",
                "group_protocol",
                "group_ids",
                "query_level_ids",
                "calibration",
            }
            & set(payload)
        )
        return original(payload, function)

    monkeypatch.setattr(worker, "compute", spy)
    result = runner.run(config, root, registry=registry)
    report = result["result"]
    assert payloads
    assert report["group_uncertainty"]["analyses"]
    assert report["group_uncertainty"]["spec_sha256"] == gu.SPEC_SHA256
    assert report["group_uncertainty"]["coverage_validated"] is False
    assert report["group_uncertainty"]["physical_independence_authenticated"] is False
    assert all(s["interval"] is None for s in report["summaries"])
    receipt = store.verified_json(root, report["group_uncertainty"]["private_receipt"])
    assert receipt["config"] == config["group_uncertainty"]
    assert receipt["connection_review"]["verified_source_files"] > 0
    assert receipt["worlds"] and receipt["input_references"]
    encoded = json.dumps(report["group_uncertainty"])
    assert "train-p" not in encoded and "test-p" not in encoded
    sealed = {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and "invocations" not in p.relative_to(root).parts
    }
    assert (
        runner.run(config, root, registry=registry, anchor=result["plan_sha256"])["result"]
        == report
    )
    assert {
        str(p.relative_to(root)): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file() and "invocations" not in p.relative_to(root).parts
    } == sealed


@pytest.mark.parametrize("task", ["mia", "aia"])
def test_unknown_frame_still_writes_explicit_native_point_and_null_reason(tmp_path, task):
    config, registry = _configuration(task), _registry()
    config["group_uncertainty"] = _uncertainty_config(task, settings=["C-P-K"])
    _audit(config, registry)
    report = runner.run(config, tmp_path / "run", registry=registry)["result"]
    row = report["group_uncertainty"]["analyses"][0]
    assert row["point_estimate"] is not None
    assert row["interval"] is None and row["independent_clusters"] is None
    assert "independent_cluster_evidence_unknown" in row["reasons"]


def test_uncertainty_optin_is_bound_to_audit_but_absence_preserves_contract():
    config = _configuration("mia")
    schema = _canary_dataset({}).schema
    plain = gp.connection_contract(config, schema, [])
    assert "group_uncertainty" not in plain["settings"]
    config["group_uncertainty"] = _uncertainty_config("mia")
    extended = gp.connection_contract(config, schema, [])
    assert extended["settings"]["group_uncertainty"] == config["group_uncertainty"]
    assert contract_hash(plain) != contract_hash(extended)
    extended["settings"].pop("group_uncertainty")
    assert extended == plain


@pytest.mark.parametrize("bad", ["v1", "spec_hash", "policy", "frame_escape", "unknown_arm"])
def test_optin_configuration_refuses_unauthorized_contract(bad):
    config, registry = _configuration("mia"), _registry()
    config["group_uncertainty"] = _uncertainty_config("mia")
    if bad == "v1":
        config["schema_version"] = "shadow-zoo-mia-group-v1"
    elif bad == "spec_hash":
        config["group_uncertainty"]["spec_sha256"] = "0" * 64
    elif bad == "policy":
        config["group_uncertainty"]["invalid_replicate_policy"] = "discard_invalid"
    elif bad == "frame_escape":
        config["group_uncertainty"]["sampling_frame"] = {
            "path": "../bad",
            "sha256": "0" * 64,
            "bytes": 0,
        }
    else:
        config["group_uncertainty"]["contrasts"][0]["arms"][0]["method"] = "missing"
    with pytest.raises(ValueError):
        runner.validate_config(config, registry)


@pytest.mark.parametrize("tamper", ["evidence", "receipt"])
def test_resume_rejects_modified_evidence_or_new_receipt(tmp_path, tamper):
    config, registry = _configuration("mia"), _registry()
    config["group_uncertainty"] = _uncertainty_config("mia", settings=["C-P-K"])
    root = tmp_path / "run"
    config["group_uncertainty"]["sampling_frame"] = _frame(root, config)
    _audit(config, registry)
    report = runner.run(config, root, registry=registry)["result"]
    path = root / (
        "owner-fixture-evidence.json"
        if tamper == "evidence"
        else report["group_uncertainty"]["private_receipt"]["path"]
    )
    path.write_text("{}")
    with pytest.raises(ValueError, match="[Hh]ash|[Bb]yte|differ"):
        runner.run(config, root, registry=registry)


def _calibration(batch, *, labels=None, values=None):
    result = {
        k: copy.deepcopy(batch[k])
        for k in ("arm", "query_ids", "levels", "labels", "rare", "values")
    }
    result.update(
        for_release_id=batch["release_id"],
        for_seed_id=batch["seed_id"],
        calibration_id="observed-pool",
    )
    if labels is not None:
        result["labels"] = labels
    if values is not None:
        result["values"] = values
    return result


def test_all_sixteen_mia_settings_use_actual_calibration_and_independent_child_support():
    levels = {name: [] for name in sampler.LEVELS}
    for f in range(2):
        for h in range(2):
            for p in range(2):
                for r in range(2):
                    for key, value in zip(
                        sampler.LEVELS, (f"f{f}", f"h{f}{h}", f"p{f}{h}{p}", f"r{f}{h}{p}{r}")
                    ):
                        levels[key].append(value)
    obs = _pair([0] * 16, [1] * 16, levels=levels, task="mia")
    cal = []
    for batch in obs:
        c = _calibration(batch, labels=[0] * 16, values=[0] * 16)
        for level in ("person", "record"):
            c["levels"][level] = ["cal-" + x for x in c["levels"][level]]
        c["query_ids"] = c["levels"]["record"].copy()
        cal.append(c)
    spec = _spec(task="mia", settings=ALL_SETTINGS, metric="tpr", draws=8, mode="random")
    result = stats.analyze(obs, spec=spec, calibration=cal)
    assert len(result["analyses"]) == 16
    for row in result["analyses"]:
        assert row["point_estimate"] == -1 and row["interval"] == [-1, -1]
        assert row["attempted_replicates"] == 8 and row["invalid_replicates"] == 0
        assert row["independent_clusters"] in (2, 4, 8)


def test_recalibration_one_invalid_of_four_is_not_skipped_for_equal_arms():
    levels = {
        "facility": ["f0", "f0", "f1", "f1"],
        "household": ["h0", "h0", "h1", "h1"],
        "person": ["p0", "p1", "p2", "p3"],
        "record": ["r0", "r1", "r2", "r3"],
    }
    obs = _pair([0, 1, 0, 1], [0, 1, 0, 1], labels=[0, 1, 0, 1], levels=levels, task="mia")
    cal = [_calibration(b, labels=[0, 0, 1, 1], values=[0, 0, 1, 1]) for b in obs]
    row = stats.analyze(
        obs, spec=_spec(task="mia", settings=["C-P-R"], metric="tpr"), calibration=cal
    )["analyses"][0]
    assert row["point_estimate"] == 0
    assert row["interval"] is None and row["invalid_replicates"] == 1
    assert row["attempted_replicates"] == 4
    assert row["invalid_reason_counts"] == {"calibration_nonmember_support_zero": 1}


@pytest.mark.parametrize("prediction,target", [(1, 1.0), (True, 1)])
def test_categorical_metric_uses_direct_row_equality_but_roster_is_type_sensitive(
    prediction, target
):
    obs = _pair([prediction] * 2, [0] * 2, targets=[target] * 2)
    row = stats.analyze(obs, spec=_spec(numeric=False))["analyses"][0]
    assert row["point_estimate"] == -1 and row["interval"] == [-1, -1]
    obs[1]["targets"] = [prediction] * 2
    with pytest.raises(ValueError):
        stats.analyze(obs, spec=_spec(numeric=False))


@pytest.mark.parametrize(
    "levels,bad_labels", [(None, False), (None, True), ([], False), ("bad", False)]
)
def test_private_batch_unknown_hierarchy_keeps_assignment_and_label_guards(
    monkeypatch, levels, bad_labels
):
    truth = {
        "query_ids": ["q"],
        "query_level_ids": levels,
        "labels": [0 if bad_labels else 1],
        "rare": [False],
        "group_assignment_sha256": "assignment",
    }
    assignment = {
        "slots": [
            {
                "role": "evaluation",
                "fold": 0,
                "arm": "member",
                "rows": [
                    {
                        "source_id": "q",
                        "level_ids": {
                            "facility": "f",
                            "household": "h",
                            "person": "p",
                            "record": "q",
                        },
                    }
                ],
            }
        ]
    }
    values = {
        "truth": truth,
        "prediction": {"query_ids": ["q"], "scores": {"base": [0.5]}},
        "assignment": assignment,
    }
    monkeypatch.setattr(store, "verified_json", lambda root, ref: values[ref])
    plan = {
        "config": {},
        "group_protocol": {"entity_levels": list(sampler.LEVELS)},
        "group_assignment_sha256": "assignment",
        "group_assignment": "assignment",
    }
    episode = {
        "leaves": [None, None, None, "truth"],
        "query_ids": ["q"],
        "split": "evaluation",
        "fold": 0,
        "id": "world",
        "seed": 1,
    }
    if levels is not None or bad_labels:
        with pytest.raises(ValueError):
            gu._batch(
                Path("."), plan, {"prediction": "prediction", "family": "f"}, episode, "base", 0.5
            )
    else:
        assert (
            gu._batch(
                Path("."), plan, {"prediction": "prediction", "family": "f"}, episode, "base", 0.5
            )["levels"]
            is None
        )
