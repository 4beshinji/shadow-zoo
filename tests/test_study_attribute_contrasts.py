"""Evaluator contrast arithmetic, identity and seal boundaries; no method fitting."""

import copy
import json
from pathlib import Path

import pytest

from shadow_zoo import artifacts as a
from shadow_zoo import study_contract as c
from shadow_zoo import study_report as s


def analysis(loss="absolute_error"):
    return {
        "game_signature": {
            "schema_version": "zoo-game-signature-v2",
            "game_id": "finite-row-pair",
            "split_unit": "record",
            "split_scope": "within_fold",
            "membership_unit": "record",
            "membership_inclusion": "single_record",
            "score_aggregation_unit": "record",
            "independent_cluster_unit": None,
            "privacy_unit": "record",
            "intervention": "replace_one",
            "intervention_unit": "record",
            "cardinality_policy": "fixed_records",
            "count_visibility": "public",
            "donor_law": "one declared control row",
            "query_unit": "record",
            "query_columns": ["x"],
            "aggregation": "none",
            "weighting": s.ATTRIBUTE_WEIGHTING,
            "metric": "MAE" if loss == "absolute_error" else "error",
            "fpr_unit": "not_applicable",
            "target_fpr": None,
            "fpr_policy": "not_applicable",
            "identity_scope": "synthetic",
            "entity_namespace": "fixture",
            "unknown_reasons": {
                "independent_cluster_unit": "Artificial finite tables do not prove independence",
            },
        },
        "attribute_task": {"target": "y", "known_columns": ["x"]},
        "loss": loss,
        "method_id": "fixed-fixture",
        "weighting": s.ATTRIBUTE_WEIGHTING,
        "generator_setting_sha256": "1" * 64,
        "attack_setting_sha256": "2" * 64,
    }


def envelope(root, setting, version="study-contract-v1"):
    game = setting["game_signature"]
    if version == "study-contract-v1":
        game = {
            k: game["score_aggregation_unit" if k == "score_unit" else k] for k in c.GAME_FIELDS
        }
    claim = {
        "claim_id": "finite-contrast",
        "question_id": "finite-arithmetic",
        "claim_type": "fixture",
        "estimand": "Paired loss contrast of a declared finite table",
        "game_signature": game,
        "scope": {
            "workflow": "evaluator_fixture",
            "population": "artificial",
            "sampling_rule": "none",
            "corpus_revision": "fixture-v1",
            "generator_revision": "not_applicable",
            "calibration": "not_applicable",
            "primary_contrast": "included versus excluded",
            "run_anchor": "fixture",
            "disclosure_history": "finite_oracle",
        },
        "input_authority": {
            "actor": "evaluator",
            "visible_inputs": ["sealed predictions"],
            "hidden_inputs": ["truth"],
        },
        "role": "evaluator",
        "independent_unit": None,
        "implementation_state": "implemented",
        "support_state": "not_assessed",
        "evidence_state": "not_provided",
        "evidence_refs": [],
        "claim_refs": [],
        "unknown_reasons": {"independent_unit": "No independent population custody"},
        "transfer": None,
        "formal_guarantee": None,
    }
    a.publish_json(
        root / "claim.json", {"schema_version": version, "claims": [claim], "evidence": []}
    )
    return {
        "schema_version": "study-report-v1",
        "report_id": "finite-contrast",
        "claim_ref": {
            "claim_id": claim["claim_id"],
            "artifact_ref": {
                "run_id": "fixture",
                "artifact": a.reference(root / "claim.json", root),
            },
        },
        "parent_refs": [],
        "derives_from": [],
        "independent_unit": None,
        "unique_support": None,
        "total_support": None,
        "unknown_reasons": {
            "independent_unit": "No independent custody",
            "unique_support": "See section units",
            "total_support": "See section units",
        },
        "visibility_phase": "private",
        "execution_state": "not_executed",
        "support_state": "not_assessed",
        "sections": {},
    }


