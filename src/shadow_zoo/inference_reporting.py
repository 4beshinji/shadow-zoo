"""Read-only legacy diagnostics in a separately owned inference sidecar.

This evaluator does not execute adapters, resume runs or establish population
inference. Reference closure and evaluator declarations are different evidence.
"""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from . import artifacts as store
from . import inference_contracts as contracts
from .inference_statistics import zero_fp_upper
from .methods.common.binomial_inputs import normalize_count, normalize_probability

VERSION = "shadow-zoo-inference-report-v1"
SPECIFICATION = {
    "version": VERSION,
    "origin": "Zoo-original B01-W02 read-only reporting contract",
    "input": "operator-anchored legacy artifact graph and evaluator InferenceContract",
    "output": "separate immutable private diagnostics and count/hash public projection",
    "inference": "no independent population confirmation or new confidence interval",
    "identity": "source references verified; evaluator identity declarations not authenticated",
}
_SCHEMAS = {
    "generalization": {"shadow-zoo-generalization-v1"},
    "runner": {
        "shadow-zoo-mia-v1",
        "shadow-zoo-aia-v1",
        "shadow-zoo-mia-group-v1",
        "shadow-zoo-aia-group-v1",
    },
    "cross": {"shadow-zoo-cross-evaluation-v1"},
}
_LAYOUT = {
    "generalization": ("plan.lock.json", "plan.lock.json.anchor.json"),
    "runner": ("plan.lock.json", "plan.anchor.json"),
    "cross": ("campaign.lock.json", None),
}
# These are specifications / payloads, not artifact-reference containers. Source
# code references in old locks are package-relative; snapshots are run-relative.
_OPAQUE = {
    "config",
    "dataset",
    "params",
    "parameters",
    "custody",
    "environment",
    "schema",
    "sources",
    "source_contract",
    "adapters",
    "external_sources",
}


def _regular(path: Path) -> Path:
    path = path.absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Input/output paths must not traverse symlinks")
    return path.resolve()


def _references(value: Any) -> list[dict]:
    pending, found = [value], []
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            if {"path", "sha256", "bytes"}.issubset(item):
                contracts._reference(item)
                found.append(item)
            else:
                pending.extend(v for k, v in item.items() if k not in _OPAQUE)
        elif isinstance(item, list):
            pending.extend(item)
    return found


def _control(path: Path) -> bool:
    """Reserved producer metadata names; never deserialize a model or a table."""
    return (
        path.name
        in {
            "plan.lock.json",
            "campaign.lock.json",
            "search.lock.json",
            "receipt.json",
            "prepared.json",
            "selection.json",
            "selections.json",
            "confirmation-predictions.json",
        }
        or path.name.endswith(("-seal.json", "-proposal.json", "-observation.json"))
        or path.name.startswith("search-")
        or "stages" in path.parts
    )


