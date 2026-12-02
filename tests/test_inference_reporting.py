"""Original-producer-shaped metadata; no fit/sample/attack execution."""

import copy
import json

import pytest
from shadow_zoo import artifacts as a
from shadow_zoo import inference_contracts as ic
from shadow_zoo import inference_reporting as ir

from .test_inference_contracts import fixture_run, read, save, seal, tree_bytes


def replace_seal(root, name, body):
    (root / name).write_bytes(a.json_bytes(body))
    ref = a.reference(root / name, root)
    anchor = "plan.anchor.json" if name == "plan.lock.json" else name + ".anchor.json"
    (root / anchor).write_bytes(a.json_bytes(ref))
    return ref


def generalization(root, *, lifecycle=True):
    plan, report, _ = fixture_run(root, lifecycle=lifecycle)
    body = a.read_json(root / "report.json")
    body["summaries"] = [
        {
            "family": "private-condition",
            "contrasts": {
                "auc": {
                    "mean": 0.72,
                    "paired_minus_direct": 0.12,
                    "interval": [0.05, 0.19],
                    "assessment": "improved",
                },
            },
        }
    ]
    report = replace_seal(root, "report.json", body)
    contract = read(root, plan, report)
    return plan, report, contract


def run(root, output, plan, report, contract, profile="generalization", **kwargs):
    return ir.build_inference_report(
        root,
        output,
        profile=profile,
        plan_sha256=plan["sha256"],
        report_sha256=report["sha256"],
        contract=contract,
        **kwargs,
    )


def fixture_contract(plan, report, identities=()):
    nodes, edges, observations, rosters = {}, [], [], {}

    def node(kind, identifier):
        ref = {"kind": kind, "namespace": "private-fixture", "id": identifier}
        nodes[kind, identifier] = {"key": ref, "definition_sha256": None, "details": {}}
        return ref

    for world, role, sources, queries in identities:
        records = [node("record", identifier) for identifier in sources]
        roster = a.fingerprint(records)
        rosters[roster] = records
        draw = node("draw", world)
        for record in records:
            edges.append({"child": draw, "parent": record, "relation": "derived_from"})
        for index, identifier in enumerate(queries):
            query = node("query", world + ":" + str(index))
            units = {kind: [] for kind in ic.KINDS}
            units.update(record=[node("record", identifier)], query=[query], draw=[draw])
            for parent in (draw, *units["record"]):
                edges.append({"child": query, "parent": parent, "relation": "derived_from"})
            observations.append(
                {
                    "id": world + ":" + str(index),
                    "world_id": world,
                    "role": role,
                    "units": units,
                    "source_roster": roster,
                    "unknown_reasons": {
                        k: "Metadata unavailable" for k, v in units.items() if not v
                    },
                }
            )
    return ic.InferenceContract.from_dict(
        {
            "schema_version": ic.VERSION,
            "analysis_id": "sidecar-fixture",
            "trusted_inputs": {"plan": plan, "report": report},
            "estimand": "private-estimand",
            "target_law": "private-target-law",
            "conditional_on": [],
            "nodes": list(nodes.values()),
            "relationships": edges,
            "observations": observations,
            "source_rosters": rosters,
            "independence_evidence": {
                "unit": "population",
                "scope": "fixture",
                "state": "unconfirmed",
                "authority": None,
                "revision": None,
                "references": [],
                "reason": "No independent population evidence",
            },
        }
    )


def runner(root, *, schema="shadow-zoo-mia-v1", prefix="one", external=None):
    ids = [prefix + "-member", prefix + "-control", prefix + "-background"]
    query_ids = ids[1::-1]
    leaves = [
        save(root, f"episodes/evaluation-0/{k}.json", body)
        for k, body in (
            ("member", [{"x": 0}]),
            ("background", [{"x": 2}]),
            ("query", [{"x": 1}, {"x": 0}]),
            ("truth", {"query_ids": query_ids, "labels": [0, 1], "rare": [False, False]}),
        )
    ]
    plan = save(
        root,
        "plan.lock.json",
        {
            "config": {"schema_version": schema, "generator": {"outputs": ["g"]}},
            "episodes": [
                {
                    "id": "evaluation-0",
                    "split": "evaluation",
                    "fold": 0,
                    "source_ids": ids,
                    "query_ids": query_ids,
                    "leaves": leaves,
                }
            ],
            "snapshots": [],
            "external_sources": external or [],
        },
    )
    save(root, "plan.anchor.json", plan)
    hidden = save(root, "tasks/fit/private-input.json", {"data": "private-data"})
    model = save(root, "tasks/fit/model.json", {"dummy_state": True})
    fit_receipt = save(
        root,
        "tasks/fit/receipt.json",
        {
            "inputs": [plan, hidden],
            "outputs": [model],
        },
    )
    generated = save(root, "tasks/generate/release.json", [{"x": 5}])
    generated_receipt = save(
        root,
        "tasks/generate/receipt.json",
        {
            "inputs": [plan, model, fit_receipt],
            "outputs": [generated],
        },
    )
    generated_seal = seal(
        root,
        "generate-seal.json",
        {
            "plan": plan,
            "receipts": [generated_receipt],
            "records": [],
        },
    )
    predicted = save(
        root, "tasks/predict/prediction.json", {"query_ids": query_ids, "scores": {"a": [0, 1]}}
    )
    prediction_receipt = save(
        root,
        "tasks/predict/receipt.json",
        {
            "inputs": [plan, generated_seal, generated],
            "outputs": [predicted],
        },
    )
    predictions = seal(
        root,
        "predict-seal.json",
        {
            "plan": plan,
            "receipts": [prediction_receipt],
            "records": [
                {
                    "episode": "evaluation-0",
                    "family": "g",
                    "release": generated,
                    "prediction": predicted,
                }
            ],
        },
    )
    calibration = seal(
        root, "calibration-seal.json", {"prediction_seal": predictions, "threshold": 0.5}
    )
    metrics = save(root, "evaluation-metrics.json", [{"auc": 0.8}])
    report = seal(
        root,
        "report.json",
        {
            "plan": plan,
            "prediction_seal": predictions,
            "calibration_seal": calibration,
            "metrics": metrics,
            "summaries": [
                {
                    "family": "private-family",
                    "method": "private-method",
                    "mean_auc": 0.8,
                    "interval": None,
                }
            ],
        },
    )
    return plan, report, [("evaluation-0", "confirmation", ids, query_ids)]