def draw(pop="p", release="r", ids=None, background=None, included=None, excluded=None, truth=None):
    return {
        "population": pop,
        "release": release,
        "ids": ids or ["t"],
        "background": background if background is not None else [0.4],
        "included": included if included is not None else [0.3],
        "excluded": excluded if excluded is not None else [0.5],
        "truth": truth if truth is not None else [0],
    }


def sealed_inputs(root, draws=None, *, setting=None, mutate=None):
    setting = setting or analysis()
    refs, counter = [], 0

    def edit(stage, value):
        if mutate:
            mutate(stage, value)
        return value

    def save(name, value):
        nonlocal counter
        counter += 1
        path = root / f"{counter}-{name}.json"
        # Intentional raw JSON permits malformed numerical fixtures to reach the validator.
        a.publish(path, (json.dumps(value, ensure_ascii=False) + "\n").encode())
        return {"run_id": "fixture", "artifact": a.reference(path, root)}

    source_ref = save("original-source", {"evidence_type": "evaluator_finite_oracle"})
    for i, d in enumerate(draws if draws is not None else [draw()]):
        q = edit(
            "query",
            {
                "query_ids": d["ids"],
                "columns": list(setting["attribute_task"]["known_columns"]),
                "rows": [
                    {col: index for col in setting["attribute_task"]["known_columns"]}
                    for index in range(len(d["ids"]))
                ],
            },
        )
        truth = edit("truth", {"query_ids": d["ids"], "target_column": "y", "values": d["truth"]})
        binding = {
            "analysis_sha256": a.fingerprint(setting),
            "population_id": d["population"],
            "release_id": d["release"],
            "target_ids": d["ids"],
            "query_ref": save("query", q),
            "background_ref": source_ref,
            "truth_ref": save("truth", truth),
            "fit_seed": 1,
            "sample_seed": 2,
            "provenance": {k: "3" * 64 for k in s._PROVENANCE_FIELDS},
        }
        binding["provenance"]["included_release_sha256"] = a.fingerprint([d["release"], "included"])
        binding["provenance"]["excluded_release_sha256"] = a.fingerprint([d["release"], "excluded"])
        binding["release_id"] = s._attribute_release_key(binding)
        pair = {
            "schema_version": s.ATTRIBUTE_PAIR_VERSION,
            "pair_id": f"pair-{i}",
            "arms": {
                arm: {
                    "binding": copy.deepcopy(binding),
                    "predictions": [
                        {"query_id": qid, "value": value}
                        for qid, value in zip(d["ids"], d[arm], strict=True)
                    ],
                }
                for arm in ("background", "included", "excluded")
            },
        }
        refs.append(save("pair", edit("pair", pair)))
    seal = save(
        "seal",
        edit(
            "seal",
            {
                "schema_version": "attribute-contrast-prediction-seal-v1",
                "analysis_sha256": a.fingerprint(setting),
                "pairs": refs,
            },
        ),
    )
    report = save(
        "report",
        edit(
            "source",
            {
                "schema_version": "attribute-contrast-source-report-v1",
                "prediction_seal": seal,
                "source_refs": [source_ref],
                "state": "scored",
            },
        ),
    )
    return save(
        "inputs",
        edit(
            "inputs",
            {
                "schema_version": s.ATTRIBUTE_INPUT_VERSION,
                "analysis": setting,
                "source_report": report,
                "prediction_seal": seal,
            },
        ),
    )


def build(root, env, ref):
    return s.attribute_contrasts(env, ref, run_roots={"fixture": root}, output_root=root / "out")


