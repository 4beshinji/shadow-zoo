"""Literal metadata/lifecycle controls; no research method is executed."""

import copy
import hashlib
import json

import pytest

from shadow_zoo.change_audit import ChangeAuditError, build_review_request
from shadow_zoo.change_protocol import ChangeRecord
from shadow_zoo.hypothesis_workflow import HypothesisSpec
from shadow_zoo.method_audit import MethodAudits

LITERAL_DIGEST_0 = "6d32c67304a814f684c99614a91c36464e760cfc8a80b99612fdda9a196a8349"
LITERAL_DIGEST_1 = "aaa81819a0f47b3724350455bb8b620989b7693473e25b625678c4b71843ba2d"
LITERAL_DIGEST_2 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
LITERAL_DIGEST_3 = "b68378f8be02e3ba9dafaed08e335e00fdb6a327fb7a6d3ed12915e0ec3a61fd"
LITERAL_DIGEST_4 = "b78d7723c3ae0388c32abf448dd8d28b378cdb2896cae16582b042da3ba5ebc7"
LITERAL_DIGEST_5 = "dbb3fdcaef1dcfa88242ac953ff4639235c2add53bede8ce76f600758f8a6efa"
LITERAL_DIGEST_6 = "e13df8c44af5dea1e412403910b99cc5a48f2ccbf68a66b3374d6ab9cef9fc65"