def cross(root, *, mode="fixed"):
    task = root / "tasks" / "private-task"
    plan, report, identities = runner(task / "confirmation" / "cell")
    child_ref = a.reference(task / "confirmation/cell/report.json", task)
    config = {
        "schema_version": "shadow-zoo-cross-evaluation-v1",
        "tasks": [{"id": "private-task", "mode": mode}],
    }
    campaign = save(root, "campaign.lock.json", {"config": config, "inputs": {}, "sources": []})
    seal(
        root,
        "prepared.json",
        {
            "campaign_sha256": campaign["sha256"],
            "tasks": [
                {"id": "private-task", "artifact_root": "tasks/private-task"},
            ],
        },
    )
    selection_body = {"mode": mode, "baseline_candidate": 0, "selected_candidate": 0}
    if mode == "bayesian":
        # An unselected prepared cell has no report and must still be verified
        # in its own root; no earlier report traversal can supply that context.
        unselected = task / "confirmation" / "unselected"
        runner(unselected, prefix="unused")
        (unselected / "report.json").unlink()
        (unselected / "report.json.anchor.json").unlink()
        lock = save(task, "search.lock.json", {"config": {}, "sources": []})
        search_prepared = seal(
            task,
            "prepared.json",
            {
                "search_sha256": lock["sha256"],
                "plans": [
                    a.reference(task / "confirmation/cell/plan.lock.json", task),
                    a.reference(unselected / "plan.lock.json", task),
                ],
            },
        )
        proposal = seal(
            task,
            "trials/0000-proposal.json",
            {"search_sha256": lock["sha256"], "previous": search_prepared},
        )
        observation = seal(
            task, "trials/0000-observation.json", {"proposal": proposal, "reports": [child_ref]}
        )
        search = seal(
            task,
            "search-0001.json",
            {
                "search_sha256": lock["sha256"],
                "trials": [{"reports": [child_ref]}],
                "previous": observation,
            },
        )
        selection_body["search"] = search
    selected = seal(task, "selection.json", selection_body)
    selections = seal(
        root,
        "selections.json",
        {
            "campaign_sha256": campaign["sha256"],
            "tasks": [
                {"id": "private-task", "selection": selected},
            ],
        },
    )
    prediction = a.reference(task / "confirmation/cell/predict-seal.json", task)
    predictions = seal(
        root,
        "confirmation-predictions.json",
        {
            "selections": selections,
            "tasks": [
                {"id": "private-task", "predictions": [prediction]},
            ],
        },
    )
    report = seal(
        root,
        "report.json",
        {
            "campaign_sha256": campaign["sha256"],
            "confirmation_predictions": predictions,
            "rows": [
                {
                    "id": "private-task",
                    "baseline": {"reports": [child_ref], "mean_auc": 0.8},
                    "selected": {"reports": [child_ref], "mean_auc": 0.8},
                    "auc_delta": 0.0,
                }
            ],
            "macro": [{"datasets": 1, "baseline_auc": 0.8, "selected_auc": 0.8}],
        },
    )
    identities = [
        ("tasks/private-task/confirmation/cell::" + w, r, s, q) for w, r, s, q in identities
    ]
    return campaign, report, identities


def test_generalization_preserves_old_bytes_and_improved_as_legacy_diagnostic(tmp_path):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    before = tree_bytes(root)
    result = run(root, output, plan, report, contract)
    assert result["legacy_diagnostic"]["report.json"] == a.read_json(root / "report.json")
    assert (
        result["legacy_diagnostic"]["report.json"]["summaries"][0]["contrasts"]["auc"]["assessment"]
        == "improved"
    )
    assert result["population_confirmation"] == "not_established"
    public = a.read_json(output / "public.json")
    assert {
        "mean": 0.72,
        "paired_minus_direct": 0.12,
        "interval": [0.05, 0.19],
        "assessment": "improved",
    }.items() <= public["legacy_diagnostic"][-1].items()
    assert "private-" not in json.dumps(public)
    assert result["resampling_unit"] is None
    assert result["declared_vs_verified_counts"]["verified_independent_clusters"] is None
    assert before == tree_bytes(root)
    scientific = {k: v for k, v in tree_bytes(output).items() if not k.startswith("invocations/")}
    assert run(root, output, plan, report, contract) == result
    assert scientific == {
        k: v for k, v in tree_bytes(output).items() if not k.startswith("invocations/")
    }
    assert len(list((output / "invocations").iterdir())) == 2


@pytest.mark.parametrize("schema", sorted(ir._SCHEMAS["runner"]))
def test_runner_profiles_verify_receipt_closure_and_query_rosters(tmp_path, schema):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, identities = runner(root, schema=schema)
    before = tree_bytes(root)
    contract = fixture_contract(plan, report, identities)
    result = run(root, output, plan, report, contract, profile="runner")
    assert result["identity_alignment"] == "query_order_and_declared_source_rosters_verified"
    verified = a.read_json(output / "private/verified-inputs.json")
    assert "tasks/fit/private-input.json" in {r["path"] for r in verified}
    assert before == tree_bytes(root)


@pytest.mark.parametrize("mode", ["fixed", "bayesian"])
def test_cross_task_context_nested_reports_and_repeated_references(tmp_path, mode):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, identities = cross(root, mode=mode)
    before = tree_bytes(root)
    result = run(
        root, output, plan, report, fixture_contract(plan, report, identities), profile="cross"
    )
    assert len(result["legacy_diagnostic"]) == 2
    assert result["identity_alignment"] == "query_order_and_declared_source_rosters_verified"
    assert before == tree_bytes(root)


@pytest.mark.parametrize(
    "profile,path",
    [
        ("generalization", "worlds/0/member.json"),
        ("generalization", "tasks/generator_fit-0/receipt.json"),
        ("runner", "tasks/fit/private-input.json"),
        ("runner", "tasks/predict/receipt.json"),
        ("cross", "tasks/private-task/confirmation/cell/tasks/fit/private-input.json"),
        ("cross", "tasks/private-task/selection.json.anchor.json"),
    ],
)
@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_missing_or_corrupt_transitive_input_rejected_before_publication(
    tmp_path, profile, path, damage
):
    root, output = tmp_path / "old", tmp_path / "analysis"
    if profile == "generalization":
        plan, report, contract = generalization(root)
    else:
        plan, report, identities = (runner if profile == "runner" else cross)(root)
        contract = fixture_contract(plan, report, identities)
    target = root / path
    if damage == "missing":
        target.unlink()
    else:
        target.write_text("{}")
    before = tree_bytes(root)
    with pytest.raises((ValueError, FileNotFoundError)):
        run(root, output, plan, report, contract, profile=profile)
    assert not output.exists()
    assert before == tree_bytes(root)


def test_missing_optional_metadata_stays_unknown_and_empty_contract_does_not_invent_units(tmp_path):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root, lifecycle=False)
    result = run(root, output, plan, report, contract)
    assert "legacy_generator_fit_seal_not_available" in result["unknown_reasons"]
    assert result["declared_vs_verified_counts"]["declared"]["fit"] is None
    empty = fixture_contract(plan, report)
    result = run(root, tmp_path / "empty", plan, report, empty)
    assert result["identity_alignment"] == "no_observations_declared"
    assert result["declared_vs_verified_counts"]["declared"]["person"] is None


@pytest.mark.parametrize("location", ["same", "inside", "ancestor", "symlink", "symlink-parent"])
def test_output_boundaries_reject_without_writing_old_run(tmp_path, location):
    root = tmp_path / "old"
    plan, report, contract = generalization(root)
    before = tree_bytes(root)
    output = {"same": root, "inside": root / "sidecar", "ancestor": tmp_path}.get(location)
    if output is None:
        link = tmp_path / "link"
        link.symlink_to(root, target_is_directory=True)
        output = link if location == "symlink" else link / "sidecar"
    with pytest.raises(ValueError, match="symlink|disjoint"):
        run(root, output, plan, report, contract)
    assert before == tree_bytes(root)