@pytest.mark.parametrize("version", ["study-contract-v1", "study-contract-v2"])
def test_single_target_arithmetic_and_immutable_source_artifacts(tmp_path, version):
    setting = analysis()
    env = envelope(tmp_path, setting, version)
    ref = sealed_inputs(tmp_path, setting=setting)
    original = {p: p.read_bytes() for p in tmp_path.glob("*.json")}
    result = build(tmp_path, env, ref)
    section = result["sections"]["attribute_contrasts"]
    assert section["prediction_gain"] == pytest.approx(0.1)
    assert section["inclusion_gain"] == pytest.approx(0.2)
    assert section["confidence_interval"] is None
    assert section["independence_established"] is False
    assert section["pair_support"] == section["target_support"] == section["query_support"] == 1
    assert section["declared_population_support"] == 1
    assert result["support_state"] == "not_assessed"
    private = a.verified_json(tmp_path / "out", section["private_targets"])
    assert private["pairs"][0]["losses"] == dict(background=0.4, included=0.3, excluded=0.5)
    assert private["pairs"][0]["target_id"] == "t"
    assert all(p.read_bytes() == data for p, data in original.items())
    assert build(tmp_path, env, ref) == result
    assert not env["sections"]
    assert (tmp_path / "out").stat().st_mode & 0o777 == 0o700


def test_release_target_population_weighting_does_not_count_repetitions_as_populations(tmp_path):
    env = envelope(tmp_path, analysis())
    draws = [
        draw(release="r1", included=[0], excluded=[1]),
        draw(release="r2", included=[0], excluded=[1]),
        draw(release="r3", ids=["u"], included=[0], excluded=[0]),
        draw(pop="q", release="r4", included=[0], excluded=[0]),
    ]
    result = build(tmp_path, env, sealed_inputs(tmp_path, draws))
    section = result["sections"]["attribute_contrasts"]
    # p: target t=1, target u=0 => .5; q: t=0 => 0; equally weighted populations => .25.
    assert section["inclusion_gain"] == 0.25
    assert section["target_support"] == 3
    assert section["pair_support"] == 4
    assert section["declared_population_support"] == 2
    private = a.verified_json(tmp_path / "out", section["private_targets"])
    assert sorted(r["release_support"] for r in private["targets"]) == [1, 1, 2]


def test_categorical_sign_ties_zero_support_and_negative_effect(tmp_path):
    setting = analysis("zero_one")
    env = envelope(tmp_path, setting)
    ref = sealed_inputs(
        tmp_path,
        [
            draw(
                ids=["t", "u"],
                background=["a", "b"],
                included=["b", "b"],
                excluded=["a", "b"],
                truth=["a", "b"],
            )
        ],
        setting=setting,
    )
    section = build(tmp_path, env, ref)["sections"]["attribute_contrasts"]
    assert section["prediction_gain"] == section["inclusion_gain"] == -0.5
    assert section["target_support"] == 2


def test_empty_roster_has_missing_contrasts_not_zero(tmp_path):
    env = envelope(tmp_path, analysis())
    section = build(tmp_path, env, sealed_inputs(tmp_path, []))["sections"]["attribute_contrasts"]
    assert section["prediction_gain"] is section["inclusion_gain"] is None
    assert section["target_support"] == section["query_support"] == section["pair_support"] == 0
    assert section["missing_reason"] == "no_paired_targets"