SOURCE_FILES = {
    "mechanism.py": b"VALUE = 1\n",
    "backend.py": b'BACKEND = "fixture"\n',
    "collector.py": b'COLLECTOR = "fixture"\n',
    "environment.json": b'{"runtime":"fixture-metadata-only"}\n',
    "checkpoint.bin": b"fixture checkpoint bytes, not a trained estimator\n",
}
REFERENCES = {
    "mechanism.py": {
        "path": "mechanism.py",
        "sha256": LITERAL_DIGEST_6,
        "bytes": 10,
    },
    "backend.py": {
        "path": "backend.py",
        "sha256": LITERAL_DIGEST_5,
        "bytes": 20,
    },
    "collector.py": {
        "path": "collector.py",
        "sha256": LITERAL_DIGEST_4,
        "bytes": 22,
    },
    "environment.json": {
        "path": "environment.json",
        "sha256": LITERAL_DIGEST_0,
        "bytes": 36,
    },
    "checkpoint.bin": {
        "path": "checkpoint.bin",
        "sha256": LITERAL_DIGEST_1,
        "bytes": 50,
    },
}
HYPOTHESIS = {
    "schema_version": "shadow-zoo-hypothesis-workflow-v1",
    "hypothesis_id": "audit-h1",
    "parent_hypothesis_ids": [],
    "game": {"id": "MIA", "definition": "synthetic metadata comparison, no experiment"},
    "estimand": {"id": "paired-MIA", "definition": "declared difference"},
    "baseline": {
        "id": "parent",
        "reference_sha256": LITERAL_DIGEST_2,
    },
    "visible_inputs": [
        {
            "role": "release",
            "contract_sha256": LITERAL_DIGEST_2,
        }
    ],
    "roles": {
        "fit": {
            "definition": "fit",
            "contract_sha256": LITERAL_DIGEST_2,
        },
        "selection": {
            "definition": "selection",
            "contract_sha256": LITERAL_DIGEST_2,
        },
        "calibration": {
            "definition": "calibration",
            "contract_sha256": LITERAL_DIGEST_2,
        },
        "confirmation": {
            "definition": "confirmation",
            "contract_sha256": LITERAL_DIGEST_2,
        },
    },
    "falsifier": "No improvement under the declared confirmation contract.",
}
BASE_CHANGE = {
    "schema_version": "shadow-zoo-change-v1",
    "change_id": "audit-change",
    "hypothesis_ref": {
        "hypothesis_id": "audit-h1",
        "spec_sha256": LITERAL_DIGEST_3,
    },
    "parent": {
        "arm_id": "parent",
        "components": {
            "attack": {
                "method_id": "fixture-attack",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
            "generator": {
                "method_id": "fixture-generator",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
            "defense": {
                "method_id": "fixture-defense",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
        },
        "game": {
            "task": "MIA",
            "unit": "row",
            "estimand": "membership_inference",
            "definition": "fixture metadata game",
        },
        "visible_inputs": {
            "release": LITERAL_DIGEST_2,
            "background": LITERAL_DIGEST_2,
            "query": LITERAL_DIGEST_2,
        },
        "calibration_contract": {
            "id": "fixture-calibration",
            "source_sha256": LITERAL_DIGEST_2,
            "settings": {},
            "input_contract_sha256": LITERAL_DIGEST_2,
        },
        "artifacts": {
            "member": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "background": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "query": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "release": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
        },
        "seeds": {"split": 7, "processing": {"attack": 9, "generator": 9, "defense": 9}},
        "rng_mapping": {
            "attack": {
                "algorithm": "PCG64",
                "stream_id": "attack/fixture",
                "seed": 9,
                "correspondence_key": "attack/fixture",
            },
            "generator": {
                "algorithm": "PCG64",
                "stream_id": "generator/fixture",
                "seed": 9,
                "correspondence_key": "generator/fixture",
            },
            "defense": {
                "algorithm": "PCG64",
                "stream_id": "defense/fixture",
                "seed": 9,
                "correspondence_key": "defense/fixture",
            },
        },
    },
    "child": {
        "arm_id": "child",
        "components": {
            "attack": {
                "method_id": "fixture-attack",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
            "generator": {
                "method_id": "fixture-generator",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
            "defense": {
                "method_id": "fixture-defense",
                "source_sha256": LITERAL_DIGEST_6,
                "dependency_sha256": LITERAL_DIGEST_0,
                "settings": {"revision": "parent", "columns": ["x"], "NA": "reject"},
                "interface": {
                    "input_contract_sha256": LITERAL_DIGEST_2,
                    "prediction_scale": "native-score",
                    "ties": "half credit",
                    "fallback": "error",
                    "fit_roles": ["fit"],
                    "predict_roles": ["query"],
                },
            },
        },
        "game": {
            "task": "MIA",
            "unit": "row",
            "estimand": "membership_inference",
            "definition": "fixture metadata game",
        },
        "visible_inputs": {
            "release": LITERAL_DIGEST_2,
            "background": LITERAL_DIGEST_2,
            "query": LITERAL_DIGEST_2,
        },
        "calibration_contract": {
            "id": "fixture-calibration",
            "source_sha256": LITERAL_DIGEST_2,
            "settings": {},
            "input_contract_sha256": LITERAL_DIGEST_2,
        },
        "artifacts": {
            "member": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "background": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "query": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
            "release": {
                "sha256": LITERAL_DIGEST_2,
                "order_sha256": LITERAL_DIGEST_2,
                "rows": 2,
            },
        },
        "seeds": {"split": 7, "processing": {"attack": 9, "generator": 9, "defense": 9}},
        "rng_mapping": {
            "attack": {
                "algorithm": "PCG64",
                "stream_id": "attack/fixture",
                "seed": 9,
                "correspondence_key": "attack/fixture",
            },
            "generator": {
                "algorithm": "PCG64",
                "stream_id": "generator/fixture",
                "seed": 9,
                "correspondence_key": "generator/fixture",
            },
            "defense": {
                "algorithm": "PCG64",
                "stream_id": "defense/fixture",
                "seed": 9,
                "correspondence_key": "defense/fixture",
            },
        },
    },
    "changed_sides": ["attack"],
    "changes": [
        {
            "kind": "feature",
            "symbols": ["fixture.calculate"],
            "expected_action": "Review declared changes.",
            "details": {
                "before": ["x"],
                "after": ["x", "y"],
                "NA": "reject",
                "fit_statistics_role": "fit",
            },
        }
    ],
    "expected_action": "Create a pending source comparison request.",
    "baseline_reason": "Explicit synthetic parent baseline.",
    "comparison": {"kind": "single", "ablation": None},
    "metrics": {
        "privacy": [
            {
                "semantic_id": "auroc",
                "game": {
                    "task": "MIA",
                    "unit": "row",
                    "estimand": "membership_inference",
                    "definition": "fixture metadata game",
                },
                "target": "membership",
                "role": "confirmation",
                "unit": "row",
                "weighting": "equal pair",
                "scale": "native-score",
                "formula": "P(pos>neg)+.5P(pos=neg)",
                "direction": "higher_is_better",
            }
        ],
        "utility": [],
    },
}
ORIGINAL_SPEC = {
    "reference_id": "fixture-spec",
    "kind": "original_spec",
    "locator": "fixture:original-spec",
    "sha256": LITERAL_DIGEST_2,
    "acquisition_status": "acquired",
    "artifact_integrity": {
        "status": "verified",
        "evidence_ref": "fixture:declaration-only",
        "reason": "Synthetic metadata shape, not independently verified primary bytes.",
    },
    "spec_id": "fixture-spec",
    "revision": "1",
    "sections": ["contract"],
    "symbols": ["calculate"],
}
FIRST_IMPLEMENTATION = {
    "reference_id": "fixture-implementation",
    "kind": "original_implementation",
    "locator": "fixture:first-code",
    "sha256": LITERAL_DIGEST_6,
    "acquisition_status": "acquired",
    "artifact_integrity": {
        "status": "verified",
        "evidence_ref": "fixture:declaration-only",
        "reason": "Synthetic metadata shape, not authentication.",
    },
    "commit": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "path": "mechanism.py",
    "symbol": "VALUE",
}
PAPER = {
    "reference_id": "fixture-paper",
    "kind": "paper",
    "locator": "fixture:paper",
    "sha256": LITERAL_DIGEST_2,
    "acquisition_status": "acquired",
    "artifact_integrity": {
        "status": "verified",
        "evidence_ref": "fixture:declaration-only",
        "reason": "Synthetic metadata shape; no real paper acquired.",
    },
    "version": "fixture-v1",
    "sections": ["section-1"],
    "equations": [],
    "equations_reason": "No numerical paper claim in this metadata fixture.",
}


def input_values(kind="feature", side="attack"):
    """Native declarations; all variants are captured in pre-execution settings."""
    change = copy.deepcopy(BASE_CHANGE)
    change["changed_sides"] = [side]
    change["changes"][0]["kind"] = kind
    change["changes"][0]["details"] = {
        "feature": {"column_roles": {"x": "query"}, "NA": "reject", "fit_statistics": "fit"},
        "objective": {"formula": "fixed literal loss", "label_role": "fit", "weights": "equal"},
        "algorithm": {"original_spec": "fixture-spec", "implementation": "mechanism.py:VALUE"},
        "composition": {
            "components": ["fixture-a", "fixture-b"],
            "checkpoint": "not trained",
            "router": "fixed",
            "selection_history": "fixture:selection",
        },
    }[kind]
    change["child"]["components"][side]["settings"]["revision"] = "child"
    settings = []
    for arm in ("parent", "child"):
        for role in ("attack", "generator", "defense"):
            component = change[arm]["components"][role]
            settings.append(
                {
                    "setting_id": arm + ":" + role,
                    "arm": arm,
                    "side": role,
                    "contract": {
                        "method": component["method_id"],
                        "parameters": copy.deepcopy(component["settings"]),
                        "interface": copy.deepcopy(component["interface"]),
                    },
                    "source_path": "mechanism.py",
                    "runtime_sources": [
                        copy.deepcopy(REFERENCES[n])
                        for n in ("mechanism.py", "backend.py", "collector.py")
                    ],
                    "implementation_symbols": [{"path": "mechanism.py", "symbol": "VALUE"}],
                    "environment": copy.deepcopy(REFERENCES["environment.json"]),
                    "backend": {
                        "services": {"fixture-service": {"version": "1", "ABI": "data-only"}},
                        "helper_paths": ["backend.py"],
                        "collector_paths": ["collector.py"],
                    },
                    "claim_scope": "project_original",
                    "primary_references": copy.deepcopy([ORIGINAL_SPEC, FIRST_IMPLEMENTATION]),
                    "origin_gaps": {},
                    "trained_artifacts": [],
                    "dynamic": {
                        "required": True,
                        "reason": "Lifecycle comparison remains pending.",
                    },
                }
            )
    return change, settings


def prepare(tmp_path, kind="feature", side="attack"):
    for name, content in SOURCE_FILES.items():
        (tmp_path / name).write_bytes(content)
    change, settings = input_values(kind, side)
    hypothesis = HypothesisSpec(copy.deepcopy(HYPOTHESIS))
    return ChangeRecord(change, hypothesis=hypothesis), settings


def request(change, settings, root):
    return build_review_request(
        change, settings, root=root, request_id="fixture-request", requested_on="2026-10-19"
    )


def snapshot(root):
    return {
        str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in root.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


@pytest.mark.parametrize("kind", ["feature", "objective", "algorithm", "composition"])
@pytest.mark.parametrize("side", ["attack", "generator", "defense"])
def test_each_change_kind_binds_every_concrete_setting(tmp_path, kind, side):
    change, settings = prepare(tmp_path, kind, side)
    before = snapshot(tmp_path)
    value = request(change, settings, tmp_path)
    data = value.as_dict()
    expected = {
        "feature": ["column_roles", "NA_policy", "fit_statistics_sources"],
        "objective": ["objective_formula", "label_roles", "weights"],
        "algorithm": ["primary_origin", "original_implementation", "algorithm_formula"],
        "composition": ["components", "checkpoints", "router", "selection_history"],
    }
    assert data["checklists"] == {kind: expected[kind]}
    assert len(data["settings"]) == 6
    assert {row["setting_id"] for row in data["settings"]} == {
        arm + ":" + role
        for arm in ("parent", "child")
        for role in ("attack", "generator", "defense")
    }
    for original, bound in zip(settings, data["settings"], strict=True):
        literal = json.dumps(original["contract"], sort_keys=True, allow_nan=False).encode()
        assert bound["contract_sha256"] == hashlib.sha256(literal).hexdigest()
        assert bound["contract"] == original["contract"]
        assert len(bound["runtime_sources"]) == 3
        assert bound["dependencies"] == []
        assert bound["reference_bytes_verified"] is False
        assert all(
            row["producer_material_availability"] == "unknown"
            and row["reference_bytes_verified"] is False
            for row in bound["primary_material"]
        )
    assert "backend_collector" in data["common_comparisons"]
    assert "environment_record" in data["common_comparisons"]
    assert data["status"] == "review_pending"
    assert data["method_execution_approved"] is False
    value.require_current(change, settings, root=tmp_path)
    assert request(change, settings, tmp_path).sha256 == value.sha256
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "scope", ["project_original", "paper_pipeline_reproduction", "estimator_adaptation"]
)
@pytest.mark.parametrize("missing", ["primary", "implementation", "both"])
def test_missing_origins_have_actual_reason_and_next_condition(tmp_path, scope, missing):
    change, settings = prepare(tmp_path)
    first_kind = "original_spec" if scope == "project_original" else "paper"
    for setting in settings:
        setting["claim_scope"] = scope
        setting["primary_references"] = copy.deepcopy(
            [ORIGINAL_SPEC if scope == "project_original" else PAPER, FIRST_IMPLEMENTATION]
        )
        absent = (
            {first_kind}
            if missing == "primary"
            else {"original_implementation"}
            if missing == "implementation"
            else {first_kind, "original_implementation"}
        )
        setting["primary_references"] = [
            ref for ref in setting["primary_references"] if ref["kind"] not in absent
        ]
        setting["origin_gaps"] = {
            kind: {
                "reason": "Owner has not supplied this primary artifact.",
                "next_execution_condition": "Acquire the exact revision and compare it.",
            }
            for kind in absent
        }
    data = request(change, settings, tmp_path).as_dict()
    for bound in data["settings"]:
        assert {row["dependency"] for row in bound["dependencies"]} == absent
        assert all(row["status"] == "dependency_missing" for row in bound["dependencies"])
        assert all(
            row["reason"] == "Owner has not supplied this primary artifact."
            for row in bound["dependencies"]
        )
    assert data["status"] == "review_pending"


@pytest.mark.parametrize("required", [True, False])
def test_v2_draft_never_issues_admission_or_dynamic_success(tmp_path, required):
    change, settings = prepare(tmp_path)
    for setting in settings:
        setting["dynamic"]["required"] = required
        if not required:
            setting["dynamic"]["reason"] = (
                "Metadata shape only; no numerical dynamic question declared."
            )
    data = request(change, settings, tmp_path).as_dict()
    for review in data["audit_document"]["reviews"].values():
        assert review["verdict"] == "unverified"
        assert review["comparison_status"] == "unverified"
        assert {item["status"] for item in review["semantics"].values()} == {"unverified"}
        assert review["dynamic"]["status"] == ("unverified" if required else "not_required")
    contracts = {setting["setting_id"]: setting["contract"] for setting in settings}
    with pytest.raises(ValueError, match="not admitted"):
        MethodAudits(data["audit_document"], tmp_path).require(contracts, required_schema="v2")


@pytest.mark.parametrize(
    "axis",
    [
        "label_role",
        "component",
        "parameters",
        "backend_service",
        "source_roster",
        "display_label",
        "seed",
    ],
)
def test_old_request_cannot_be_reused_after_context_or_setting_drift(tmp_path, axis):
    change, settings = prepare(tmp_path)
    value = request(change, settings, tmp_path)
    raw = change.as_dict()
    if axis == "label_role":
        raw["metrics"]["privacy"][0]["role"] = "fit"
    elif axis == "component":
        raw["child"]["components"]["attack"]["method_id"] = "fixture-replacement"
        settings[3]["contract"]["method"] = "fixture-replacement"
    elif axis == "parameters":
        settings[0]["contract"]["parameters"]["new"] = 2
        raw["parent"]["components"]["attack"]["settings"]["new"] = 2
    elif axis == "backend_service":
        settings[0]["backend"]["services"]["fixture-service"]["version"] = "2"
    elif axis == "source_roster":
        settings[0]["runtime_sources"] = settings[0]["runtime_sources"][:-1]
        settings[0]["backend"]["collector_paths"] = []
    elif axis == "display_label":
        settings[0]["setting_id"] = "renamed-display-label"
    else:
        raw["parent"]["seeds"]["split"] = raw["child"]["seeds"]["split"] = 8
    changed = ChangeRecord(raw, hypothesis=HypothesisSpec(copy.deepcopy(HYPOTHESIS)))
    with pytest.raises(ChangeAuditError, match="binding_drift"):
        value.require_current(changed, settings, root=tmp_path)
    assert value.as_dict()["performance_failure_inferred"] is False
    assert value.as_dict()["new_method_identity_inferred"] is False


@pytest.mark.parametrize("name", ["mechanism.py", "backend.py", "collector.py", "environment.json"])
def test_actual_file_drift_rejects_even_when_old_declarations_are_resent(tmp_path, name):
    change, settings = prepare(tmp_path)
    value = request(change, settings, tmp_path)
    (tmp_path / name).write_bytes(b"changed bytes\n")
    before = snapshot(tmp_path)
    with pytest.raises(ValueError):
        value.require_current(change, settings, root=tmp_path)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("status", ["available", "dependency_missing", "not_applicable"])
def test_trained_artifact_is_preserved_without_substitution(tmp_path, status):
    change, settings = prepare(tmp_path, "composition")
    artifact = {
        "artifact_id": "trained-fixture",
        "status": status,
        "reference": copy.deepcopy(REFERENCES["checkpoint.bin"]) if status == "available" else None,
        "reason": "Exact trained artifact state is declared here.",
        "next_execution_condition": "Use only this artifact after its individual review.",
    }
    settings[0]["trained_artifacts"] = [artifact]
    before = snapshot(tmp_path)
    data = request(change, settings, tmp_path).as_dict()
    assert data["settings"][0]["trained_artifacts"] == [artifact]
    assert len(data["settings"][0]["dependencies"]) == int(status == "dependency_missing")
    assert data["status"] == "review_pending"
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("target", ["settings", "change_projection", "request_projection"])
def test_caller_mutation_does_not_change_captured_request(tmp_path, target):
    change, settings = prepare(tmp_path)
    value = request(change, settings, tmp_path)
    digest = value.sha256
    if target == "settings":
        settings[0]["contract"]["parameters"].clear()
    elif target == "change_projection":
        change.as_dict()["child"]["components"].clear()
    else:
        value.as_dict()["audit_document"]["reviews"].clear()
    assert value.sha256 == digest
    assert len(value.as_dict()["audit_document"]["reviews"]) == 6


@pytest.mark.parametrize(
    "axis",
    [
        "missing_setting",
        "duplicate_setting",
        "missing_origin_reason",
        "bad_commit",
        "dynamic_bool",
        "nan",
        "cycle",
        "object",
        "path_escape",
        "missing_backend_path",
        "symlink",
        "extra_field",
    ],
)
def test_malformed_or_unavailable_metadata_stops_before_request(tmp_path, axis):
    change, settings = prepare(tmp_path)
    if axis == "missing_setting":
        settings.pop()
    elif axis == "duplicate_setting":
        settings.append(copy.deepcopy(settings[0]))
    elif axis == "missing_origin_reason":
        settings[0]["primary_references"] = []
    elif axis == "bad_commit":
        settings[0]["primary_references"][1]["commit"] = "unknown"
    elif axis == "dynamic_bool":
        settings[0]["dynamic"]["required"] = 1
    elif axis == "nan":
        settings[0]["contract"]["x"] = float("nan")
    elif axis == "cycle":
        settings[0]["contract"]["x"] = settings
    elif axis == "object":
        settings[0]["contract"]["x"] = object()
    elif axis == "path_escape":
        settings[0]["runtime_sources"][0]["path"] = "../mechanism.py"
    elif axis == "missing_backend_path":
        settings[0]["backend"]["helper_paths"] = ["unlisted.py"]
    elif axis == "symlink":
        (tmp_path / "alias.py").symlink_to(tmp_path / "backend.py")
        settings[0]["runtime_sources"][1]["path"] = "alias.py"
        settings[0]["backend"]["helper_paths"] = ["alias.py"]
    else:
        settings[0]["accepted"] = True
    before = snapshot(tmp_path)
    with pytest.raises(ValueError):
        request(change, settings, tmp_path)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("field", ["method", "parameters", "interface"])
def test_unrelated_method_setting_or_label_interface_cannot_be_bound(tmp_path, field):
    change, settings = prepare(tmp_path)
    if field == "method":
        settings[0]["contract"][field] = "other-method"
    elif field == "parameters":
        settings[0]["contract"][field] = {"other": "setting"}
    else:
        settings[0]["contract"][field]["fit_roles"] = ["confirmation"]
    before = snapshot(tmp_path)
    with pytest.raises(ChangeAuditError, match="component_contract_binding_differs"):
        request(change, settings, tmp_path)
    assert snapshot(tmp_path) == before


def test_available_checkpoint_is_reverified_on_later_use(tmp_path):
    change, settings = prepare(tmp_path)
    settings[0]["trained_artifacts"] = [
        {
            "artifact_id": "trained-fixture",
            "status": "available",
            "reference": copy.deepcopy(REFERENCES["checkpoint.bin"]),
            "reason": "Exact fixture checkpoint bytes are present, not a fitted model claim.",
            "next_execution_condition": "Compare this checkpoint in its declared method review.",
        }
    ]
    value = request(change, settings, tmp_path)
    (tmp_path / "checkpoint.bin").write_bytes(b"changed checkpoint")
    before = snapshot(tmp_path)
    with pytest.raises(ValueError):
        value.require_current(change, settings, root=tmp_path)
    assert snapshot(tmp_path) == before


def test_extra_explicit_alias_remains_bound_without_new_mechanism_claim(tmp_path):
    change, settings = prepare(tmp_path)
    setting = copy.deepcopy(settings[0])
    setting["setting_id"] = "parent:attack:display-alias"
    settings.append(setting)
    data = request(change, settings, tmp_path).as_dict()
    assert len(data["settings"]) == 7
    assert data["settings"][0]["contract_sha256"] == data["settings"][-1]["contract_sha256"]
    assert data["new_method_identity_inferred"] is False
