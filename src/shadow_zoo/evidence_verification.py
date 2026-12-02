"""Read-only external-expectation evidence snapshots (Zoo-original T01-W02).

verify_evidence(root, expected_seals, json_paths=()) accepts an explicit nonempty
stage-name -> {path, sha256, bytes} mapping. It never obtains expectations from
local anchors. Only declared/known metadata is parsed; truth leaves are opaque.
Private snapshot accessors expose captured evidence to authorized readers; the
public summary contains scope/counts and no artifact contents or private paths.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .artifacts import (
    ArtifactReadError,
    checked_reference,
    parse_checked_json,
    verified_bytes_once,
)

VERSION = "shadow-zoo-verified-evidence-v1"
EXPECTED_VERSION = "shadow-zoo-expected-evidence-v1"


class EvidenceVerificationError(ValueError):
    """Stable diagnostics without caller paths, metadata or secret values."""

    def __init__(self, code: str, *, changing: bool = False):
        self.code = code
        self.details = {"status": "changing" if changing else "invalid", "code": code}
        super().__init__(code)


def _fail(code, *, changing=False):
    raise EvidenceVerificationError(code, changing=changing)


def _truth_path(path):
    return bool(re.search(r"(^|[/_.-])(truth|targets|labels)([/_.-]|$)", path.lower()))


# Closed filename/role profiles follow these actual native writer bytes. They
# establish parsing roles, not writer identity, permission or scientific fidelity.
WRITER_SOURCE_SHA256 = {
    "runner.py": "fbb9370a5e50cc3ded0e1a7b31b567c6e60b3298f5be9a14ee37f8f557c73c9d",
    "attribute_evaluation.py": "5847f2187e7014c0fa4ffdfcc74bc38430518bb2379f2daf2779e0ef97214bad",
    "generalization.py": "60111f703eb4bb0127f6ad94e031a1670012f2b3c0357896b3717135ba6e7cc9",
    "bayesian_search.py": "a3907b18906746fdca3543c346bad0ecfb54e016c17ebeb5aa31f6f1037135d4",
    "cross_evaluation.py": "862b2ad1bbbef59437e28ce1a320f28d810ab4d2a6be7766c01f923e9c5fbd9e",
}
_ROOT_METADATA = {
    "plan.lock.json",
    "search.lock.json",
    "campaign.lock.json",
    "prepared.json",
    "selection.json",
    "selections.json",
    "confirmation-predictions.json",
    "report.json",
    "generate-seal.json",
    "predict-seal.json",
    "calibration-seal.json",
    "generator_fit-seal.json",
    "sample-seal.json",
    "features-seal.json",
    "attack_fit-seal.json",
    "calibrate-seal.json",
    "confirmation-opening.json",
}
_METADATA_ROLES = {
    "plan",
    "prediction_seal",
    "calibration_seal",
    "selection",
    "search",
    "prepared",
    "selections",
    "confirmation_predictions",
    "receipts",
    "plans",
    "reports",
    "predictions",
    "proposal",
    "previous",
}
_OPAQUE_ROLES = {
    "snapshots",
    "leaves",
    "input_preparation",
    "release",
    "model",
    "features",
    "metrics",
    "outputs",
    "prediction",
    "calibration",
    "truth",
    "targets",
    "labels",
}
_EVIDENCE_ROLES = {"inputs"}
_CONTAINERS = {
    "records",
    "episodes",
    "worlds",
    "tasks",
    "rows",
    "confirmation",
    "baseline",
    "selected",
    "trials",
    "key",
    "input_preparation",
}


def _contains_reference(value):
    if type(value) is dict:
        return ("path" in value and ("sha256" in value or "bytes" in value)) or any(
            _contains_reference(child) for child in value.values()
        )
    return type(value) is list and any(_contains_reference(child) for child in value)


def _metadata_path(path):
    name = Path(path).name
    return (
        name in _ROOT_METADATA
        or (name == "receipt.json" and "tasks" in Path(path).parts[:-1])
        or re.fullmatch(r"search-\d+\.json", name) is not None
        or (
            "trials" in Path(path).parts[:-1]
            and re.fullmatch(r"\d+-(proposal|observation)\.json", name) is not None
        )
    )


def _role_matches(role, path):
    name = Path(path).name
    exact = {
        "plan": {"plan.lock.json"},
        "plans": {"plan.lock.json"},
        "prediction_seal": {"predict-seal.json"},
        "calibration_seal": {"calibration-seal.json", "calibrate-seal.json"},
        "selection": {"selection.json"},
        "selections": {"selections.json"},
        "prepared": {"prepared.json"},
        "reports": {"report.json"},
        "confirmation_predictions": {"confirmation-predictions.json"},
        "receipts": {"receipt.json"},
        "predictions": {"predict-seal.json"},
    }
    if role in exact:
        return name in exact[role]
    if role == "search":
        return re.fullmatch(r"search-\d+\.json", name) is not None
    if role == "proposal":
        return re.fullmatch(r"\d+-proposal\.json", name) is not None
    return role == "previous" and (
        name == "prepared.json"
        or re.fullmatch(r"\d+-(proposal|observation)\.json", name) is not None
    )


def _rebased_reference(value, scope):
    ref = checked_reference(value)
    return checked_reference({**ref, "path": f"{scope}/{ref['path']}" if scope else ref["path"]})


def _metadata_scope(path, inherited):
    name = Path(path).name
    if (
        _metadata_path(path)
        and name != "receipt.json"
        and not re.fullmatch(r"\d+-(proposal|observation)\.json", name)
    ):
        parent = Path(path).parent.as_posix()
        return "" if parent == "." else parent
    return inherited


def _references(value, *, lock=False, scope="", profile=""):
    """Closed native-writer reference roles; arbitrary labels grant no parse authority."""
    cross = (
        "campaign_sha256" in value
        or ("selections" in value and "tasks" in value)
        or ("confirmation_predictions" in value and "rows" in value)
    )
    if lock:
        value = {key: value[key] for key in ("snapshots", "episodes", "worlds") if key in value}

    def declared_role(key):
        if profile == "confirmation-opening.json" and key in {"prediction", "calibration"}:
            return "prediction_seal" if key == "prediction" else "calibration_seal"
        if key == "predictions" and profile != "confirmation-predictions.json":
            return None
        if key == "inputs" and profile not in {
            "receipt.json",
            "calibrate-seal.json",
            "report.json",
        }:
            return None
        return (
            key
            if key in _METADATA_ROLES or key in _EVIDENCE_ROLES
            else "opaque"
            if key in _OPAQUE_ROLES
            else None
        )

    def input_metadata(path):
        name = Path(path).name
        allowed = (
            {"plan.lock.json"}
            if profile == "receipt.json"
            else {
                "sample-seal.json",
                "attack_fit-seal.json",
                "predict-seal.json",
                "calibrate-seal.json",
            }
        )
        return name in allowed

    def walk(item, current_scope, role=None, task_records=False, keyed_map=False):
        if type(item) is dict:
            if set(item) == {"path", "sha256", "bytes"} or (
                "path" in item and ("sha256" in item or "bytes" in item)
            ):
                ref = _rebased_reference(item, current_scope)
                if role is None:
                    _fail("unsupported_reference_role")
                metadata = role in _METADATA_ROLES or (
                    role == "inputs" and input_metadata(ref["path"])
                )
                opaque = not metadata or _truth_path(ref["path"])
                if role in _METADATA_ROLES and not _role_matches(role, ref["path"]):
                    _fail("contradictory_reference_role")
                if metadata and not _metadata_path(ref["path"]):
                    _fail("unsupported_metadata_profile")
                yield ref, opaque, current_scope, metadata
            else:
                if role in _METADATA_ROLES or role == "inputs":
                    _fail("unsupported_reference_shape")
                if task_records:
                    identity = item.get("id")
                    if type(identity) is not str or "/" in identity or identity in {"", ".", ".."}:
                        _fail("invalid_task_namespace")
                    task_ref = checked_reference(
                        {
                            "path": "tasks/" + identity,
                            "sha256": "0" * 64,
                            "bytes": 0,
                        }
                    )
                    current_scope = (current_scope + "/" if current_scope else "") + task_ref[
                        "path"
                    ]
                for key, child in item.items():
                    child_role = role if role == "opaque" else declared_role(key)
                    if (
                        child_role is None
                        and key not in _CONTAINERS
                        and not keyed_map
                        and _contains_reference(child)
                    ):
                        _fail("unsupported_reference_role")
                    yield from walk(
                        child, current_scope, child_role, keyed_map=key == "confirmation"
                    )
        elif type(item) is list:
            if role in _METADATA_ROLES and role not in {
                "receipts",
                "plans",
                "reports",
                "predictions",
            }:
                _fail("unsupported_reference_shape")
            for child in item:
                yield from walk(child, current_scope, role, task_records, keyed_map)
        elif role in _METADATA_ROLES or role == "inputs":
            _fail("unsupported_reference_shape")

    for key, item in value.items():
        role = declared_role(key)
        if role is None and key not in _CONTAINERS and _contains_reference(item):
            _fail("unsupported_reference_role")
        yield from walk(
            item,
            scope,
            role,
            task_records=cross and key in {"tasks", "rows"},
            keyed_map=key == "confirmation",
        )


@dataclass(frozen=True, init=False)
class VerifiedEvidence:
    """Captured private evidence, with detached JSON and sanitized public summary."""

    _contents: object
    _references: object
    _metadata: frozenset
    _summary: bytes

    def __init__(self, contents, references, metadata, summary):
        object.__setattr__(self, "_contents", MappingProxyType(dict(contents)))
        object.__setattr__(
            self,
            "_references",
            MappingProxyType(
                {path: json.dumps(ref, sort_keys=True).encode() for path, ref in references.items()}
            ),
        )
        object.__setattr__(self, "_metadata", frozenset(metadata))
        object.__setattr__(self, "_summary", json.dumps(summary, sort_keys=True).encode())

    def raw_bytes(self, path: str) -> bytes:
        if path not in self._metadata:
            _fail("opaque_bytes_not_exported")
        return self._contents[path]

    def reference(self, path: str) -> dict:
        if path not in self._references:
            _fail("uncaptured_reference")
        return json.loads(self._references[path])

    def references(self) -> tuple[dict, ...]:
        return tuple(self.reference(path) for path in self._references)

    def json_document(self, path: str):
        if path not in self._metadata:
            _fail("not_declared_metadata")
        return parse_checked_json(self.raw_bytes(path))

    def as_dict(self) -> dict:
        return json.loads(self._summary)


def verify_evidence(
    root: Path, expected_seals: dict[str, dict], *, json_paths: tuple[str, ...] = ()
) -> VerifiedEvidence:
    """Verify declared external seals and their local reference closure, with no writes.

    Explicit json_paths names metadata to parse from captured bytes. Other leaves
    remain opaque even if their filename ends in JSON. Known truth/labels/targets
    paths and truth-role references are never parsed. Expectations attest no
    external holder, creation time, computation correctness or independence.
    """
    try:
        if type(expected_seals) is not dict or not expected_seals:
            _fail("external_expectations_required")
        seals = {}
        for stage, ref in expected_seals.items():
            if type(stage) is not str or re.fullmatch(r"[a-z][a-z0-9_-]*", stage) is None:
                _fail("invalid_stage_name")
            seals[stage] = checked_reference(ref)
            names = {
                "plan": {"plan.lock.json", "search.lock.json", "campaign.lock.json"},
                "predict": {"predict-seal.json", "confirmation-predictions.json"},
                "prediction": {"predict-seal.json", "confirmation-predictions.json"},
                "report": {"report.json"},
            }
            if stage in names and Path(seals[stage]["path"]).name not in names[stage]:
                _fail("contradictory_external_stage")
        if type(json_paths) is not tuple or any(type(p) is not str for p in json_paths):
            _fail("invalid_metadata_paths")
        for path in json_paths:
            checked_reference({"path": path, "sha256": "0" * 64, "bytes": 0})
            if _truth_path(path):
                _fail("truth_is_opaque")
        contents, refs, documents, opaque, scopes = {}, {}, {}, set(), {}
        queue = [(ref, True, False, "") for ref in seals.values()]
        requested = set(json_paths)
        while queue:
            queue.sort(
                key=lambda entry: (
                    0
                    if entry[0]["path"].endswith(".lock.json")
                    else 1
                    if Path(entry[0]["path"]).name == "prepared.json"
                    else 3
                    if Path(entry[0]["path"]).name == "receipt.json"
                    else 2
                )
            )
            ref, force_metadata, is_opaque, inherited_scope = queue.pop(0)
            path = ref["path"]
            is_opaque = is_opaque or _truth_path(path) or path in opaque
            if is_opaque:
                opaque.add(path)
                if force_metadata or path in requested or path in documents:
                    _fail("truth_is_opaque" if _truth_path(path) else "opaque_metadata_request")
            if path in refs and refs[path] != ref:
                _fail("conflicting_reference")
            if path not in contents:
                contents[path] = verified_bytes_once(root, ref)
                refs[path] = ref
            parse = force_metadata
            if parse and not _metadata_path(path):
                _fail("unsupported_metadata_profile")
            if parse and not is_opaque and path not in documents:
                body = parse_checked_json(contents[path])
                if type(body) is not dict:
                    _fail("metadata_object_required")
                if path.endswith(".lock.json"):
                    config = body.get("config")
                    versions = (
                        {"shadow-zoo-bayesian-search-v1"}
                        if Path(path).name == "search.lock.json"
                        else {"shadow-zoo-cross-evaluation-v1"}
                        if Path(path).name == "campaign.lock.json"
                        else {
                            "shadow-zoo-mia-v1",
                            "shadow-zoo-aia-v1",
                            "shadow-zoo-mia-group-v1",
                            "shadow-zoo-aia-group-v1",
                            "shadow-zoo-generalization-v1",
                        }
                    )
                    if type(config) is not dict or config.get("schema_version") not in versions:
                        _fail("unsupported_workflow_version")
                documents[path] = body
                scopes[path] = _metadata_scope(path, inherited_scope)
                discovered = list(
                    _references(
                        body,
                        lock=path.endswith(".lock.json"),
                        scope=scopes[path],
                        profile=Path(path).name,
                    )
                )
                # Classify every sibling alias before parsing any child. Truth
                # declarations cannot turn a metadata parse authority into data.
                for child, child_opaque, _, child_metadata in discovered:
                    if child_opaque or _truth_path(child["path"]):
                        child_path = child["path"]
                        opaque.add(child_path)
                        if (
                            child_metadata
                            or child_path in requested
                            or child_path in documents
                            or any(r["path"] == child_path for r in seals.values())
                        ):
                            _fail(
                                "truth_is_opaque"
                                if _truth_path(child_path)
                                else "opaque_metadata_request"
                            )
                queue.extend(
                    (child, child_metadata, child_opaque, child_scope)
                    for child, child_opaque, child_scope, child_metadata in discovered
                )
        if not requested <= documents.keys():
            _fail("unsupported_metadata_request")
        # Explicit expected plan and any linked plan may not diverge. Hash-only
        # lock bindings in legacy BO/cross metadata are checked as hashes only.
        expected_plan = seals.get("plan")
        if expected_plan is not None:
            for path, body in documents.items():
                if scopes[path] != (
                    ""
                    if Path(expected_plan["path"]).parent.as_posix() == "."
                    else Path(expected_plan["path"]).parent.as_posix()
                ):
                    continue
                if "plan" in body and type(body["plan"]) is dict:
                    if _rebased_reference(body["plan"], scopes[path]) != expected_plan:
                        _fail("plan_reference_mismatch")
                for key in ("search_sha256", "campaign_sha256"):
                    if key in body and body[key] != expected_plan["sha256"]:
                        _fail("plan_reference_mismatch")
        # Recheck captured references at the end; no second parse occurs.
        for ref in refs.values():
            try:
                current = verified_bytes_once(root, ref)
            except ArtifactReadError:
                _fail("reference_changed", changing=True)
            if current != contents[ref["path"]]:
                _fail("reference_changed", changing=True)
        summary = {
            "schema_version": VERSION,
            "status": "sealed_verified",
            "scope": "declared_external_seals_and_local_reference_closure",
            "externally_expected_stages": sorted(seals),
            "verified_files": len(contents),
            "parsed_metadata_files": len(documents),
            "opaque_files": len(opaque),
            "prediction_seal_externally_expected": any(
                stage in {"predict", "prediction", "confirmation-predictions"} for stage in seals
            ),
            "prediction_precommitment_established": False,
            "external_holder_authenticated": False,
            "creator_authenticated": False,
            "creation_time_verified": False,
            "independent_evaluation_established": False,
            "computation_correctness_established": False,
            "external_source_bytes_verified": False,
            "metadata_authority": "closed_native_writer_path_role_profiles",
            "truth_semantic_read_scope": "authoritative_supported_schema_truth_leaves",
            "arbitrary_graph_confidentiality_established": False,
        }
        return VerifiedEvidence(contents, refs, documents, summary)
    except ArtifactReadError as error:
        raise EvidenceVerificationError(error.code) from None
    except (RecursionError, UnicodeError):
        raise EvidenceVerificationError("invalid_evidence_structure") from None


def main(argv: list[str] | None = None) -> None:
    """Optional sanitized CLI; external expected bundle is mandatory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-seals", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        bundle = parse_checked_json(args.expected_seals.read_bytes())
        if (
            type(bundle) is not dict
            or set(bundle) != {"schema_version", "seals", "json_paths"}
            or bundle["schema_version"] != EXPECTED_VERSION
            or type(bundle["json_paths"]) is not list
        ):
            _fail("invalid_expected_bundle")
        result = verify_evidence(args.root, bundle["seals"], json_paths=tuple(bundle["json_paths"]))
        print(json.dumps(result.as_dict(), sort_keys=True))
    except (EvidenceVerificationError, ArtifactReadError) as error:
        print(json.dumps(error.details, sort_keys=True), file=sys.stderr)
        raise SystemExit(2) from None
    except OSError:
        print(
            json.dumps({"status": "invalid", "code": "unreadable_expected_bundle"}), file=sys.stderr
        )
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