@pytest.mark.parametrize(
    "field,value",
    [
        ("analysis_sha256", "0" * 64),
        ("target_ids", ["other-target"]),
        ("fit_seed", 9),
        ("sample_seed", 9),
        ("population_id", "other"),
        ("release_id", "other"),
    ],
)
def test_arm_identity_mismatch_is_rejected(tmp_path, field, value):
    env = envelope(tmp_path, analysis())

    def mutate(stage, obj):
        if stage == "pair":
            obj["arms"]["excluded"]["binding"][field] = value

    with pytest.raises(ValueError, match="binding differs"):
        build(tmp_path, env, sealed_inputs(tmp_path, mutate=mutate))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "stage,kind",
    [
        ("query", "order"),
        ("pair", "prediction_order"),
        ("truth", "target"),
        ("truth", "order"),
        ("truth", "length"),
        ("pair", "loss"),
        ("pair", "background"),
        ("pair", "provenance"),
    ],
)
def test_bad_alignment_loss_or_provenance_is_rejected(tmp_path, stage, kind):
    env = envelope(tmp_path, analysis())

    def mutate(where, obj):
        if where != stage:
            return
        if kind == "order":
            obj["query_ids"] = list(reversed(obj["query_ids"]))
        elif kind == "prediction_order":
            obj["arms"]["excluded"]["predictions"].reverse()
        elif kind == "target":
            obj["target_column"] = "another-target"
        elif kind == "length":
            obj["values"].pop()
        else:
            for arm in obj["arms"].values():
                if kind == "loss":
                    arm["binding"]["analysis_sha256"] = "0" * 64
                elif kind == "background":
                    arm["binding"]["background_ref"]["artifact"]["sha256"] = "0" * 64
                else:
                    arm["binding"]["provenance"]["other_training_sha256"] = "invalid"

    ref = sealed_inputs(
        tmp_path,
        [
            draw(
                ids=["t", "u"],
                background=[0.4, 0.4],
                included=[0.3, 0.3],
                excluded=[0.5, 0.5],
                truth=[0, 0],
            )
        ],
        mutate=mutate,
    )
    with pytest.raises(ValueError):
        build(tmp_path, env, ref)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("kind", ["absent_report", "absent_seal", "wrong_seal", "unscored"])
def test_completion_gates_fail_before_truth_read(tmp_path, monkeypatch, kind):
    env = envelope(tmp_path, analysis())

    def mutate(stage, obj):
        if stage == "source" and kind == "unscored":
            obj["state"] = "predicted"
        if stage == "source" and kind == "wrong_seal":
            obj["prediction_seal"]["artifact"]["sha256"] = "0" * 64

    ref = sealed_inputs(tmp_path, mutate=mutate)
    inputs = a.verified_json(tmp_path, ref["artifact"])
    if kind.startswith("absent"):
        key = "source_report" if kind == "absent_report" else "prediction_seal"
        (tmp_path / inputs[key]["artifact"]["path"]).unlink()
    original = Path.open

    def guard(path, *args, **kwargs):
        assert "truth" not in path.name
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    with pytest.raises((ValueError, FileNotFoundError)):
        build(tmp_path, env, ref)


@pytest.mark.parametrize(
    "kind", ["duplicate_pair", "duplicate_draw", "changing_query", "changing_y"]
)
def test_duplicate_or_inconsistent_target_repetitions_rejected(tmp_path, kind):
    env = envelope(tmp_path, analysis())
    draws = [draw(), draw(release="r2")]

    def mutate(stage, obj):
        if stage == "pair" and obj["pair_id"] == "pair-1":
            if kind == "duplicate_pair":
                obj["pair_id"] = "pair-0"
            elif kind == "duplicate_draw":
                for arm in obj["arms"].values():
                    arm["binding"]["release_id"] = "r"
        if kind == "changing_query" and stage == "query":
            obj["rows"][0]["x"] = mutate.counter
            mutate.counter += 1
        if kind == "changing_y" and stage == "truth":
            obj["values"][0] = mutate.counter
            mutate.counter += 1

    mutate.counter = 0
    with pytest.raises(ValueError, match="duplicate|same target ID|release identity differs"):
        build(tmp_path, env, sealed_inputs(tmp_path, draws, mutate=mutate))


@pytest.mark.parametrize("invalid", [None, True, float("nan"), float("inf"), {}, "nonnumeric"])
def test_bad_numeric_targets_and_predictions_rejected(tmp_path, invalid):
    env = envelope(tmp_path, analysis())
    ref = sealed_inputs(tmp_path, [draw(included=[invalid])])
    with pytest.raises(ValueError):
        build(tmp_path, env, ref)
    assert not (tmp_path / "out").exists()