@pytest.mark.parametrize("changed", ["contract", "source", "spec"])
def test_analysis_root_reuse_rejects_changed_contract_or_implementation(
    tmp_path, monkeypatch, changed
):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    run(root, output, plan, report, contract)
    before = tree_bytes(output)
    if changed == "contract":
        value = contract.as_dict()
        value["estimand"] += " changed"
        contract = ic.InferenceContract.from_dict(value)
    else:
        binding = copy.deepcopy(ir._binding())
        if changed == "source":
            binding["sources"]["inference_reporting"] = "a" * 64
        else:
            binding["specification"]["version"] += " changed"
        monkeypatch.setattr(ir, "_binding", lambda: binding)
    with pytest.raises(ValueError, match="different inputs/source/specification"):
        run(root, output, plan, report, contract)
    assert before == tree_bytes(output)


def test_interruption_after_ownership_is_resumable_and_has_no_completion_marker(
    tmp_path, monkeypatch
):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    original = a.publish_json

    def interrupt(path, value):
        if path.name == "inventory.json":
            raise RuntimeError("simulated interruption")
        original(path, value)

    with monkeypatch.context() as m:
        m.setattr(a, "publish_json", interrupt)
        with pytest.raises(RuntimeError, match="interruption"):
            run(root, output, plan, report, contract)
    assert (output / "analysis.lock.json").exists()
    assert not (output / "completion.json").exists()
    run(root, output, plan, report, contract)
    a.verify(output, a.read_json(output / "completion.json")["artifacts"])


def test_contract_query_permutation_is_rejected(tmp_path):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, identities = runner(root)
    world, role, sources, queries = identities[0]
    contract = fixture_contract(plan, report, [(world, role, sources, queries[::-1])])
    with pytest.raises(ValueError, match="query order/source/role"):
        run(root, output, plan, report, contract, profile="runner")
    assert not output.exists()


def test_external_inputs_require_explicit_content_checked_mapping(tmp_path):
    external = tmp_path / "source.json"
    external.write_text("original input")
    ref = a.reference(external, external.parent)
    root, output = tmp_path / "old", tmp_path / "analysis"
    name = "/private-original-location/source.json"
    plan, report, identities = runner(root, external=[{"absolute_path": name, "reference": ref}])
    contract = fixture_contract(plan, report, identities)
    with pytest.raises(ValueError, match="explicit authorized mapping"):
        run(root, output, plan, report, contract, profile="runner")
    run(root, output, plan, report, contract, profile="runner", external_inputs={name: external})
    assert name not in (output / "public.json").read_text()
    external.write_text("changed input")
    with pytest.raises(ValueError, match="External source hash"):
        run(
            root,
            tmp_path / "changed",
            plan,
            report,
            contract,
            profile="runner",
            external_inputs={name: external},
        )


@pytest.mark.parametrize("name", ["analysis.lock.json", "private/contract.json", "public.json"])
def test_corrupt_existing_sidecar_is_rejected(tmp_path, name):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    run(root, output, plan, report, contract)
    (output / name).write_text("{}")
    with pytest.raises(ValueError, match="different inputs|Immutable artifact differs"):
        run(root, output, plan, report, contract)