class _Reader:
    def __init__(self, root: Path, external_inputs: Mapping[str, Path]):
        self.root = root
        self.external_inputs = external_inputs
        self.checked: dict[str, dict] = {}
        self.metadata: set[Path] = set()
        self.bodies: dict[Path, dict] = {}
        self.legacy: dict[str, dict] = {}
        self.identities: dict[str, tuple[str, list[str], list[str]]] = {}
        self.definitions: dict[tuple[str, str], str] = {}
        self.unknown: set[str] = set()
        self.source_bindings: dict[tuple[Path, str], dict] = {}

    def verify(self, context: Path, ref: dict) -> Path:
        contracts._reference(ref)
        actual = _regular(context / ref["path"])
        if not actual.is_relative_to(self.root):
            raise ValueError("Reference escaped the original read-only root")
        normalized = {**ref, "path": actual.relative_to(self.root).as_posix()}
        previous = self.checked.get(normalized["path"])
        if previous is not None:
            if previous != normalized:
                raise ValueError("Conflicting source references")
            return actual
        store.verify(context, [ref])
        self.checked[normalized["path"]] = normalized
        return actual

    def seal(self, context: Path, name: str) -> tuple[dict, dict]:
        actual = _regular(context / name)
        ref = store.reference(actual, context)
        anchor = store.read_json(_regular(actual.with_name(actual.name + ".anchor.json")))
        if anchor != ref:
            raise ValueError("Source metadata anchor differs")
        self.verify(
            context, store.reference(actual.with_name(actual.name + ".anchor.json"), context)
        )
        return self.walk(context, ref), ref

    def external(self, value: dict, profile: str) -> None:
        entries = (
            list(value.get("inputs", {}).items())
            if profile == "cross"
            else [
                (e["path" if profile == "generalization" else "absolute_path"], e["reference"])
                for e in value.get("external_sources", [])
            ]
        )
        for original, ref in entries:
            contracts._reference(ref)
            if original not in self.external_inputs:
                raise ValueError("Recorded external input requires an explicit authorized mapping")
            path = _regular(Path(self.external_inputs[original]))
            actual = store.reference(path, path.parent)
            if (actual["sha256"], actual["bytes"]) != (ref["sha256"], ref["bytes"]):
                raise ValueError("External source hash differs")
            # Do not publish original host paths; the private receipt binds the
            # recorded name by hash, and the content by its original reference.
            self.checked["external:" + store.fingerprint(original)] = {
                "path": "external:" + store.fingerprint(original),
                "sha256": actual["sha256"],
                "bytes": actual["bytes"],
            }

    def walk(self, context: Path, ref: dict) -> dict:
        actual = self.verify(context, ref)
        if actual in self.metadata:
            return self.bodies[actual]
        body = store.read_json(actual)
        self.metadata.add(actual)
        self.bodies[actual] = body
        for child in _references(body):
            self.follow(context, child)
        if "search_sha256" in body:
            lock = store.reference(context / "search.lock.json", context)
            if lock["sha256"] != body["search_sha256"]:
                raise ValueError("Legacy search lock differs")
            self.walk(context, lock)
        return body

    def follow(self, context: Path, ref: dict) -> None:
        path = self.verify(context, ref)
        if path.name == "report.json":
            child_root = path.parent
            plan = store.reference(child_root / "plan.lock.json", child_root)
            self.source(child_root, "runner", plan["sha256"], ref["sha256"])
            return
        if not _control(Path(ref["path"])):
            return
        # Cell plan and runner seal references in a campaign/search are task-
        # relative, but their contents are runner-root-relative. Trial receipts
        # and proposals keep the original task context instead.
        if path.parent != context and path.name in {
            "plan.lock.json",
            "generate-seal.json",
            "predict-seal.json",
            "calibration-seal.json",
        }:
            context = path.parent
            plan_ref = store.reference(_regular(context / "plan.lock.json"), context)
            anchor_path = _regular(context / "plan.anchor.json")
            if store.read_json(anchor_path) != plan_ref:
                raise ValueError("Nested runner plan anchor differs")
            self.verify(context, store.reference(anchor_path, context))
            plan = store.verified_json(context, plan_ref)
            if plan["config"]["schema_version"] not in _SCHEMAS["runner"]:
                raise ValueError("Nested runner profile differs")
            self.external(plan, "runner")
            self.snapshots(context, plan)
            self.walk(context, plan_ref)
            ref = store.reference(path, context)
        if (
            path.name.endswith(("-seal.json", "-proposal.json", "-observation.json"))
            or path.name
            in {
                "prepared.json",
                "selection.json",
                "selections.json",
                "confirmation-predictions.json",
            }
            or path.name.startswith("search-")
            or "stages" in Path(ref["path"]).parts
        ):
            self.seal(context, ref["path"])
        else:
            self.walk(context, ref)

    def snapshots(self, root: Path, plan: dict) -> None:
        snapshots = plan.get("snapshots", [])
        for ref in snapshots:
            self.verify(root, ref)
        declarations = plan.get("source_contract", plan.get("sources", []))
        if not declarations:
            self.unknown.add("legacy_source_declarations_not_available")
        for source in declarations:
            # Runner/generalization use labelled source_snapshot leaves. Cross
            # and search locks use package-relative paths without saved bytes.
            if "label" not in source:
                self.unknown.add("legacy_code_declaration_without_snapshot_binding")
                continue
            label = source["label"]
            if not isinstance(label, str) or Path(label).is_absolute() or ".." in Path(label).parts:
                raise ValueError("Unsafe source snapshot label")
            expected = {
                "path": "source_snapshot/" + label,
                "sha256": source["sha256"],
                "bytes": source["bytes"],
            }
            if expected not in snapshots:
                raise ValueError("Legacy code declaration/snapshot binding differs")

    def source(self, root: Path, profile: str, plan_sha: str, report_sha: str) -> dict:
        plan_name, anchor_name = _LAYOUT[profile]
        plan_ref = store.reference(_regular(root / plan_name), root)
        report_ref = store.reference(_regular(root / "report.json"), root)
        if plan_ref["sha256"] != plan_sha or report_ref["sha256"] != report_sha:
            raise ValueError("Operator source anchor differs")
        binding = {"plan": plan_ref, "report": report_ref}
        if (root, profile) in self.source_bindings:
            if self.source_bindings[root, profile] != binding:
                raise ValueError("Conflicting legacy source roots")
            return binding
        self.source_bindings[root, profile] = binding
        if anchor_name:
            anchor_path = _regular(root / anchor_name)
            if store.read_json(anchor_path) != plan_ref:
                raise ValueError("Source plan anchor differs")
            self.verify(root, store.reference(anchor_path, root))
        plan = store.verified_json(root, plan_ref)
        if plan["config"]["schema_version"] not in _SCHEMAS[profile]:
            raise ValueError("Explicit legacy profile and source schema differ")
        self.external(plan, profile)
        self.snapshots(root, plan)
        # Cross references in task rows are relative to task roots. Walk the
        # campaign's header separately; never reinterpret them at campaign root.
        if profile == "cross":
            self.verify(root, plan_ref)
            report = store.verified_json(root, report_ref)
            if report["campaign_sha256"] != plan_sha:
                raise ValueError("Campaign report lock differs")
            anchor = store.read_json(_regular(root / "report.json.anchor.json"))
            if anchor != report_ref:
                raise ValueError("Campaign report anchor differs")
            self.verify(root, report_ref)
            self.verify(root, store.reference(root / "report.json.anchor.json", root))
            tasks = plan["config"]["tasks"]
            ids = [t["id"] for t in tasks]
            if len(set(ids)) != len(ids) or any(
                not isinstance(i, str) or not i or Path(i).name != i or i in {".", ".."}
                for i in ids
            ):
                raise ValueError("Unsafe or repeated cross task ID")
            if [r["id"] for r in report["rows"]] != ids:
                raise ValueError("Cross report task coverage differs")
            for name in ("prepared.json", "selections.json", "confirmation-predictions.json"):
                path = root / name
                ref = store.reference(path, root)
                self.verify(root, ref)
                if store.read_json(_regular(path.with_name(name + ".anchor.json"))) != ref:
                    raise ValueError("Campaign stage anchor differs")
                self.verify(root, store.reference(path.with_name(name + ".anchor.json"), root))
                stage = store.verified_json(root, ref)
                if "campaign_sha256" in stage and stage["campaign_sha256"] != plan_sha:
                    raise ValueError("Campaign stage lock differs")
                if [t["id"] for t in stage["tasks"]] != ids:
                    raise ValueError("Cross stage task coverage differs")
                if name == "confirmation-predictions.json":
                    if report["confirmation_predictions"] != ref:
                        raise ValueError("Cross prediction reference differs")
                    self.verify(root, stage["selections"])
                for task in stage["tasks"]:
                    context = _regular(root / "tasks" / task["id"])
                    if "artifact_root" in task and task["artifact_root"] != f"tasks/{task['id']}":
                        raise ValueError("Cross task artifact root differs")
                    self._task_refs(context, task)
            for row in report["rows"]:
                self._task_refs(_regular(root / "tasks" / row["id"]), row)
        else:
            self.walk(root, plan_ref)
            report, _ = self.seal(root, "report.json")
            if profile == "generalization" and report["protocol"] != plan["config"]["protocol"]:
                raise ValueError("Legacy report protocol differs")
            if profile == "runner" and report["plan"] != plan_ref:
                raise ValueError("Legacy report plan differs")
            self._identities(root, profile, plan)
            if profile == "runner":
                predictions = store.read_json(root / report["prediction_seal"]["path"])
                if predictions["plan"] != plan_ref:
                    raise ValueError("Legacy prediction plan differs")
                expected = [
                    (e["id"], family)
                    for e in plan["episodes"]
                    for family in plan["config"]["generator"]["outputs"]
                ]
                if [(r["episode"], r["family"]) for r in predictions["records"]] != expected:
                    raise ValueError("Legacy prediction coverage differs")
                episodes = {e["id"]: e for e in plan["episodes"]}
                for record in predictions["records"]:
                    prediction = store.verified_json(root, record["prediction"])
                    if prediction["query_ids"] != episodes[record["episode"]]["query_ids"]:
                        raise ValueError("Legacy prediction query alignment differs")
            if profile == "generalization":
                # Include available receipt ancestry even when an old report
                # did not list every earlier lifecycle seal in report.inputs.
                for stage in (
                    "generator_fit",
                    "sample",
                    "features",
                    "attack_fit",
                    "predict",
                    "calibrate",
                ):
                    path = root / (stage + "-seal.json")
                    if path.exists():
                        value, _ = self.seal(root, path.name)
                        for record in value.get("records", []):
                            for key in ("model", "release", "features", "prediction"):
                                if key in record:
                                    receipt = root / record[key]["path"]
                                    receipt = receipt.parent / "receipt.json"
                                    if receipt.exists():
                                        self.seal(root, receipt.relative_to(root).as_posix())
                                    else:
                                        raise ValueError(
                                            "Declared lifecycle task receipt is missing"
                                        )
                    else:
                        self.unknown.add("legacy_" + stage + "_seal_not_available")
        key = (root / "report.json").relative_to(self.root).as_posix()
        self.legacy[key] = report
        if not plan.get("snapshots"):
            self.unknown.add("source_snapshot_not_available")
        return binding

    def _task_refs(self, context: Path, value: dict) -> None:
        for ref in _references(value):
            self.follow(context, ref)

    def _identities(self, root: Path, profile: str, plan: dict) -> None:
        prefix = root.relative_to(self.root).as_posix()
        for entry in plan["worlds" if profile == "generalization" else "episodes"]:
            name = entry["id"] if prefix == "." else prefix + "::" + entry["id"]
            role = (
                entry.get("role")
                if profile == "generalization"
                else {
                    "fit": "fit",
                    "calibration": "calibration",
                    "evaluation": "confirmation",
                }[entry["split"]]
            )
            leaves = entry["leaves"]
            truth_ref = leaves["truth"] if isinstance(leaves, dict) else leaves[-1]
            truth = store.verified_json(root, truth_ref)
            queries = truth["query_ids"]
            sources = entry["source_ids"]
            if len(set(sources)) != len(sources) or not set(queries).issubset(sources):
                raise ValueError("Legacy query/source identity differs")
            if profile == "runner" and queries != entry["query_ids"]:
                raise ValueError("Legacy episode query identity differs")
            if profile == "generalization":
                n, b = plan["config"]["member_count"], plan["config"]["background_count"]
                tables = {
                    k: store.verified_json(root, leaves[k])
                    for k in (
                        "member",
                        "control",
                        "background",
                        "query",
                    )
                }
                if len(sources) != 2 * n + b or any(
                    len(tables[k]) != count
                    for k, count in (
                        ("member", n),
                        ("control", n),
                        ("background", b),
                        ("query", 2 * n),
                    )
                ):
                    raise ValueError("Legacy generalization row support differs")
                rows = tables["member"] + tables["control"] + tables["background"]
                lookup = dict(zip(sources, rows, strict=True))
                if (
                    len(queries) != 2 * n
                    or set(queries) != set(sources[: 2 * n])
                    or (
                        tables["query"] != [lookup[i] for i in queries]
                        or truth["labels"] != [int(i in sources[:n]) for i in queries]
                    )
                ):
                    raise ValueError("Legacy query values/labels/source order differs")
                for identifier, row in lookup.items():
                    key = (root.as_posix(), identifier)
                    definition = store.fingerprint({"schema": plan["schema"], "row": row})
                    if self.definitions.setdefault(key, definition) != definition:
                        raise ValueError("Legacy source identity has contradictory row values")
            if name in self.identities:
                raise ValueError("Legacy observation world is ambiguous")
            self.identities[name] = (role, sources, queries)