def test_public_report_and_unrelated_claim_are_rejected(tmp_path):
    env = envelope(tmp_path, analysis())
    ref = sealed_inputs(tmp_path)
    env["visibility_phase"] = "public"
    with pytest.raises(ValueError, match="private"):
        build(tmp_path, env, ref)
    env["visibility_phase"] = "private"
    value = a.read_json(tmp_path / "claim.json")
    value["claims"][0]["game_signature"]["metric"] = "accuracy"
    a.publish_json(tmp_path / "wrong-claim.json", value)
    env["claim_ref"]["artifact_ref"]["artifact"] = a.reference(
        tmp_path / "wrong-claim.json", tmp_path
    )
    with pytest.raises(ValueError, match="analysis games differ"):
        build(tmp_path, env, ref)


def legacy_fixture(root, *, bad=None):
    """A synthetic sealed artifact graph; it makes no claim of method execution."""
    from shadow_zoo import release_study as legacy
    from shadow_zoo import runner

    def save(name, value):
        return runner._save(root, name, value)

    member = [{"x": 0, "y": 0}, {"x": 1, "y": 1}]
    control = [{"x": 2, "y": 2}, {"x": 3, "y": 3}]
    background = [{"x": 4, "y": 4}, {"x": 5, "y": 5}]
    leaves = {
        role: save(f"world/{role}.json", rows)
        for role, rows in (("member", member), ("control", control), ("background", background))
    }
    source = Path(legacy.__file__).read_bytes()
    if bad == "source_profile":
        source = source.replace(
            b'if until not in {"prepare", "predict", "score"}',
            b'if until not in {"prepare", "score"}',
        )
    path = root / "source_snapshot/shadow_zoo/release_study.py"
    a.publish(path, source)
    snapshot = a.reference(path, root)
    world = {
        "index": 0,
        "id": "w",
        "family": "fixture",
        "role": "confirmation",
        "population": "p",
        "seed": 4,
        "leaves": leaves,
        "source_ids": ["t", "u", "d", "e", "b1", "b2"],
    }
    plan = {
        "schema": {"columns": ["x", "y"], "numeric": ["x", "y"], "categorical": []},
        "worlds": [world],
        "sources": [
            {
                "label": "shadow_zoo/release_study.py",
                "sha256": snapshot["sha256"],
                "bytes": snapshot["bytes"],
            }
        ],
        "snapshots": [snapshot],
    }
    plan_ref = runner._seal(root, "plan.lock.json", plan)
    config = {
        "schema_version": "shadow-zoo-release-study-v1",
        "attribute": {"target": "y", "known_columns": ["x"]},
        "neighbors": 1,
        "base": {
            "member_count": 2,
            "release_count": 2,
            "generators": {"fixture": {"adapter": "not_executed", "params": {}}},
        },
    }
    study_ref = runner._seal(root, "study.lock.json", {"config": config, "plan": plan_ref})
    arms = {}
    for arm, rows, ids in (
        ("included", member, ["t", "u"]),
        ("excluded", [control[0], member[1]], ["d", "u"]),
    ):
        if bad == "other_rows" and arm == "excluded":
            rows = copy.deepcopy(rows)
            rows[1]["x"] += 1
        train_ref = save(f"train/{arm}.json", rows)
        fit_seed = 99 if bad == "fit_seed" and arm == "excluded" else 4
        model = save(
            f"tasks/{arm}-fit/artifact.json",
            {
                "state": {},
                "seed": fit_seed,
                "training_source_ids": ids,
            },
        )
        model_inputs = [plan_ref, study_ref, train_ref]
        if bad == "fit_lineage" and arm == "excluded":
            model_inputs = [study_ref, train_ref]
        runner._seal(
            root,
            f"tasks/{arm}-fit/receipt.json",
            {
                "key": {"stage": "study_generator_fit", "plan": plan_ref},
                "inputs": model_inputs,
                "outputs": [model],
            },
        )
        seed = 99 if bad == "sample_seed" and arm == "excluded" else 6
        release = save(f"tasks/{arm}-sample/artifact.json", {"seed": seed, "records": member})
        runner._seal(
            root,
            f"tasks/{arm}-sample/receipt.json",
            {
                "key": {"stage": "study_sample", "plan": plan_ref},
                "inputs": [plan_ref, study_ref, model]
                if bad != "sample_lineage"
                else [plan_ref, study_ref],
                "outputs": [release],
            },
        )
        arms[arm] = {"model": model, "release": release, "training_source_ids": ids, "rows": 2}
    pred = save(
        "tasks/pair/artifact.json",
        {
            "included": {"background_knn": [0.4], "release_knn": [0.3]},
            "excluded": {
                "background_knn": [0.9 if bad == "background_prediction" else 0.4],
                "release_knn": [0.5],
            },
        },
    )
    inputs = [
        plan_ref,
        study_ref,
        arms["included"]["release"],
        arms["excluded"]["release"],
        leaves["background"],
        leaves["member"],
    ]
    if bad == "prediction_lineage":
        inputs[-1] = leaves["control"]
    runner._seal(
        root,
        "tasks/pair/receipt.json",
        {
            "key": {"stage": "study_pair_predict", "plan": plan_ref},
            "inputs": inputs,
            "outputs": [pred],
        },
    )
    record = {
        "world_index": 0,
        "target_position": 0,
        "kind": "inclusion_pair",
        "prediction": pred,
        **arms,
        "unchanged_training_records": 1,
        "membership_game": "fixed_size_replace_one",
    }
    seal = runner._seal(root, "study-predict-seal.json", {"plan": plan_ref, "records": [record]})
    source_metrics = {
        "kind": "sources",
        "inclusion_effect_claim": False,
        "utility": {
            "background_only": {"support": 2},
            "background_plus_release": {"support": 2},
        },
    }
    report = {
        "inputs": [
            study_ref,
            seal,
            pred,
            arms["included"]["model"],
            arms["included"]["release"],
            arms["excluded"]["model"],
            arms["excluded"]["release"],
        ],
        "inclusion_intervention": "replace_one_other_rows_unchanged_common_sampling_rng",
        "attribute_task": config["attribute"],
        "metrics": [source_metrics],
    }
    report_ref = runner._seal(root, "study-report.json", report)
    return report_ref