@pytest.mark.parametrize("kind", ["input", "private-output", "invocation-output"])
def test_symlink_descendants_are_rejected(tmp_path, kind):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    if kind == "input":
        path = root / "worlds/0/member.json"
        saved = tmp_path / "saved.json"
        saved.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(saved)
    else:
        run(root, output, plan, report, contract)
        directory = output / ("private" if kind == "private-output" else "invocations")
        directory.rename(tmp_path / "saved")
        directory.symlink_to(tmp_path / "saved", target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        run(root, output, plan, report, contract)


@pytest.mark.parametrize(
    "change", ["operator-plan", "operator-report", "contract-anchor", "record-definition"]
)
def test_source_and_contract_anchors_are_checked_before_publication(tmp_path, change):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, contract = generalization(root)
    if change.startswith("operator-"):
        plan, report = copy.deepcopy(plan), copy.deepcopy(report)
        (plan if change == "operator-plan" else report)["sha256"] = "a" * 64
    else:
        value = contract.as_dict()
        if change == "contract-anchor":
            value["trusted_inputs"]["plan"]["sha256"] = "a" * 64
        else:
            next(n for n in value["nodes"] if n["key"]["kind"] == "record")["definition_sha256"] = (
                "a" * 64
            )
        contract = ic.InferenceContract.from_dict(value)
    with pytest.raises(ValueError, match="anchor differs|references differ|definition differs"):
        run(root, output, plan, report, contract)
    assert not output.exists()


def test_declared_source_snapshot_must_match_its_frozen_bytes(tmp_path):
    root, output = tmp_path / "old", tmp_path / "analysis"
    plan, report, identities = runner(root)
    body = a.read_json(root / "plan.lock.json")
    body["source_contract"] = [{"label": "shadow_zoo/runner.py", "sha256": "a" * 64, "bytes": 1}]
    plan = replace_seal(root, "plan.lock.json", body)
    # The inconsistency is rejected at the source/snapshot boundary, before
    # evaluating any other references that still carry the earlier plan hash.
    with pytest.raises(ValueError, match="snapshot binding"):
        run(
            root, output, plan, report, fixture_contract(plan, report, identities), profile="runner"
        )
    assert not output.exists()


# B03 metadata-only two-world source: identical query IDs deliberately cannot
# authorize joining a different world's sealed prediction or truth artifact.
def aggregation_source(root, *, second_role="evaluation", missing_scores=False):
    episodes, identities, predictions, metrics = [], [], [], []
    for i in range(2):
        world = f"evaluation-{i}"
        ids, queries = ["m", "n", "b"], ["n", "m"]
        if i == 1 and second_role != "evaluation":
            # A valid cross-role fixture must use disjoint source/query records.
            ids, queries = ["cal-" + value for value in ids], [
                "cal-" + value for value in queries
            ]
        leaves = [
            save(root, f"episodes/{world}/{name}.json", body)
            for name, body in (
                ("member", [{"x": 0}]),
                ("background", [{"x": 2}]),
                ("query", [{"x": 1}, {"x": 0}]),
                ("truth", {"query_ids": queries, "labels": [0, 1], "rare": [False, False]}),
            )
        ]
        split = "evaluation" if i == 0 else second_role
        episodes.append(
            {
                "id": world,
                "split": split,
                "fold": i,
                "source_ids": ids,
                "query_ids": queries,
                "leaves": leaves,
            }
        )
        identities.append(
            (world, "confirmation" if split == "evaluation" else "calibration", ids, queries)
        )
        prediction = save(
            root,
            f"tasks/predict/{i}.json",
            {"query_ids": queries, "scores": {} if missing_scores else {"a": [i, 1 - i]}},
        )
        predictions.append({"episode": world, "family": "g", "prediction": prediction})
        metrics.append({"fold": i, "family": "g", "method": "a", "auc": 1 - i})
    plan = save(
        root,
        "plan.lock.json",
        {
            "config": {"schema_version": "shadow-zoo-mia-v1", "generator": {"outputs": ["g"]}},
            "episodes": episodes,
            "snapshots": [],
            "external_sources": [],
        },
    )
    save(root, "plan.anchor.json", plan)
    prediction_seal = seal(
        root, "predict-seal.json", {"plan": plan, "records": predictions, "receipts": []}
    )
    calibration = seal(
        root, "calibration-seal.json", {"prediction_seal": prediction_seal, "threshold": 0.5}
    )
    metric_ref = save(root, "evaluation-metrics.json", metrics)
    report = seal(
        root,
        "report.json",
        {
            "plan": plan,
            "prediction_seal": prediction_seal,
            "calibration_seal": calibration,
            "metrics": metric_ref,
            "summaries": [{"family": "g", "method": "a", "mean_auc": 0.5}],
        },
    )
    contract = fixture_contract(plan, report, identities)

    def selector(path, pointer):
        return {"artifact": a.reference(root / path, root), "pointer": pointer}

    rows = []
    for i in range(2):
        truth = f"episodes/evaluation-{i}/truth.json"
        prediction = f"tasks/predict/{i}.json"
        rows.append(
            {
                "release_id": f"r{i}",
                "population_id": f"p{i}",
                "dataset_id": f"d{i}",
                "world_id": f"evaluation-{i}",
                "family": "g",
                "method": "a",
                "auc": selector("evaluation-metrics.json", [i, "auc"]),
                "raw": {
                    "query_ids": selector(truth, ["query_ids"]),
                    "labels": selector(truth, ["labels"]),
                    "score_query_ids": selector(prediction, ["query_ids"]),
                    "scores": selector(prediction, ["scores", "a"]),
                    "game_id": "toy-game",
                    "score_scale_id": "declared-toy-scale",
                    "score_direction": "higher_is_positive",
                },
            }
        )
    request = {
        "analysis_id": "aggregation-fixture",
        "estimand": "release_macro",
        "corpus_map": {"d0": "C", "d1": "C"},
        "weights": None,
        "releases": rows,
    }
    return plan, report, contract, request


def aggregation_build(root, output, plan, report, contract, request):
    return ir.build_auc_aggregation_report(
        root,
        output,
        profile="runner",
        plan_sha256=plan["sha256"],
        report_sha256=report["sha256"],
        contract=contract,
        request=request,
    )


def test_aggregation_reconstructs_release_auc_and_preserves_default_v1_mean(tmp_path):
    root = tmp_path / "old"
    plan, report, contract, request = aggregation_source(root)
    original = tree_bytes(root)
    default = run(root, tmp_path / "default", plan, report, contract, profile="runner")
    assert default["legacy_diagnostic"]["report.json"]["summaries"][0]["mean_auc"] == 0.5
    assert "aggregation" not in default
    for row in request["releases"]:
        row["raw"] = None
    new = aggregation_build(root, tmp_path / "new", plan, report, contract, request)
    assert new["aggregation"]["status"] == "complete" and new["aggregation"]["auc"] == 0.5
    assert new["legacy_diagnostic"] == default["legacy_diagnostic"]
    assert tree_bytes(root) == original
    assert a.read_json(tmp_path / "new/completion.json")["artifacts"]


@pytest.mark.parametrize(
    "condition,reason",
    [
        ("unknown_scale", "unknown_pool_score_scale"),
        ("missing_raw", "pool_requires_raw_scores"),
        ("missing_scores", "pool_requires_raw_scores"),
    ],
)
def test_aggregation_pool_refusal_is_saved_without_replacing_legacy_mean(
    tmp_path, condition, reason
):
    root = tmp_path / "old"
    plan, report, contract, request = aggregation_source(
        root, missing_scores=condition == "missing_scores"
    )
    request["estimand"] = "explicit_pool"
    if condition == "unknown_scale":
        for row in request["releases"]:
            row["raw"]["score_scale_id"] = "unknown"
    elif condition == "missing_raw":
        for row in request["releases"]:
            row["raw"] = None
    original = tree_bytes(root)
    result = aggregation_build(root, tmp_path / "new", plan, report, contract, request)
    assert result["aggregation"]["status"] == "rejected"
    assert result["aggregation"]["reason"] == reason
    assert result["legacy_diagnostic"]["report.json"]["summaries"][0]["mean_auc"] == 0.5
    assert (tmp_path / "new/completion.json").is_file() and tree_bytes(root) == original
    if condition == "missing_scores":
        assert "missing_raw_scores" in result["unknown_reasons"]


def test_aggregation_pool_sealed_query_alignment_and_public_private_boundary(tmp_path):
    root = tmp_path / "old"
    plan, report, contract, request = aggregation_source(root)
    request["estimand"] = "explicit_pool"
    original = tree_bytes(root)
    result = aggregation_build(root, tmp_path / "new", plan, report, contract, request)
    assert result["aggregation"]["auc"] == 0.5
    assert result["aggregation"]["pool_pair_counts"]["raw_pair_count"] == 4
    public = (tmp_path / "new/public.json").read_text()
    for value in (
        '"scores"',
        '"labels"',
        '"query_ids"',
        "toy-game",
        "declared-toy-scale",
        "evaluation-0",
        "tasks/predict",
        '"C"',
        '"p0"',
    ):
        assert value not in public
    assert tree_bytes(root) == original
    result["aggregation"]["counts"]["corpora"] = 900
    assert a.read_json(tmp_path / "new/report.json")["aggregation"]["counts"]["corpora"] == 1


@pytest.mark.parametrize(
    "change",
    [
        "truth",
        "prediction",
        "summary",
        "world_role",
        "new_artifact",
        "corrupt_anchor",
        "corrupt_input",
        "same_world_new_release",
        "different_world_same_release",
    ],
)
def test_aggregation_wrong_world_or_source_rejected_before_publication(tmp_path, change):
    root, output = tmp_path / "old", tmp_path / "new"
    plan, report, contract, request = aggregation_source(
        root, second_role="calibration" if change == "world_role" else "evaluation"
    )
    first, second = request["releases"]
    if change == "truth":
        first["raw"]["labels"] = second["raw"]["labels"]
    elif change == "prediction":
        first["raw"]["scores"] = second["raw"]["scores"]
        first["raw"]["score_query_ids"] = second["raw"]["score_query_ids"]
    elif change == "summary":
        first["auc"] = second["auc"]
    elif change == "new_artifact":
        ref = save(root, "not-in-source-graph.json", [0, 1])
        first["raw"]["scores"] = {"artifact": ref, "pointer": ["scores", "a"]}
    elif change == "corrupt_anchor":
        (root / "plan.anchor.json").write_text("{}")
    elif change == "corrupt_input":
        (root / "tasks/predict/0.json").write_text("{}")
    elif change == "same_world_new_release":
        second["world_id"] = first["world_id"]
    elif change == "different_world_same_release":
        second["release_id"] = first["release_id"]
    original = tree_bytes(root)
    with pytest.raises((ValueError, KeyError)):
        aggregation_build(root, output, plan, report, contract, request)
    assert tree_bytes(root) == original and not output.exists()


def test_aggregation_output_ownership_request_source_and_disjoint_boundaries(tmp_path, monkeypatch):
    root, output = tmp_path / "old", tmp_path / "new"
    plan, report, contract, request = aggregation_source(root)
    first = aggregation_build(root, output, plan, report, contract, request)
    stable = tree_bytes(output)
    assert aggregation_build(root, output, plan, report, contract, request) == first
    assert tree_bytes(output) == stable
    changed = copy.deepcopy(request)
    changed["weights"] = {"r0": 1, "r1": 2}
    with pytest.raises(ValueError, match="different inputs/source"):
        aggregation_build(root, output, plan, report, contract, changed)
    with pytest.raises(ValueError, match="disjoint"):
        aggregation_build(root, root / "new", plan, report, contract, request)
    monkeypatch.setattr(ir, "_binding", lambda: {"different": "analysis implementation"})
    with pytest.raises(ValueError, match="different inputs/source"):
        aggregation_build(root, output, plan, report, contract, request)
    assert tree_bytes(output) == stable


# B05-W01: producer-shaped sealed metadata only; no producer or model execution.
def zero_fp_fixture(
    root, *, support=100, arm="direct", rare=False, stratum="nonmember",
    all_ties=False, person_repeat=1, contradiction=None,
):
    from .test_inference_contracts import owner_map

    arms = ("direct", "single_world", "multi_world", "learned_selector")
    definitions, worlds = [], []
    for index, role in enumerate(("fit", "fit", "selection", "calibration", "confirmation")):
        definition = {
            "id": f"zero-world-{index}", "role": role,
            "population": f"zero-population-{index}", "transfer_axis": "development",
            "dataset": {"adapter": "metadata_fixture_only", "params": {"alias": index}},
            "family": "g", "seed": index + 31,
        }
        definitions.append(definition)
        rows = [{"x": i % 5} for i in range(2 * support + 1)]
        ids = [f"zero-source-{index}-{i}" for i in range(len(rows))]
        query_ids = ids[support:2 * support] + ids[:support]
        query = rows[support:2 * support] + rows[:support]
        leaves = {
            name: save(root, f"worlds/{index}/{name}.json", body)
            for name, body in (
                ("member", rows[:support]), ("control", rows[support:2 * support]),
                ("background", rows[2 * support:]), ("query", query),
                ("truth", {"query_ids": query_ids, "labels": [0] * support + [1] * support,
                           "rare": [rare and row["x"] == 0 for row in query]}),
            )
        }
        worlds.append({**definition, "index": index, "source_ids": ids,
                       "leaves": leaves, "custody": {"metadata_fixture": True}})
    snapshot = save(root, "source_snapshot/fixture.json", {"origin": "zero-FP metadata fixture"})
    config = {
        "schema_version": "shadow-zoo-generalization-v1", "protocol": "family_unknown_transfer",
        "worlds": definitions, "member_count": support, "background_count": 1,
        "release_count": 2, "generators": {"g": {"adapter": "metadata_fixture_only", "params": {}}},
        "seed": 9, "target_fpr": 0.01, "rare": {"column": "x", "equals": 0} if rare else None,
        "features": ["metadata_score"], "direct": "metadata_score",
        "statistics": {"confidence": 0.95, "minimum_rare_support": 1,
                       "minimum_calibration_nonmembers": 1},
    }
    plan = seal(root, "plan.lock.json", {
        "config": config, "schema": {"columns": ["x"], "numeric": ["x"], "categorical": []},
        "worlds": worlds, "snapshots": [snapshot], "external_sources": [],
        "attacker_visible": ["release", "background", "query", "schema"],
    })

    def task(stage, identity, inputs, payload):
        prefix = f"tasks/{stage}-{identity}"
        output = save(root, prefix + "/artifact.json", payload)
        seal(root, prefix + "/receipt.json", {
            "key": {"stage": stage, "identity": str(identity), "plan": plan},
            "inputs": [plan, *inputs], "outputs": [output],
        })
        return output

    def scores_for(world):
        scores = [0.5 if world["role"] == "calibration" or all_ties else 0.0] * support
        scores += [0.5 if all_ties else 1.0] * support
        if contradiction == "actual_fp" and world["role"] == "confirmation":
            scores[0] = 1.0
        return scores

    fits, samples, features = [], [], []
    for w in worlds:
        i = w["index"]
        model = task("generator_fit", i, [w["leaves"]["member"]],
                     {"dummy_state_not_executable": True, "seed": w["seed"]})
        release = task("sample", i, [model], [{"x": i}] * 2)
        feature = task("features", i, [release, w["leaves"]["background"], w["leaves"]["query"]],
                       {"features": [[score] for score in scores_for(w)], "descriptor": [0.0]})
        fits.append({"index": i, "model": model, "fit_count": 1})
        samples.append({"index": i, "model": model, "release": release,
                        "fit_count": 1, "sampling_count": 1, "generated_rows": 2})
        features.append({"index": i, "features": feature})
    stages = {}
    for stage, records in (("generator_fit", fits), ("sample", samples), ("features", features)):
        stages[stage] = seal(root, stage + "-seal.json", {"plan": plan, "records": records})
    attacks = []
    for attack_arm in arms[1:]:
        indices = [2] if attack_arm == "learned_selector" else (
            [0] if attack_arm == "single_world" else [0, 1])
        inputs = [ref for i in indices
                  for ref in (features[i]["features"], worlds[i]["leaves"]["truth"])]
        model = task("attack_fit", attack_arm, inputs, {"dummy_state_not_executable": True})
        attacks.append({"arm": attack_arm, "adapter": "metadata_fixture_only",
                        "training_world_indices": indices, "model": model})
    stages["attack_fit"] = seal(root, "attack_fit-seal.json", {"plan": plan, "records": attacks})
    predictions = []
    score_vectors = {}
    for w in worlds[3:]:
        scores = scores_for(w)
        score_vectors[w["id"]] = scores
        inputs = [features[w["index"]]["features"], *[m["model"] for m in attacks]]
        prediction = task("predict", w["index"], inputs,
                          {"scores": {attack_arm: list(scores) for attack_arm in arms}})
        predictions.append({"index": w["index"], "prediction": prediction})
    stages["predict"] = seal(root, "predict-seal.json", {"plan": plan, "records": predictions})
    calibration_inputs = [stages["predict"], predictions[0]["prediction"],
                          worlds[3]["leaves"]["truth"]]
    if contradiction == "calibration_inputs":
        calibration_inputs[-1] = worlds[4]["leaves"]["truth"]
    calibration = {
        "inputs": calibration_inputs, "protocol": config["protocol"], "target_fpr": 0.01,
        "tie_rule": "strict_greater_than", "quantile": "higher",
        "thresholds": [{"scope": "global", "arm": attack_arm, "nonmember_support": support,
                        "unique_nonmember_records": support, "population_clusters": 1,
                        "threshold": 0.5} for attack_arm in arms],
        "confirmation_truth_used": False, "family_used_for_routing": False,
    }
    if contradiction == "calibration_policy":
        calibration["confirmation_truth_used"] = True
    stages["calibrate"] = seal(root, "calibrate-seal.json", calibration)
    opening = seal(root, "confirmation-opening.json", {
        "prediction": stages["features"] if contradiction == "opening" else stages["predict"],
        "calibration": stages["calibrate"], "first_opened_at_utc": "2026-10-19T00:00:00Z",
    })
    w = worlds[4]
    truth = a.read_json(root / w["leaves"]["truth"]["path"])
    scores = score_vectors[w["id"]]
    metrics = []
    for attack_arm in arms:
        metric = {"world": w["id"], "population": w["population"], "family": w["family"],
                  "transfer_axis": w["transfer_axis"], "arm": attack_arm,
                  "threshold": 0.5, "target_fpr": 0.01, "calibration_nonmembers": support,
                  "auc": 0.5 if all_ties else (
                      1 - 0.5 / support if contradiction == "actual_fp" else 1.0)}
        for group, label, rare_only in (("member", 1, False), ("nonmember", 0, False),
                                        ("rare_member", 1, True), ("rare_nonmember", 0, True)):
            mask = [i for i, (y, r) in enumerate(zip(truth["labels"], truth["rare"], strict=True))
                    if y == label and (not rare_only or r)]
            positives = sum(scores[i] > 0.5 for i in mask)
            metric[group + "_support"] = len(mask)
            metric[group + "_positives"] = positives
            metric[group + "_rate"] = positives / len(mask) if mask else None
        metric["tpr"], metric["fpr"] = metric["member_rate"], metric["nonmember_rate"]
        if contradiction == "report_count" and attack_arm == arm:
            metric["nonmember_support"] += 1
        if contradiction == "report_threshold" and attack_arm == arm:
            metric["threshold"] = 0.4
        metrics.append(metric)
    report = seal(root, "report.json", {
        "inputs": [stages[s] for s in ("sample", "attack_fit", "predict", "calibrate")]
                  + [predictions[1]["prediction"], worlds[4]["leaves"]["truth"]],
        "protocol": config["protocol"], "metrics": metrics, "summaries": [],
        "target_fpr": 0.01, "tie_rule": "strict_greater_than",
        "calibration_truth_retuning": False, "arms": list(arms),
    })
    identities = owner_map(worlds)
    if person_repeat > 1:
        controls = {identifier: i for i, identifier in enumerate(
            w["source_ids"][support:2 * support])}
        for mapping in identities["records"]:
            if mapping["source_id"] in controls:
                person = controls[mapping["source_id"]] // person_repeat
                mapping["person"]["id"] = "repeat-person:" + str(person)
    value = read(root, plan, report, identity_map=identities).as_dict()
    selected_world_rows = [r for r in value["observations"] if r["world_id"] == w["id"]]
    conditions = selected_world_rows[0]["units"]["fit"] + selected_world_rows[0]["units"]["sample"]
    if arm != "direct":
        nodes = {a.fingerprint(n["key"]): n for n in value["nodes"]}
        conditions += [r for r in selected_world_rows[0]["units"]["attack_fit"]
                       if nodes[a.fingerprint(r)]["details"]["arm"] == arm]
    value["conditional_on"] = conditions
    selected = [r["id"] for r, label, is_rare in zip(
        selected_world_rows, truth["labels"], truth["rare"], strict=True)
        if label == 0 and (stratum == "nonmember" or is_rare)]
    fixed = [stages["calibrate"], samples[4]["model"], samples[4]["release"]]
    if arm != "direct":
        fixed += [m["model"] for m in attacks if m["arm"] == arm]
    fixed = list({a.fingerprint(ref): ref for ref in fixed}.values())
    statement = {
        "schema_version": "shadow-zoo-zero-fp-independence-v1",
        "estimand_sha256": a.fingerprint(value["estimand"]),
        "target_law_sha256": a.fingerprint(value["target_law"]),
        "conditional_on_sha256": a.fingerprint(conditions),
        "selected_observations_sha256": a.fingerprint(selected), "trial_unit": "person",
        "model": "iid_bernoulli_common_probability", "fixed_artifacts": fixed,
    }
    if contradiction == "statement":
        statement["selected_observations_sha256"] = "a" * 64
    statement_ref = save(root, "zero-fp-independence.json", statement)
    value["independence_evidence"] = {
        "unit": "person", "scope": "selected fixed-condition zero-FP fixture trials",
        "state": "known", "authority": "metadata-fixture-owner", "revision": "zero-fp-v1",
        "references": [{"locator": statement_ref["path"], "sha256": statement_ref["sha256"]}],
        "reason": None,
    }
    contract = ic.InferenceContract.from_dict(value)
    return {"root": root, "plan": plan, "report": report, "contract": contract,
            "threshold": stages["calibrate"], "opening": opening, "statement": statement_ref,
            "worlds": worlds, "predictions": predictions, "stages": stages,
            "source": ir.ZeroFPSourceEvidence((w["id"],), arm, stratum, opening, statement_ref),
            "support": len(selected)}


def zero_fp_read(fixture, **overrides):
    arguments = {
        "role": "confirmation", "threshold_seal": fixture["threshold"],
        "inference_contract": fixture["contract"], "input_root": fixture["root"],
        "source_evidence": fixture["source"],
    }
    fp = overrides.pop("fp_count", 0)
    support = overrides.pop("nonmember_support", fixture["support"])
    alpha = overrides.pop("alpha", 0.05)
    arguments.update(overrides)
    before = tree_bytes(fixture["root"])
    contract_before = arguments["inference_contract"].as_dict()
    try:
        return ir.zero_fp_confirmation_summary(fp, support, alpha, **arguments)
    finally:
        assert tree_bytes(fixture["root"]) == before
        assert arguments["inference_contract"].as_dict() == contract_before


def test_zero_fp_four_statuses_and_actual_n100_confirmation(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original")
    eligible = zero_fp_read(fixture)
    assert eligible["status"] == "eligible_confirmation"
    assert eligible["upper"] == pytest.approx(0.029513049607039935, rel=1e-15)
    assert eligible["arithmetic_reference_upper"] is None
    assert eligible["claim_status"] == "conditional_upper_bound"
    assert eligible["unmet_assumptions"] == []
    assert eligible["evidence"]["unique_records"] == eligible["evidence"]["unique_persons"] == 100
    assert eligible["evidence"]["sampling_provenance_authenticated"] is False
    no_support = zero_fp_read(fixture, nonmember_support=0, input_root=None, source_evidence=None)
    assert no_support["status"] == "no_nonmember_support"
    assert no_support["upper"] is no_support["arithmetic_reference_upper"] is None
    calibration = zero_fp_read(fixture, role="calibration", input_root=None, source_evidence=None)
    assert calibration["status"] == "reference_only_calibration"
    assert "calibration_role_not_independent_confirmation" in calibration["unmet_assumptions"]
    assert calibration["upper"] is None
    assert calibration["arithmetic_reference_upper"] == eligible["upper"]
    unverified = zero_fp_read(fixture, input_root=None, source_evidence=None)
    assert unverified["status"] == "assumptions_unverified"
    assert unverified["upper"] is None and unverified["claim_status"] == "not_established"
    assert unverified["arithmetic_reference_upper"] == eligible["upper"]


@pytest.mark.parametrize("arm", ["single_world", "multi_world", "learned_selector"])
def test_zero_fp_nondirect_requires_actual_selected_attack_condition(tmp_path, arm):
    fixture = zero_fp_fixture(tmp_path / "original", arm=arm)
    assert zero_fp_read(fixture)["status"] == "eligible_confirmation"


def test_zero_fp_rare_has_own_actual_mask_denominator_and_alpha(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "rare", rare=True, stratum="rare_nonmember")
    result = zero_fp_read(fixture, alpha=0.125)
    assert result["status"] == "eligible_confirmation" and result["nonmember_support"] == 20
    assert result["upper"] == pytest.approx(1 - 0.125 ** (1 / 20))
    assert result["stratum"] == "rare_nonmember" and result["alpha"] == 0.125
    with pytest.raises(ValueError):
        zero_fp_read(fixture, nonmember_support=100)
    empty = zero_fp_fixture(tmp_path / "empty", stratum="rare_nonmember")
    result = zero_fp_read(empty)
    assert result["status"] == "no_nonmember_support" and result["upper"] is None


def test_zero_fp_all_ties_zero_tp_does_not_establish_discrimination(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original", all_ties=True)
    metrics = a.read_json(fixture["root"] / "report.json")["metrics"]
    assert all(r["member_positives"] == r["nonmember_positives"] == 0 for r in metrics)
    result = zero_fp_read(fixture)
    assert result["status"] == "eligible_confirmation"
    assert result["discrimination_superiority_established"] is False


def test_zero_fp_repeated_records_per_person_do_not_increase_trial_denominator(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original", support=20, person_repeat=5)
    result = zero_fp_read(fixture)
    assert result["status"] == "assumptions_unverified" and result["upper"] is None
    assert result["evidence"]["unique_records"] == 20
    assert result["evidence"]["unique_persons"] == 4
    assert "selected_person_trials_not_unique" in result["unmet_assumptions"]


@pytest.mark.parametrize("fp,support", [(-1, 100), (0, -1), (True, 100), (0, True),
                                      (1, 100), (1, 0), (101, 100), (0, 100.0)])
def test_zero_fp_malformed_or_positive_counts_rejected(tmp_path, fp, support):
    fixture = zero_fp_fixture(tmp_path / "original", support=2)
    with pytest.raises(ValueError):
        zero_fp_read(fixture, fp_count=fp, nonmember_support=support)


@pytest.mark.parametrize("contradiction", [
    "actual_fp", "calibration_inputs", "calibration_policy", "opening", "report_count",
    "report_threshold", "statement",
])
def test_zero_fp_resealed_semantic_contradictions_rejected(tmp_path, contradiction):
    fixture = zero_fp_fixture(tmp_path / "original", contradiction=contradiction)
    with pytest.raises(ValueError):
        zero_fp_read(fixture)


@pytest.mark.parametrize("artifact", ["predict-seal.json", "worlds/4/truth.json",
                                      "tasks/predict-4/artifact.json", "calibrate-seal.json",
                                      "confirmation-opening.json", "report.json",
                                      "zero-fp-independence.json"])
def test_zero_fp_actual_source_bytes_tamper_rejected(tmp_path, artifact):
    fixture = zero_fp_fixture(tmp_path / "original")
    path = fixture["root"] / artifact
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        zero_fp_read(fixture)


@pytest.mark.parametrize("missing,reason", [
    ("root", "artifact_input_root_missing"),
    ("source", "selected_nonmember_source_evidence_missing"),
    ("threshold", "threshold_seal_missing"),
    ("opening", "confirmation_opening_missing"),
    ("statement", "iid_common_probability_statement_missing"),
    ("reference", "iid_statement_contract_reference_unverified"),
])
def test_zero_fp_missing_evidence_remains_arithmetic_reference(tmp_path, missing, reason):
    fixture = zero_fp_fixture(tmp_path / "original")
    overrides = {}
    if missing == "root":
        overrides["input_root"] = None
    elif missing == "source":
        overrides["source_evidence"] = None
    elif missing == "threshold":
        overrides["threshold_seal"] = None
    elif missing in {"opening", "statement"}:
        s = fixture["source"]
        overrides["source_evidence"] = ir.ZeroFPSourceEvidence(
            s.world_ids, s.arm, s.stratum, None if missing == "opening" else s.opening,
            None if missing == "statement" else s.independence_statement,
        )
    else:
        value = fixture["contract"].as_dict()
        value["independence_evidence"]["references"] = [
            {"locator": "different-statement.json", "sha256": "a" * 64}]
        overrides["inference_contract"] = ic.InferenceContract.from_dict(value)
    result = zero_fp_read(fixture, **overrides)
    assert result["status"] == "assumptions_unverified" and result["upper"] is None
    assert result["arithmetic_reference_upper"] is not None
    assert reason in result["unmet_assumptions"]


def test_zero_fp_supplied_bad_selector_and_seal_shape_rejected_without_root(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original", support=2)
    with pytest.raises(ValueError):
        zero_fp_read(fixture, input_root=None, source_evidence={"arm": "direct"})
    malformed = ir.ZeroFPSourceEvidence(("zero-world-4",), "direct", independence_statement={})
    with pytest.raises(ValueError):
        zero_fp_read(fixture, input_root=None, source_evidence=malformed)
    with pytest.raises(ValueError):
        zero_fp_read(fixture, input_root=None, threshold_seal={})


def test_zero_fp_matching_artifact_hash_does_not_replace_actual_condition_identity(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original")
    value = fixture["contract"].as_dict()
    nodes = {a.fingerprint(node["key"]): node for node in value["nodes"]}
    original_conditions = value["conditional_on"]
    impostors = []
    for index, condition in enumerate(original_conditions):
        kind = "population" if condition["kind"] == "fit" else "query"
        node = copy.deepcopy(next(node for node in value["nodes"] if node["key"]["kind"] == kind))
        node["key"] = {"kind": kind, "namespace": "zero-fp-impostors", "id": str(index)}
        node["definition_sha256"] = nodes[a.fingerprint(condition)]["definition_sha256"]
        value["nodes"].append(node)
        impostors.append(node["key"])
    value["conditional_on"] = impostors
    statement = a.read_json(fixture["root"] / fixture["statement"]["path"])
    statement["conditional_on_sha256"] = a.fingerprint(impostors)
    statement_ref = save(fixture["root"], "zero-fp-independence-impostor.json", statement)
    value["independence_evidence"]["references"] = [
        {"locator": statement_ref["path"], "sha256": statement_ref["sha256"]}]
    contract = ic.InferenceContract.from_dict(value)
    source = fixture["source"]
    evidence = ir.ZeroFPSourceEvidence(
        source.world_ids, source.arm, source.stratum, source.opening, statement_ref)
    result = zero_fp_read(fixture, inference_contract=contract, source_evidence=evidence)
    assert result["status"] == "assumptions_unverified" and result["upper"] is None
    assert "selected_fixed_fit_release_conditions_unverified" in result["unmet_assumptions"]


def test_zero_fp_10000_observations_of_100_people_stays_unverified_reference(tmp_path):
    fixture = zero_fp_fixture(tmp_path / "original")
    value = fixture["contract"].as_dict()
    selected = [row for row in value["observations"] if row["world_id"] == "zero-world-4"][:100]
    # This rootless contract explicitly declares only selected nonmember sources.
    # It does not claim canonical alignment to the original complete world.
    source_records = [row["units"]["record"][0] for row in selected]
    roster = a.fingerprint(source_records)
    value["source_rosters"] = {roster: source_records}
    observations = []
    for index, source in enumerate(selected):
        for occurrence in range(100):
            row = copy.deepcopy(source)
            row["id"] = f"repeated:{index}:{occurrence}"
            row["source_roster"] = roster
            observations.append(row)
    value["observations"] = observations
    contract = ic.InferenceContract.from_dict(value)
    result = zero_fp_read(
        fixture, nonmember_support=10000, inference_contract=contract,
        input_root=None, source_evidence=None,
    )
    assert result["status"] == "assumptions_unverified" and result["upper"] is None
    assert result["nominal_n"] == 10000 and result["claim_status"] == "not_established"
    counts = result["contract_observed_identity_counts"]
    assert counts["record"] == counts["person"] == 100
    assert result["arithmetic_reference_upper"] > 0


_B06_REPORT_CASES = ["unregistered100", "registered", "mixed", "missing", "semantic_duplicate",
                     "values_preserved", "base_reference", "post_opening_same_batch"]
_B06_REPORT_INVALID = ["same_id_direction", "duplicate_id", "nan", "inf", "status_type",
                       "unknown_status", "missing_reason", "bad_base_hash", "half_registry"]


def _b06_rows(k=3):
    from .test_inference_contracts import _b06_value

    return [{"comparison": c, "generator_family": "same-generator-label",
             "values": {"synthetic_estimate": i}, "legacy_assessment":
             "improved" if i % 2 == 0 else "worsened", "status": "observed",
             "reason": None, "next_execution_condition": None, "base_inference": None}
            for i, c in enumerate(_b06_value(k)["comparisons"])]


def _b06_open(root, family_id="family-one", batch="batch-one"):
    from .test_inference_contracts import _b06_value

    value = _b06_value(family_id=family_id, batch=batch)
    evidence = save(root, "opening-evidence.json", {"synthetic_opened_result": True})
    ic.register_comparison_family(root, ic.ComparisonFamily.from_dict(value))
    ic.open_comparison_family(root, family_id, opened_at="2026-01-02T00:00:00+00:00",
                              opening_refs=[evidence])


@pytest.mark.parametrize("case", _B06_REPORT_CASES)
def test_b06_family_report(tmp_path, case):
    rows = _b06_rows(100 if case == "unregistered100" else 3)
    family_id = None
    if case not in ("unregistered100", "semantic_duplicate", "values_preserved"):
        _b06_open(tmp_path)
        family_id = "family-one"
    if case == "post_opening_same_batch":
        _b06_open(tmp_path, family_id="family-two")
        family_id = "family-two"
    elif case == "mixed":
        extra = copy.deepcopy(rows[0])
        extra["comparison"]["comparison_id"] = "exploratory-new"
        rows.append(extra)
    elif case == "missing":
        rows = rows[:1]
    elif case == "semantic_duplicate":
        rows[1]["comparison"] = {**rows[0]["comparison"], "comparison_id": "c1"}
    elif case == "values_preserved":
        rows[1].update(status="failed", values=None, reason="unknown_failure",
                       next_execution_condition="obtain_failure_log")
    elif case == "base_reference":
        rows[0]["base_inference"] = save(tmp_path, "base-inference.json",
                                          {"synthetic_pvalue": .01})
    original = copy.deepcopy(rows)
    result = ir.comparison_family_summary(
        rows, registry_root=tmp_path if family_id else None, comparison_family_id=family_id
    )
    assert rows == original
    assert result["simultaneous"] is False and result["claim_status"] == "not_established"
    assert result["provided_comparisons"] == len(rows)
    for row, reported in zip(rows, result["results"]):
        assert reported["values"] == row["values"]
        assert reported["pointwise_legacy"] == row["legacy_assessment"]
        assert reported["reason"] == row["reason"]
        assert reported["next_execution_condition"] == row["next_execution_condition"]
    if case == "registered":
        assert all(r["comparison_role"] == "confirmatory_registered" for r in result["results"])
    if case in ("unregistered100", "post_opening_same_batch"):
        assert all(r["comparison_role"] == "exploratory" for r in result["results"])
    if case == "mixed":
        assert result["results"][-1]["comparison_role"] == "exploratory"
    if case == "missing":
        assert len(result["results"]) == 3
        assert result["results"][-1]["status"] == "unknown"
    if case == "semantic_duplicate":
        assert result["duplicate_warnings"][0]["comparison_ids"] == ["c0", "c1"]
    if case == "base_reference":
        assert result["results"][0]["base_inference_state"] == (
            "reference_verified_validity_unassessed"
        )
    a.json_bytes(result)
    registered = ir.register_comparison_analysis(tmp_path, "analysis-one", rows,
                                                   comparison_family_id=family_id)
    assert registered == ir.register_comparison_analysis(
        tmp_path, "analysis-one", rows, comparison_family_id=family_id
    )
    assert a.read_json(tmp_path / registered["path"])["results"] == result["results"]
    changed = copy.deepcopy(rows)
    changed[0]["values"] = {"synthetic_estimate": 999}
    with pytest.raises(ValueError):
        ir.register_comparison_analysis(tmp_path, "analysis-one", changed,
                                         comparison_family_id=family_id)
    # A fresh analysis ID preserves both records.
    ir.register_comparison_analysis(tmp_path, "analysis-two", changed,
                                     comparison_family_id=family_id)


@pytest.mark.parametrize("fault", _B06_REPORT_INVALID)
def test_b06_family_report_invalid(tmp_path, fault):
    _b06_open(tmp_path)
    rows = _b06_rows()
    if fault == "same_id_direction":
        rows[0]["comparison"]["direction"] = "less"
    elif fault == "duplicate_id":
        rows.append(copy.deepcopy(rows[0]))
    elif fault in ("nan", "inf"):
        rows[0]["values"] = {"x": float(fault)}
    elif fault == "status_type":
        rows[0]["status"] = []
    elif fault == "unknown_status":
        rows[0]["status"] = "automatic"
    elif fault == "missing_reason":
        rows[0]["status"] = "failed"
    elif fault == "bad_base_hash":
        rows[0]["base_inference"] = {"path": "opening-evidence.json",
                                     "sha256": "0" * 64, "bytes": 0}
    with pytest.raises(ValueError):
        ir.comparison_family_summary(rows, registry_root=None if fault == "half_registry"
                                     else tmp_path, comparison_family_id="family-one")