def _binding() -> dict:
    return {
        "specification": SPECIFICATION,
        "sources": {
            name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
            for name, module in (("artifacts", store), ("inference_contracts", contracts))
        }
        | {"inference_reporting": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
    }


def _align(contract: dict, identities: dict, definitions: dict[str, str]) -> str:
    """Check supplied observations against available query rosters, not people."""
    rows = contract["observations"]
    if not rows:
        return "no_observations_declared"
    grouped: dict[str, list[dict]] = {}
    nodes = {contracts._key(node["key"]): node for node in contract["nodes"]}
    for row in rows:
        grouped.setdefault(row["world_id"], []).append(row)
    if set(grouped) != set(identities):
        raise ValueError("Contract and legacy world coverage differ")
    for name, observations in grouped.items():
        role, sources, queries = identities[name]
        if len(observations) != len(queries):
            raise ValueError("Contract query support differs")
        roster_hash = observations[0]["source_roster"]
        roster = contract["source_rosters"][roster_hash]
        if [r["id"] for r in roster] != sources:
            raise ValueError("Contract source roster differs")
        for ref in roster:
            expected = definitions.get(ref["id"])
            if expected is not None and nodes[contracts._key(ref)]["definition_sha256"] != expected:
                raise ValueError("Contract record definition differs from actual legacy row")
        for row, identifier in zip(observations, queries, strict=True):
            if row["role"] != role or [r["id"] for r in row["units"]["record"]] != [identifier]:
                raise ValueError("Contract query order/source/role differs")
            if row["source_roster"] != roster_hash:
                raise ValueError("Contract source roster differs")
    return "query_order_and_declared_source_rosters_verified"


def _public_diagnostics(legacy: dict[str, dict]) -> list[dict]:
    result = []
    numeric = {
        "mean",
        "mean_auc",
        "mean_tpr",
        "mean_fpr",
        "auc_delta",
        "target_fpr",
        "interval",
        "paired_auc_minus_baseline",
        "paired_minus_direct",
        "datasets",
        "baseline_auc",
        "selected_auc",
    }
    for path, report in sorted(legacy.items()):
        pending = list(report.get("summaries", report.get("rows", []))) + report.get("macro", [])
        while pending:
            row = pending.pop(0)
            entry = {"condition_sha256": store.fingerprint({"source": path, "row": row})}
            for key in numeric & row.keys():
                value = row[key]
                values = value if isinstance(value, list) else [value]
                if all(v is None or type(v) in (int, float) for v in values):
                    entry[key] = value
            if row.get("assessment") in {
                "improved",
                "worsened",
                "inconclusive",
                "insufficient_support",
            }:
                entry["assessment"] = row["assessment"]
            result.append(entry)
            for key in ("baseline", "selected"):
                if isinstance(row.get(key), dict):
                    pending.append(row[key])
            if isinstance(row.get("contrasts"), dict):
                pending.extend(v for v in row["contrasts"].values() if isinstance(v, dict))
    return result


def build_inference_report(
    input_root: Path,
    output_root: Path,
    *,
    profile: str,
    plan_sha256: str,
    report_sha256: str,
    contract: contracts.InferenceContract,
    external_inputs: Mapping[str, Path] | None = None,
) -> dict:
    """Verify a legacy graph then publish an immutable, independently owned sidecar.

    ``report.json`` and ``private/`` contain evaluator-private material. Only
    ``public.json`` is a public projection. No inference method is run. Callers
    must keep input files immutable during the read; this is not an OS snapshot.
    """
    started = time.perf_counter()
    if profile not in _LAYOUT:
        raise ValueError("Explicit supported legacy profile required")
    contracts._digest(plan_sha256, "operator plan SHA")
    contracts._digest(report_sha256, "operator report SHA")
    root, output = _regular(Path(input_root)), _regular(Path(output_root))
    if output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("Analysis output and original root must be disjoint")
    external = dict(external_inputs or {})
    for path in external.values():
        actual = _regular(Path(path))
        if actual.is_relative_to(output):
            raise ValueError("Analysis output contains an external source input")
    reader = _Reader(root, external)
    inputs = reader.source(root, profile, plan_sha256, report_sha256)
    value = contract.as_dict()
    if value["trusted_inputs"] != inputs:
        raise ValueError("Contract trusted input references differ")
    definitions = {identifier: digest for (_, identifier), digest in reader.definitions.items()}
    alignment = _align(value, reader.identities, definitions)
    projections = contract.projections()
    public = projections["public"]
    ownership = {
        "schema_version": VERSION,
        "analysis_id": value["analysis_id"],
        "profile": profile,
        "inputs": inputs,
        "contract_sha256": contract.sha256,
        "analysis": _binding(),
        "reference_closure_sha256": store.fingerprint(reader.checked),
    }
    if output.exists():
        owner = output / "analysis.lock.json"
        if not owner.is_file() or store.read_json(_regular(owner)) != ownership:
            raise ValueError("Analysis root belongs to different inputs/source/specification")
    report = {
        "schema_version": VERSION,
        "analysis_id": value["analysis_id"],
        "estimand": value["estimand"],
        "target_law": value["target_law"],
        "conditional_on": value["conditional_on"],
        "resampling_unit": None,
        "declared_vs_verified_counts": {
            "declared": public["declared_counts"],
            "observed_identity_labels": public["observed_identity_counts"],
            "verified_independent_clusters": None,
        },
        "population_confirmation": "not_established",
        "interval": None,
        "identity_alignment": alignment,
        "identity_authentication": "not_established",
        "legacy_diagnostic": reader.legacy,
        "unknown_reasons": sorted(reader.unknown),
        "ownership_sha256": store.fingerprint(ownership),
    }
    exported = {
        **public,
        "schema_version": VERSION,
        "estimand": {"sha256": public["estimand_sha256"]},
        "conditional_on": {"sha256": public["conditional_on_sha256"]},
        "resampling_unit": None,
        "population_confirmation": "not_established",
        "declared_vs_verified_counts": report["declared_vs_verified_counts"],
        "legacy_diagnostic": _public_diagnostics(reader.legacy),
        "private_report_sha256": store.fingerprint(report),
        "unknown_reasons": report["unknown_reasons"],
    }
    # All source validation precedes the first write. The lock is the ownership
    # claim and completion.json is the last, hash-bound publication marker.
    store.publish_json(output / "analysis.lock.json", ownership)
    for name, content in (
        ("private/contract.json", value),
        ("private/inventory.json", projections["private"]),
        ("private/verified-inputs.json", sorted(reader.checked.values(), key=lambda r: r["path"])),
        ("report.json", report),
        ("public.json", exported),
    ):
        _regular(output / name)
        store.publish_json(output / name, content)
    store.publish_json(
        output / "completion.json",
        {
            "schema_version": VERSION,
            "artifacts": [
                store.reference(output / name, output)
                for name in (
                    "analysis.lock.json",
                    "private/contract.json",
                    "private/inventory.json",
                    "private/verified-inputs.json",
                    "report.json",
                    "public.json",
                )
            ],
        },
    )
    # Runtime diagnostics never enter scientific JSON or the ownership lock.
    invocation = _regular(output / "invocations" / f"{time.time_ns()}.json")
    store.publish_json(
        invocation,
        {
            "wall_seconds": time.perf_counter() - started,
            "effective_workers": 1,
        },
    )
    return report


def _auc_selector(reader: _Reader, selector: dict) -> tuple[Any, Path]:
    """Resolve only a hash-checked JSON leaf of the original source graph."""
    if type(selector) is not dict or set(selector) != {"artifact", "pointer"}:
        raise ValueError("Explicit artifact and JSON pointer required")
    ref, pointer = selector["artifact"], selector["pointer"]
    contracts._reference(ref)
    path = _regular(reader.root / ref["path"])
    if not path.is_relative_to(reader.root):
        raise ValueError("Aggregation selector escapes source")
    expected = reader.checked.get(path.relative_to(reader.root).as_posix())
    if expected != ref:
        raise ValueError("Aggregation selector is outside verified source graph")
    if type(pointer) is not list or any(
        type(key) not in (str, int) or (type(key) is int and key < 0) for key in pointer
    ):
        raise ValueError("Explicit nonnegative JSON pointer required")
    value = store.verified_json(reader.root, ref)
    for key in pointer:
        if (type(value) is dict and type(key) is str) or (type(value) is list and type(key) is int):
            value = value[key]
        else:
            raise ValueError("JSON pointer container type differs")
    return value, path


def _auc_world_sources(reader: _Reader) -> dict:
    """Retain sealed source/world linkage; never join by equal query IDs alone."""
    result = {}
    for (context, profile), refs in reader.source_bindings.items():
        if profile == "cross":
            continue
        plan = store.verified_json(context, refs["plan"])
        report = store.verified_json(context, refs["report"])
        prefix = context.relative_to(reader.root).as_posix()
        entries = plan["worlds" if profile == "generalization" else "episodes"]
        predictions = reader.bodies.get(context / "predict-seal.json", {}).get("records", [])
        for entry in entries:
            local = entry["id"]
            name = local if prefix == "." else prefix + "::" + local
            truth = entry["leaves"]["truth"] if profile == "generalization" else entry["leaves"][-1]
            metric_ref = report.get("metrics")
            metric_path = (
                context / metric_ref["path"]
                if type(metric_ref) is dict
                else (context / refs["report"]["path"])
            )
            matches = [
                p
                for p in predictions
                if (
                    p.get("index") == entry["index"]
                    if profile == "generalization"
                    else p.get("episode") == local
                )
            ]
            result[name] = {
                "profile": profile,
                "context": context,
                "entry": entry,
                "truth_path": _regular(context / truth["path"]),
                "metric_path": _regular(metric_path),
                "predictions": matches,
                "same_fold_count": sum(
                    e.get("split") == "evaluation" and e.get("fold") == entry.get("fold")
                    for e in entries
                ),
            }
    return result


def _auc_resolve_releases(reader: _Reader, request: dict) -> tuple[list[dict], list[str]]:
    required = {
        "release_id",
        "population_id",
        "dataset_id",
        "world_id",
        "family",
        "method",
        "auc",
        "raw",
    }
    if type(request["releases"]) is not list:
        raise ValueError("Explicit release binding list required")
    worlds, rows, unknown = _auc_world_sources(reader), [], []
    release_worlds, world_releases = {}, {}
    for binding in request["releases"]:
        if type(binding) is not dict or set(binding) != required:
            raise ValueError("Explicit aggregation release/world binding required")
        world = binding["world_id"]
        if (
            type(world) is not str
            or world not in worlds
            or reader.identities[world][0] != "confirmation"
        ):
            raise ValueError("Aggregation requires a verified confirmation world")
        release = binding["release_id"]
        if type(release) is not str:
            raise ValueError("Explicit release ID required")
        if release_worlds.setdefault(release, world) != world:
            raise ValueError("Release aliases cannot join different worlds")
        if world_releases.setdefault(world, release) != release:
            raise ValueError("One source world cannot be relabelled as multiple releases")
        source = worlds[world]
        auc = None
        if binding["auc"] is not None:
            selector = binding["auc"]
            auc, path = _auc_selector(reader, selector)
            if not selector["pointer"] or selector["pointer"][-1] != "auc":
                raise ValueError("Release AUC selector must select an auc field")
            parent_selector = {**selector, "pointer": selector["pointer"][:-1]}
            parent, _ = _auc_selector(reader, parent_selector)
            if path != source["metric_path"] or type(parent) is not dict:
                raise ValueError("Release AUC is not in its verified metrics artifact")
            if source["profile"] == "generalization":
                if (
                    parent.get("world") != source["entry"]["id"]
                    or parent.get("arm") != binding["method"]
                    or parent.get("family") != binding["family"]
                ):
                    raise ValueError("Release AUC world/arm differs")
            elif (
                source["same_fold_count"] != 1
                or parent.get("fold") != source["entry"]["fold"]
                or parent.get("family") != binding["family"]
                or parent.get("method") != binding["method"]
            ):
                raise ValueError("Release AUC fold/family/method is ambiguous or differs")
        raw = binding["raw"]
        if raw is not None:
            keys = {
                "query_ids",
                "score_query_ids",
                "labels",
                "scores",
                "game_id",
                "score_scale_id",
                "score_direction",
            }
            if type(raw) is not dict or set(raw) != keys:
                raise ValueError("Explicit raw aggregation bindings required")
            raw = dict(raw)
            prediction_paths = {
                _regular(source["context"] / p["prediction"]["path"])
                for p in source["predictions"]
                if "prediction" in p
                and (source["profile"] == "generalization" or p.get("family") == binding["family"])
            }
            missing = False
            for key, pointer in (
                ("query_ids", ["query_ids"]),
                ("labels", ["labels"]),
                ("score_query_ids", ["query_ids"]),
                ("scores", ["scores", binding["method"]]),
            ):
                selector = raw[key]
                if type(selector) is not dict or selector.get("pointer") != pointer:
                    raise ValueError("Raw selector must preserve original query/label/score fields")
                # Even absent fields must have source-graph/world-correct selectors.
                ref = selector.get("artifact", {})
                selected_path = _regular(reader.root / ref.get("path", ""))
                if key in {"query_ids", "labels"}:
                    if selected_path != source["truth_path"]:
                        raise ValueError("Raw truth belongs to a different world/role")
                elif selected_path not in prediction_paths:
                    raise ValueError("Raw prediction belongs to a different sealed world/family")
                try:
                    raw[key], _ = _auc_selector(reader, selector)
                except (KeyError, IndexError):
                    missing = True
                    unknown.append("missing_raw_" + key)
            if missing:
                raw = None
            elif raw["query_ids"] != reader.identities[world][2] or (
                raw["score_query_ids"] != reader.identities[world][2]
            ):
                raise ValueError("Raw queries differ from verified ordered confirmation contract")
        rows.append(
            {k: binding[k] for k in ("release_id", "population_id", "dataset_id")}
            | {"auc": auc, "raw": raw}
        )
    return rows, sorted(set(unknown))


def build_auc_aggregation_report(
    input_root: Path,
    output_root: Path,
    *,
    profile: str,
    plan_sha256: str,
    report_sha256: str,
    contract: contracts.InferenceContract,
    request: dict,
    external_inputs: Mapping[str, Path] | None = None,
) -> dict:
    """Add an opt-in, independently owned AUC sidecar; preserve v1 diagnostics.

    Artifact hashes check declared bytes and world linkage, not the scientific
    validity of owner population/corpus/game/score-scale declarations. Inputs must
    remain immutable while read. No attack callable, calibration or model runs.
    """
    from . import inference_statistics as statistics

    if not isinstance(contract, contracts.InferenceContract):
        raise ValueError("Validated evaluator InferenceContract required")
    fields = {"analysis_id", "estimand", "corpus_map", "weights", "releases"}
    if type(request) is not dict or set(request) != fields:
        raise ValueError("Explicit aggregation request required")
    if profile not in _LAYOUT:
        raise ValueError("Explicit supported legacy profile required")
    contracts._digest(plan_sha256, "operator plan SHA")
    contracts._digest(report_sha256, "operator report SHA")
    root, output = _regular(Path(input_root)), _regular(Path(output_root))
    if output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError("Analysis output and original root must be disjoint")
    external = dict(external_inputs or {})
    for path in external.values():
        if _regular(Path(path)).is_relative_to(output):
            raise ValueError("Analysis output contains an external source input")
    reader = _Reader(root, external)
    inputs = reader.source(root, profile, plan_sha256, report_sha256)
    value = contract.as_dict()
    if value["trusted_inputs"] != inputs:
        raise ValueError("Contract trusted input references differ")
    definitions = {identifier: digest for (_, identifier), digest in reader.definitions.items()}
    alignment = _align(value, reader.identities, definitions)
    rows, unknown = _auc_resolve_releases(reader, request)
    aggregation = statistics.aggregate_auc(
        rows,
        analysis_id=request["analysis_id"],
        estimand=request["estimand"],
        corpus_map=request["corpus_map"],
        weights=request["weights"],
    )
    ownership = {
        "schema_version": VERSION,
        "analysis_kind": statistics.AUC_VERSION,
        "analysis_id": request["analysis_id"],
        "profile": profile,
        "inputs": inputs,
        "contract_sha256": contract.sha256,
        "request_sha256": store.fingerprint(request),
        "analysis": _binding(),
        "aggregation_source_sha256": aggregation["private"]["source_sha256"],
        "reference_closure_sha256": store.fingerprint(reader.checked),
    }
    if output.exists():
        owner = output / "analysis.lock.json"
        if not owner.is_file() or store.read_json(_regular(owner)) != ownership:
            raise ValueError("Analysis root belongs to different inputs/source/specification")
    report = {
        "schema_version": VERSION,
        "analysis_kind": statistics.AUC_VERSION,
        "analysis_id": request["analysis_id"],
        "contract_sha256": contract.sha256,
        "identity_alignment": alignment,
        "identity_authentication": "not_established",
        "population_confirmation": "not_established",
        "legacy_diagnostic": reader.legacy,
        "aggregation": aggregation["private"],
        "unknown_reasons": unknown,
        "ownership_sha256": store.fingerprint(ownership),
    }
    public = {
        "schema_version": VERSION,
        "analysis_kind": statistics.AUC_VERSION,
        "aggregation": aggregation["public"],
        "legacy_diagnostic": _public_diagnostics(reader.legacy),
        "unknown_reasons": unknown,
        "private_report_sha256": store.fingerprint(report),
    }
    store.publish_json(output / "analysis.lock.json", ownership)
    files = (
        ("private/contract.json", value),
        ("private/request.json", request),
        ("private/verified-inputs.json", sorted(reader.checked.values(), key=lambda r: r["path"])),
        ("report.json", report),
        ("public.json", public),
    )
    for name, body in files:
        _regular(output / name)
        store.publish_json(output / name, body)
    store.publish_json(
        output / "completion.json",
        {
            "schema_version": VERSION,
            "artifacts": [
                store.reference(output / name, output)
                for name in ("analysis.lock.json", *(n for n, _ in files))
            ],
        },
    )
    return report


# B05-W01: this appended read-only adapter is separate from legacy diagnostics.


@dataclass(frozen=True)
class ZeroFPSourceEvidence:
    """Evaluator-only selection of sealed generalization evidence.

    This records an owner's sampling assumptions, not authenticated independence.
    No source identifiers from this selection are returned in the summary.
    """

    world_ids: tuple[str, ...]
    arm: str
    stratum: str = "nonmember"
    opening: dict | None = None
    independence_statement: dict | None = None


def _zero_fp_selector(value: ZeroFPSourceEvidence) -> None:
    if not isinstance(value, ZeroFPSourceEvidence):
        raise ValueError("Typed zero-FP source evidence required")
    if (
        type(value.world_ids) is not tuple
        or not value.world_ids
        or any(type(w) is not str or not w for w in value.world_ids)
        or len(set(value.world_ids)) != len(value.world_ids)
        or type(value.arm) is not str
        or not value.arm
        or type(value.stratum) is not str
        or value.stratum not in {"nonmember", "rare_nonmember"}
    ):
        raise ValueError("Invalid zero-FP source selection")
    for ref in (value.opening, value.independence_statement):
        if ref is not None:
            contracts._reference(ref)


def _zero_fp_source(
    root: Path,
    value: dict,
    evidence: ZeroFPSourceEvidence,
    threshold_ref: dict | None,
    role: str,
    fp: int,
    n: int,
    external: Mapping[str, Path],
) -> tuple[list[str], dict]:
    reader = _Reader(root, external)
    trusted = value["trusted_inputs"]
    inputs = reader.source(
        root, "generalization", trusted["plan"]["sha256"], trusted["report"]["sha256"]
    )
    if trusted != inputs:
        raise ValueError("Zero-FP contract trusted inputs differ")
    _align(
        value,
        reader.identities,
        {identifier: digest for (_, identifier), digest in reader.definitions.items()},
    )
    # Reuse the original read-only producer adapter for fit/sample/feature/attack
    # receipt semantics. This executes no generator, model, or scoring method.
    canonical = contracts.from_v1_run(
        root,
        plan_sha256=trusted["plan"]["sha256"],
        report_sha256=trusted["report"]["sha256"],
        analysis_id=value["analysis_id"],
        estimand=value["estimand"],
        target_law=value["target_law"],
    ).as_dict()
    canonical_nodes = {contracts._key(row["key"]): row for row in canonical["nodes"]}
    for row in value["nodes"]:
        if row["key"]["kind"] in {"fit", "sample", "attack_fit"} and (
            contracts._key(row["key"]) not in canonical_nodes
            or row != canonical_nodes[contracts._key(row["key"])]
        ):
            raise ValueError("Declared fixed model/release node differs from actual lineage")
    plan = store.verified_json(root, trusted["plan"])
    report = store.verified_json(root, trusted["report"])
    worlds = {w["id"]: w for w in plan["worlds"]}
    if any(w not in worlds or worlds[w]["role"] != role for w in evidence.world_ids):
        raise ValueError("Zero-FP world/role selection differs")
    # Verify a supplied ref even if later assumptions prevent eligibility.
    if threshold_ref is not None:
        reader.verify(root, threshold_ref)
    predictions, pred_ref = reader.seal(root, "predict-seal.json")
    calibration, actual_threshold = reader.seal(root, "calibrate-seal.json")
    if threshold_ref is not None and threshold_ref != actual_threshold:
        raise ValueError("Selected threshold seal differs")
    if (
        calibration.get("protocol") != plan["config"]["protocol"]
        or calibration.get("tie_rule") != "strict_greater_than"
        or calibration.get("quantile") != "higher"
        or calibration.get("confirmation_truth_used") is not False
    ):
        raise ValueError("Threshold calibration policy differs")
    if predictions.get("plan") != trusted["plan"]:
        raise ValueError("Prediction plan differs")
    features, _ = reader.seal(root, "features-seal.json")
    attacks, _ = reader.seal(root, "attack_fit-seal.json")
    feature_rows = {r["index"]: r for r in features["records"]}
    by_index = {}
    for row in predictions["records"]:
        if type(row.get("index")) is not int or row["index"] in by_index:
            raise ValueError("Prediction world roster differs")
        if row["index"] not in feature_rows:
            raise ValueError("Prediction feature world differs")
        contracts._task(
            root,
            row["prediction"],
            trusted["plan"],
            "predict",
            str(row["index"]),
            [feature_rows[row["index"]]["features"], *[r["model"] for r in attacks["records"]]],
        )
        by_index[row["index"]] = row
    expected_indices = {
        w["index"] for w in worlds.values() if w["role"] in {"calibration", "confirmation"}
    }
    if set(by_index) != expected_indices:
        raise ValueError("Prediction world coverage differs")
    expected_calibration = [pred_ref]
    for w in plan["worlds"]:
        if w["role"] == "calibration":
            expected_calibration.extend([by_index[w["index"]]["prediction"], w["leaves"]["truth"]])
    if calibration.get("inputs") != expected_calibration:
        raise ValueError("Calibration role/preopening inputs differ")
    reasons = []
    if threshold_ref is None:
        reasons.append("threshold_seal_missing")
    if evidence.opening is None:
        reasons.append("confirmation_opening_missing")
    else:
        reader.verify(root, evidence.opening)
        opening, opening_ref = reader.seal(root, "confirmation-opening.json")
        if evidence.opening != opening_ref or (
            opening.get("prediction") != pred_ref
            or opening.get("calibration") != actual_threshold
            or type(opening.get("first_opened_at_utc")) is not str
            or not opening["first_opened_at_utc"]
        ):
            raise ValueError("Confirmation opening lineage differs")
    thresholds = {}
    for row in calibration["thresholds"]:
        key = (row["scope"], row["arm"])
        number = row["threshold"]
        if key in thresholds or type(number) not in (int, float) or not math.isfinite(number):
            raise ValueError("Threshold selection invalid")
        thresholds[key] = number
    selected, selected_rows, selected_sources, threshold_keys, measured_fp = [], [], [], [], 0
    observations = {}
    for row in value["observations"]:
        observations.setdefault(row["world_id"], []).append(row)
    for world_id in evidence.world_ids:
        w = worlds[world_id]
        scope = w["family"] if plan["config"]["protocol"] == "family_known_audit" else "global"
        key = (scope, evidence.arm)
        if key not in thresholds:
            raise ValueError("Selected arm/threshold scope unavailable")
        threshold_keys.append(key)
        truth = store.verified_json(root, w["leaves"]["truth"])
        query = store.verified_json(root, w["leaves"]["query"])
        predicate = plan["config"].get("rare")
        if predicate is not None and (
            type(predicate) is not dict
            or set(predicate) != {"column", "equals"}
            or any(predicate["column"] not in row for row in query)
        ):
            raise ValueError("Actual rare predicate invalid")
        actual_rare = (
            [row[predicate["column"]] == predicate["equals"] for row in query]
            if predicate
            else [False] * len(query)
        )
        if truth["rare"] != actual_rare:
            raise ValueError("Actual rare predicate/truth differs")
        prediction = store.verified_json(root, by_index[w["index"]]["prediction"])
        if evidence.arm not in prediction["scores"]:
            raise ValueError("Selected prediction arm unavailable")
        scores, labels, rare = prediction["scores"][evidence.arm], truth["labels"], truth["rare"]
        if (
            type(scores) is not list
            or len(scores) != len(labels)
            or len(rare) != len(labels)
            or any(type(s) not in (int, float) or not math.isfinite(s) for s in scores)
            or any(type(r) is not bool for r in rare)
            or any(type(y) is not int or y not in (0, 1) for y in labels)
        ):
            raise ValueError("Actual prediction/truth domain differs")
        world_fp, world_n = 0, 0
        for row, source_id, score, label, is_rare in zip(
            observations[world_id], truth["query_ids"], scores, labels, rare, strict=True
        ):
            if label == 0 and (evidence.stratum == "nonmember" or is_rare):
                selected.append(row["id"])
                selected_rows.append(row)
                selected_sources.append(source_id)
                world_n += 1
                world_fp += int(score > thresholds[key])
        measured_fp += world_fp
        if role == "confirmation":
            matches = [
                r for r in report["metrics"] if r["world"] == world_id and r["arm"] == evidence.arm
            ]
            if (
                len(matches) != 1
                or (
                    type(matches[0].get(evidence.stratum + "_support")) is not int
                    or type(matches[0].get(evidence.stratum + "_positives")) is not int
                    or type(matches[0].get("threshold")) not in (int, float)
                )
                or any(
                    matches[0].get(k) != expected
                    for k, expected in (
                        (evidence.stratum + "_support", world_n),
                        (evidence.stratum + "_positives", world_fp),
                        ("threshold", thresholds[key]),
                    )
                )
            ):
                raise ValueError("Report selected denominator/count/threshold differs")
    if len(selected) != n or measured_fp != fp:
        raise ValueError(
            "Supplied zero-FP count/denominator differs from actual selected nonmembers"
        )
    if len(set(threshold_keys)) != 1:
        reasons.append("common_fixed_threshold_scope_unverified")
    counts = {}
    for kind in ("record", "person", "collection_cluster"):
        refs = [row["units"][kind] for row in selected_rows]
        counts[kind] = len({contracts._key(ref) for refs_for_row in refs for ref in refs_for_row})
        if kind in {"record", "person"} and (any(len(r) != 1 for r in refs) or counts[kind] != n):
            reasons.append("selected_" + kind + "_trials_not_unique")
    # _align supports caller namespaces; uniqueness must use actual producer
    # source IDs in this one plan/root namespace, not invented record namespaces.
    counts["record"] = len(set(selected_sources))
    if counts["record"] != n:
        reasons.append("selected_record_trials_not_unique")
    fixed_refs = [actual_threshold]
    sample, _ = reader.seal(root, "sample-seal.json")
    sample_rows = {r["index"]: r for r in sample["records"]}
    for world_id in evidence.world_ids:
        sample_row = sample_rows[worlds[world_id]["index"]]
        fixed_refs.extend([sample_row["model"], sample_row["release"]])
    if evidence.arm != "direct":
        attacks, _ = reader.seal(root, "attack_fit-seal.json")
        attack_models = [r["model"] for r in attacks["records"] if r["arm"] == evidence.arm]
        if len(attack_models) != 1:
            raise ValueError("Selected fixed attack model differs")
        fixed_refs.extend(attack_models)
    # Stable unique list: a repeated fixed artifact is conditioned on once.
    fixed_refs = list({store.fingerprint(r): r for r in fixed_refs}.values())
    canonical_worlds = {}
    for row in canonical["observations"]:
        canonical_worlds.setdefault(row["world_id"], row)
    required_conditions = set()
    for world_id in evidence.world_ids:
        units = canonical_worlds[world_id]["units"]
        required_conditions.update(
            contracts._key(ref) for kind in ("fit", "sample") for ref in units[kind]
        )
        if evidence.arm != "direct":
            required_conditions.update(
                contracts._key(ref)
                for ref in units["attack_fit"]
                if canonical_nodes[contracts._key(ref)]["details"]["arm"] == evidence.arm
            )
    condition_keys = {contracts._key(ref) for ref in value["conditional_on"]}
    if not required_conditions.issubset(condition_keys):
        reasons.append("selected_fixed_fit_release_conditions_unverified")
    declared = value["independence_evidence"]
    if declared["state"] != "known" or declared["unit"] != "person":
        reasons.append("independent_person_trials_unverified")
    if evidence.independence_statement is None:
        reasons.append("iid_common_probability_statement_missing")
    else:
        path = reader.verify(root, evidence.independence_statement)
        statement = store.read_json(path)
        expected = {
            "schema_version": "shadow-zoo-zero-fp-independence-v1",
            "estimand_sha256": store.fingerprint(value["estimand"]),
            "target_law_sha256": store.fingerprint(value["target_law"]),
            "conditional_on_sha256": store.fingerprint(value["conditional_on"]),
            "selected_observations_sha256": store.fingerprint(selected),
            "trial_unit": "person",
            "model": "iid_bernoulli_common_probability",
            "fixed_artifacts": fixed_refs,
        }
        if statement != expected:
            raise ValueError("IID statement selection/conditions/model differs")
        link = {
            "locator": evidence.independence_statement["path"],
            "sha256": evidence.independence_statement["sha256"],
        }
        if link not in declared["references"]:
            reasons.append("iid_statement_contract_reference_unverified")
    # Recheck bytes after all reads; this is a readonly consistency check, not an OS snapshot.
    for ref in reader.checked.values():
        if not ref["path"].startswith("external:"):
            store.verify(root, [ref])
    return reasons, {
        "selected_observations_sha256": store.fingerprint(selected),
        "unique_records": counts["record"],
        "unique_persons": counts["person"],
        "unique_collection_clusters": counts["collection_cluster"],
        "fixed_artifacts_sha256": store.fingerprint(fixed_refs),
        "verified_source_profile": "generalization",
        "recorded_preopening_lineage_verified": evidence.opening is not None,
        "sampling_provenance_authenticated": False,
    }


def zero_fp_confirmation_summary(
    fp_count: int,
    nonmember_support: int,
    alpha: float,
    *,
    role: str,
    threshold_seal: dict | None,
    inference_contract: contracts.InferenceContract,
    input_root: Path | None = None,
    source_evidence: ZeroFPSourceEvidence | None = None,
    external_inputs: Mapping[str, Path] | None = None,
) -> dict:
    """One-sided zero-FP limit conditional on verified declared IID assumptions.

    The original evidence-free signature gives arithmetic references only.
    Integrity and declared sampling assumptions do not authenticate independence.
    The function writes no files, mutates no contract, and sets no performance q.
    """
    fp = normalize_count(fp_count, "fp_count")
    n = normalize_count(nonmember_support, "nonmember_support")
    if fp > n or fp != 0:
        raise ValueError("Zero-FP summary requires 0 <= fp_count = 0 <= support")
    probability = normalize_probability(alpha, "alpha")
    if type(role) is not str or role not in {"calibration", "confirmation"}:
        raise ValueError("Explicit calibration or confirmation role required")
    if not isinstance(inference_contract, contracts.InferenceContract):
        raise ValueError("Validated InferenceContract required")
    if threshold_seal is not None:
        contracts._reference(threshold_seal)
    if source_evidence is not None:
        _zero_fp_selector(source_evidence)
    value = inference_contract.as_dict()
    reasons, evidence_summary = [], {}
    if input_root is not None:
        root = _regular(Path(input_root))
        if threshold_seal is not None:
            _regular(root / threshold_seal["path"])
            try:
                store.verify(root, [threshold_seal])
            except OSError as error:
                raise ValueError("Supplied threshold artifact unavailable") from error
        if source_evidence is not None:
            try:
                reasons, evidence_summary = _zero_fp_source(
                    root,
                    value,
                    source_evidence,
                    threshold_seal,
                    role,
                    fp,
                    n,
                    dict(external_inputs or {}),
                )
            except (OSError, KeyError, TypeError) as error:
                raise ValueError("Malformed or unavailable zero-FP source evidence") from error
        else:
            reasons.append("selected_nonmember_source_evidence_missing")
    else:
        reasons.append("artifact_input_root_missing")
        if source_evidence is None:
            reasons.append("selected_nonmember_source_evidence_missing")
    if role == "calibration":
        reasons.append("calibration_role_not_independent_confirmation")
    if threshold_seal is None and "threshold_seal_missing" not in reasons:
        reasons.append("threshold_seal_missing")
    if source_evidence is None or input_root is None:
        reasons.append("independent_selected_nonmember_trials_unverified")
    reference = zero_fp_upper(fp, n, probability) if n else None
    status = (
        "no_nonmember_support"
        if n == 0
        else "reference_only_calibration"
        if role == "calibration"
        else "assumptions_unverified"
        if reasons
        else "eligible_confirmation"
    )
    eligible = status == "eligible_confirmation"
    return {
        "schema_version": "shadow-zoo-zero-fp-summary-v1",
        "status": status,
        "role": role,
        "stratum": source_evidence.stratum if source_evidence else None,
        "fp_count": fp,
        "nonmember_support": n,
        "nominal_n": n,
        "alpha": probability,
        "upper": reference if eligible else None,
        "arithmetic_reference_upper": reference if not eligible else None,
        "claim_status": "conditional_upper_bound" if eligible else "not_established",
        "unmet_assumptions": sorted(set(reasons)),
        "estimand_sha256": store.fingerprint(value["estimand"]),
        "target_law_sha256": store.fingerprint(value["target_law"]),
        "conditional_on_sha256": store.fingerprint(value["conditional_on"]),
        "contract_sha256": inference_contract.sha256,
        "contract_observed_identity_counts": inference_contract.projections()["public"][
            "observed_identity_counts"
        ],
        "evidence": evidence_summary,
        "qualification": (
            "conditional_on_declared_iid_common_probability_not_authenticated_sampling"
        ),
        "discrimination_superiority_established": False,
        "multiplicity_allocation": "caller_supplied_alpha_for_this_separate_claim",
    }


def comparison_family_summary(
    rows: list[dict], *, registry_root: Path | None = None, comparison_family_id: str | None = None
) -> dict:
    """Preserve all diagnostics and registration, without computing simultaneous inference.

    B06-W02 owns multiplicity calculations/validity review. A verified base
    reference here is available evidence, not a mathematical validity approval.
    Recorded registration/opening history does not attest outside agent viewing.
    """
    import copy

    if (registry_root is None) != (comparison_family_id is None):
        raise ValueError("Explicit family ID and registry root must be supplied together")
    registered = (contracts.read_comparison_family(registry_root, comparison_family_id)
                  if comparison_family_id is not None else None)
    family = registered["family"] if registered else None
    planned = {r["comparison_id"]: r for r in family["comparisons"]} if family else {}
    if type(rows) is not list:
        raise ValueError("Explicit comparison result list required")
    output, seen = [], set()
    for row in rows:
        contracts._fields(row, {
            "comparison", "generator_family", "values", "legacy_assessment", "status",
            "reason", "next_execution_condition", "base_inference"
        }, "comparison result")
        contracts._native_json(row)
        store.json_bytes(row)
        comparison = contracts.validate_comparison(row["comparison"])
        identifier = comparison["comparison_id"]
        if identifier in seen:
            raise ValueError("Duplicate comparison result ID")
        seen.add(identifier)
        if row["generator_family"] is not None:
            contracts._text(row["generator_family"], "generator family label")
        if row["legacy_assessment"] is not None:
            contracts._text(row["legacy_assessment"], "legacy pointwise assessment")
        if type(row["status"]) is not str or row["status"] not in {
            "observed", "not_started", "failed", "not_applicable", "unknown"
        }:
            raise ValueError("Explicit comparison execution status required")
        for name in ("reason", "next_execution_condition"):
            if row[name] is not None:
                contracts._text(row[name], name)
        if row["status"] != "observed" and (
            row["reason"] is None or row["next_execution_condition"] is None
        ):
            raise ValueError("Unexecuted comparisons need actual reason and next condition")
        reasons = []
        preregistered = bool(registered and registered["opening"] and
                             registered["registration_state"] == "recorded_before_opening")
        if not preregistered:
            reasons.append("registration_before_opening_not_verified")
        if identifier in planned and planned[identifier] != comparison:
            raise ValueError("Registered comparison ID cannot change its scientific meaning")
        if planned.get(identifier) != comparison:
            preregistered = False
            reasons.append("comparison_not_in_registered_family_definition")
        base_state = "not_provided"
        if row["base_inference"] is not None:
            contracts._reference(row["base_inference"])
            base_state = "not_verified"
            if registry_root is not None:
                path = contracts._family_regular(
                    contracts._family_regular(registry_root) / row["base_inference"]["path"]
                )
                if not path.is_relative_to(contracts._family_regular(registry_root)):
                    raise ValueError("Base inference reference escaped registry root")
                store.verify(contracts._family_regular(registry_root), [row["base_inference"]])
                base_state = "reference_verified_validity_unassessed"
        if base_state != "reference_verified_validity_unassessed":
            reasons.append("needs_valid_base_interval_or_pvalue")
        reasons.append("simultaneous_inference_not_evaluated_B06_W02")
        output.append({**copy.deepcopy(row),
                       "pointwise_legacy": copy.deepcopy(row["legacy_assessment"]),
                       "comparison_role": "confirmatory_registered" if preregistered
                                          else "exploratory",
                       "base_inference_state": base_state, "simultaneous": False,
                       "claim_status": "not_established", "claim_reasons": reasons})
    for identifier, comparison in planned.items():
        if identifier not in seen:
            output.append({"comparison": copy.deepcopy(comparison), "values": None,
                           "generator_family": None, "pointwise_legacy": None,
                           "legacy_assessment": None, "status": "unknown",
                           "reason": "result_not_provided", "next_execution_condition":
                           "obtain_actual_execution_state_result_and_reason",
                           "base_inference": None,
                           "base_inference_state": "not_provided", "simultaneous": False,
                           "claim_status": "not_established",
                           "comparison_role": "confirmatory_registered" if registered and
                           registered["opening"] and registered["registration_state"] ==
                           "recorded_before_opening" else "exploratory",
                           "claim_reasons": ["result_not_provided",
                                             "simultaneous_inference_not_evaluated_B06_W02"]})
    duplicates = {}
    for comparison in list(planned.values()) + [r["comparison"] for r in rows]:
        digest = contracts.comparison_semantic_digest(comparison)
        duplicates.setdefault(digest, set()).add(comparison["comparison_id"])
    warnings = [{"reason": "same_declared_contrast_different_ids", "semantic_sha256": digest,
                 "comparison_ids": sorted(ids),
                 "scope": "registered_and_provided_comparison_definitions"}
                for digest, ids in sorted(duplicates.items()) if len(ids) > 1]
    return {"schema_version": "shadow-zoo-comparison-family-report-v1",
            "comparison_family_id": comparison_family_id,
            "family": copy.deepcopy(family), "registration": registered,
            "planned_comparisons": len(planned), "provided_comparisons": len(rows),
            "results": output, "simultaneous": False, "claim_status": "not_established",
            "duplicate_warnings": warnings,
            "duplicate_scope": "identical_declared_contrast_excluding_id_not_inferred_aliases",
            "history_scope": "recorded_metadata_not_authenticated_external_viewing"}


def _register_comparison_analysis(
    root: Path, analysis_id: str, rows: list[dict], *, comparison_family_id: str | None = None
) -> dict:
    """Persist all exploratory/registered comparison values in a new immutable sidecar.

    This post-result analysis record is distinct from pre-opening family
    registration. It never promotes an exploratory row to a confirmation claim.
    """
    if type(analysis_id) is not str or not contracts._PUBLIC_ID.fullmatch(analysis_id):
        raise ValueError("Public-safe comparison analysis ID required")
    body = comparison_family_summary(
        rows, registry_root=root if comparison_family_id is not None else None,
        comparison_family_id=comparison_family_id,
    )
    body = {**body, "analysis_id": analysis_id,
            "registration_kind": "post_result_analysis_not_preregistration"}
    path = contracts._family_regular(
        contracts._family_regular(root) / "comparison_analyses" / analysis_id / "report.json"
    )
    return contracts._family_write(root, path, body)


def register_comparison_analysis(
    root: Path, analysis_id: str, rows: list[dict], *, comparison_family_id: str | None = None
) -> dict:
    """Serialize immutable post-result sidecars, refusing legacy producer run roots."""
    with contracts._family_lock(root):
        return _register_comparison_analysis(root, analysis_id, rows,
                                             comparison_family_id=comparison_family_id)