def test_legacy_export_reads_sealed_graph_without_methods_or_old_byte_changes(
    tmp_path, monkeypatch
):
    from shadow_zoo import release_study as legacy

    root, output = tmp_path / "old", tmp_path / "new"
    ref = legacy_fixture(root)
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}

    def forbidden(*a, **kw):
        pytest.fail("Exporter called a method or stage")

    monkeypatch.setattr(legacy, "run", forbidden)
    monkeypatch.setattr(legacy, "predict_attribute_bank", forbidden)
    result_ref = legacy.attribute_contrast_inputs(
        root,
        family="fixture",
        report_sha256=ref["sha256"],
        source_run_id="old",
        output_root=output,
        output_run_id="new",
    )
    inputs = a.verified_json(output, result_ref["artifact"])
    assert inputs["analysis"]["game_signature"]["independent_cluster_unit"] is None
    env = envelope(tmp_path, inputs["analysis"])
    result = s.attribute_contrasts(
        env,
        result_ref,
        run_roots={"fixture": tmp_path, "old": root, "new": output},
        output_root=tmp_path / "sidecar",
    )
    section = result["sections"]["attribute_contrasts"]
    assert section["prediction_gain"] == pytest.approx(0.1)
    assert section["inclusion_gain"] == pytest.approx(0.2)
    assert all(p.read_bytes() == data for p, data in before.items())
    assert (
        legacy.attribute_contrast_inputs(
            root,
            family="fixture",
            report_sha256=ref["sha256"],
            source_run_id="old",
            output_root=output,
            output_run_id="new",
        )
        == result_ref
    )


@pytest.mark.parametrize(
    "bad",
    [
        "source_profile",
        "other_rows",
        "fit_seed",
        "sample_seed",
        "background_prediction",
        "fit_lineage",
        "sample_lineage",
        "prediction_lineage",
    ],
)
def test_legacy_export_rejects_wrong_source_intervention_and_lineage(tmp_path, bad):
    from shadow_zoo import release_study as legacy

    root = tmp_path / "old"
    ref = legacy_fixture(root, bad=bad)
    with pytest.raises(ValueError):
        legacy.attribute_contrast_inputs(
            root,
            family="fixture",
            report_sha256=ref["sha256"],
            source_run_id="old",
            output_root=tmp_path / "new",
            output_run_id="new",
        )


def test_legacy_export_requires_completed_report_and_trusted_hash(tmp_path):
    from shadow_zoo import release_study as legacy

    root = tmp_path / "old"
    ref = legacy_fixture(root)
    kwargs = dict(
        family="fixture", source_run_id="old", output_root=tmp_path / "new", output_run_id="new"
    )
    with pytest.raises(ValueError, match="anchor differs"):
        legacy.attribute_contrast_inputs(root, report_sha256="0" * 64, **kwargs)
    (root / "study-report.json.anchor.json").unlink()
    with pytest.raises(FileNotFoundError):
        legacy.attribute_contrast_inputs(root, report_sha256=ref["sha256"], **kwargs)


@pytest.mark.parametrize("change", ["loss", "metric", "game", "weighting", "known_order"])
def test_unsupported_analysis_cannot_be_substituted_for_a_paired_loss(change):
    v = analysis()
    if change == "loss":
        v["loss"] = "accuracy"
    elif change == "metric":
        v["game_signature"]["metric"] = "accuracy"
    elif change == "game":
        v["game_signature"]["intervention"] = "observational_membership"
    elif change == "weighting":
        v["weighting"] = "pool_all_releases"
    else:
        v["attribute_task"]["known_columns"] = ["z", "x"]
        v["game_signature"]["query_columns"] = ["x", "z"]
    with pytest.raises(ValueError):
        s.validate_attribute_analysis(v)


def test_two_known_column_order_and_hidden_target_boundary(tmp_path):
    setting = analysis()
    setting["attribute_task"]["known_columns"] = ["x", "z"]
    setting["game_signature"]["query_columns"] = ["x", "z"]
    env = envelope(tmp_path, setting)

    def mutate(stage, obj):
        if stage == "query":
            obj["columns"].reverse()

    with pytest.raises(ValueError, match="query order"):
        build(tmp_path, env, sealed_inputs(tmp_path, setting=setting, mutate=mutate))


def test_an_attribute_section_can_extend_an_envelope_without_changing_its_parent(tmp_path):
    setting = analysis()
    env = envelope(tmp_path, setting)
    s.build_study_report(env, run_roots={"fixture": tmp_path}, output_root=tmp_path / "out")
    parent_path = tmp_path / "out/finite-contrast.json"
    old_bytes = parent_path.read_bytes()
    parent_ref = {"run_id": "fixture", "artifact": a.reference(parent_path, tmp_path)}
    child = copy.deepcopy(env)
    child.update(
        report_id="derived",
        parent_refs=[parent_ref],
        derives_from=[{"report_id": "finite-contrast", "artifact_ref": parent_ref}],
    )
    child["sections"]["budget_summary"] = {"status": "not_provided"}
    ref = sealed_inputs(tmp_path, setting=setting)
    result = build(tmp_path, child, ref)
    assert set(result["sections"]) == {"budget_summary", "attribute_contrasts"}
    assert parent_path.read_bytes() == old_bytes
    saved = (tmp_path / "out/derived.json").read_bytes()
    child["sections"]["budget_summary"] = {"status": "changed"}
    with pytest.raises(ValueError, match="Immutable artifact differs"):
        build(tmp_path, child, ref)
    assert (tmp_path / "out/derived.json").read_bytes() == saved


def test_overflowing_integer_cannot_create_a_nonfinite_loss(tmp_path):
    env = envelope(tmp_path, analysis())
    ref = sealed_inputs(tmp_path, [draw(included=[10**400])])
    with pytest.raises(ValueError, match="finite scalar"):
        build(tmp_path, env, ref)
