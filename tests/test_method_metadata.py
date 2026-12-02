"""Data-only method metadata shape and source snapshot checks; no method admission."""

from __future__ import annotations

import ast
import copy
import hashlib
import re
import tomllib
from pathlib import Path, PurePosixPath

import pytest

HEADER = {"schema_version", "table_kind", "sources", "entries"}
COMMON = {
    "setting_id", "operation", "classification", "review_status", "reason", "next_condition",
}
OWNERSHIP = {
    "entrypoint_kind", "execution_source", "kernel_sources", "profile_sources", "backend_sources",
    "facade_sources", "catalog_sources", "named_settings", "parameter_names", "placement_status",
    "score_contract", "differences", "origin_locator", "needed_source_revision",
}
DEMANDS = {
    "source_ids", "required_roles", "calculation_columns", "tie_order_columns", "fit_reference",
    "uses_query_batch", "needs_model", "needs_auxiliary", "output_identity", "panel_scope",
    "fixture_conditions", "oracle_expectations",
}
SOURCE = {"source_id", "path", "symbol", "sha256", "role"}
SOURCE_ROLES = {
    "entrypoint", "kernel", "legacy_calculation", "profile", "backend_boundary",
    "compatibility_facade", "declaration", "read", "specification",
}
STRING_LISTS = {
    "kernel_sources", "profile_sources", "backend_sources", "facade_sources", "catalog_sources",
    "named_settings", "parameter_names", "source_ids", "required_roles", "calculation_columns",
    "tie_order_columns", "fixture_conditions", "oracle_expectations",
}
BOOLEANS = {"uses_query_batch", "needs_model", "needs_auxiliary"}


def _text(value: object) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError("Metadata text must be a nonempty string")
    private = ("/" + "home/", "." + "local/", "/" + "tmp/", "file:" + "//")
    if any(token in value for token in private) or "-----BEGIN" in value:
        raise ValueError("Private path or secret material is not method metadata")
    if re.search(r"\bsk-[A-Za-z0-9_-]{32,}\b", value):
        raise ValueError("Secret material is not metadata")


def _symbol_names(content: str) -> set[str]:
    tree = ast.parse(content)
    result = {"__doc__"} if ast.get_docstring(tree) else set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            result.add(node.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            result.add(node.id)
    return result


def validate_metadata(value: object, project: Path) -> dict:
    """Validate closed v1 metadata and actual source bytes, without importing source.

    This is a test/documentation consumer, not a new release_audit exception or
    runtime method validator. Unknown table kinds and fields fail closed.
    """
    if type(value) is not dict or set(value) != HEADER:
        raise ValueError("Exact method metadata header required")
    if value["schema_version"] != "shadow-zoo-method-metadata-v1":
        raise ValueError("Unknown method metadata version")
    kind = value["table_kind"]
    if type(kind) is not str or kind not in {"ownership", "input_demands"}:
        raise ValueError("Unknown metadata table_kind")
    root = project.resolve()
    if type(value["sources"]) is not list or not value["sources"]:
        raise ValueError("Nonempty source references required")
    source_ids = set()
    for source in value["sources"]:
        if type(source) is not dict or set(source) != SOURCE:
            raise ValueError("Exact source reference fields required")
        for text in source.values():
            _text(text)
        if source["source_id"] in source_ids or source["role"] not in SOURCE_ROLES:
            raise ValueError("Duplicate source ID or unknown role")
        source_ids.add(source["source_id"])
        name = source["path"]
        posix = PurePosixPath(name)
        if (
            posix.is_absolute() or ".." in posix.parts or "\\" in name
            or str(posix) != name or ":" in name
            or any(part.startswith(".") for part in posix.parts)
            or any(part.lower() in {
                "private", "runtime", "data", "artifacts", "receipts", "checkpoints", "outputs",
            } for part in posix.parts)
            or posix.stem.lower() in {"truth", "prediction", "receipt", "payload", "rows"}
            or not ((name.startswith("src/shadow_zoo/") and name.endswith(".py"))
                    or (name.startswith("docs/") and posix.suffix in {".md", ".toml"}))
        ):
            raise ValueError("Only safe project-relative public source/spec paths allowed")
        file = root / name
        if not file.is_file() or not file.resolve().is_relative_to(root):
            raise ValueError("Source path outside the project snapshot or unavailable")
        if any(parent.is_symlink() for parent in [file, *file.parents] if parent != root.parent):
            raise ValueError("Symlink source paths are not metadata references")
        if not re.fullmatch(r"[a-f0-9]{64}", source["sha256"]):
            raise ValueError("Expected 64 lowercase hexadecimal SHA-256")
        if hashlib.sha256(file.read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError("Source snapshot hash differs")
        if file.suffix == ".py" and source["symbol"] not in _symbol_names(file.read_text()):
            raise ValueError("Source symbol absent from snapshot")
        if file.suffix != ".py" and source["symbol"] not in file.read_text():
            raise ValueError("Source specification locator absent")
    if type(value["entries"]) is not list or not value["entries"]:
        raise ValueError("Nonempty method entries required")
    setting_ids = set()
    allowed = COMMON | (OWNERSHIP if kind == "ownership" else DEMANDS)
    for entry in value["entries"]:
        if type(entry) is not dict or set(entry) != allowed:
            raise ValueError("Unknown/missing entry fields, including runtime or private payload")
        for field, item in entry.items():
            if field in STRING_LISTS:
                if (type(item) is not list or any(type(text) is not str for text in item)
                        or len(item) != len(set(item))):
                    raise ValueError("Unique string metadata list required")
                for text in item:
                    _text(text)
            elif field in BOOLEANS:
                if type(item) is not bool:
                    raise ValueError("Strict boolean metadata required")
            else:
                _text(item)
        identifier = entry["setting_id"]
        if not re.fullmatch(r"[A-Za-z0-9_.:-]+", identifier) or identifier in setting_ids:
            raise ValueError("Unique safe setting_id required")
        setting_ids.add(identifier)
        if entry["classification"] not in {
            "cup_original", "repository_original", "estimator_adaptation", "paper_reproduction",
        } or entry["review_status"] not in {"source_static_only", "needs_source"}:
            raise ValueError("Unknown classification/review status; no admission approval here")
        references = entry["source_ids"] if kind == "input_demands" else [
            entry["execution_source"],
            *[sid for field in ("kernel_sources", "profile_sources", "backend_sources",
                                "facade_sources", "catalog_sources") for sid in entry[field]],
        ]
        if not references or set(references) - source_ids:
            raise ValueError("Every entry must reference known source records")
        if kind == "ownership":
            if entry["entrypoint_kind"] not in {
                "configured", "registry", "lifecycle", "native_lifecycle", "native_interface",
                "profile", "named_catalog", "named_setting", "catalog_provider", "backend",
                "unbundled_host",
            } or entry["placement_status"] not in {
                "methods_owned", "legacy_calculation_pending", "binding_only",
                "external_backend", "unknown_host",
            }:
                raise ValueError("Unknown ownership role")
            if entry["placement_status"] == "methods_owned":
                mapping = {s["source_id"]: s for s in value["sources"]}
                if not entry["kernel_sources"] or any(
                    not mapping[sid]["path"].startswith("src/shadow_zoo/methods/")
                    for sid in entry["kernel_sources"]
                ):
                    raise ValueError("New canonical method calculation must live under methods")
            if (entry["placement_status"] == "unknown_host"
                    and entry["review_status"] != "needs_source"):
                raise ValueError("Unbundled host must remain needs_source")
    return value


def read_metadata(path: Path, project: Path) -> dict:
    """TOML parser also rejects duplicate keys; runtime data cannot become metadata."""
    return validate_metadata(tomllib.loads(path.read_text()), project)


@pytest.fixture
def ownership():
    project = Path(__file__).parents[1]
    return project, tomllib.loads((project / "docs/method_ownership.toml").read_text())


def test_ownership_table_matches_source_snapshot(ownership):
    project, value = ownership
    assert read_metadata(project / "docs/method_ownership.toml", project) == value


def test_configured_and_registry_declarations_are_completely_traced(ownership):
    project, value = ownership
    declared = set()
    for file, fields in (
        ("configured.py", {"GENERATOR_FIELDS": "tabular.generator", "MIA_FIELDS": "tabular.mia",
                           "AIA_FIELDS": "tabular.aia"}),
        ("configured_clinical.py", {"RECIPE_FIELDS": "clinical.generator",
                                    "PARENT_FIELDS": "clinical.parent"}),
    ):
        tree = ast.parse((project / "src/shadow_zoo/methods" / file).read_text())
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in fields:
                        declared.update(fields[target.id] + "." + key
                                        for key in ast.literal_eval(node.value))
    assert {e["setting_id"] for e in value["entries"]
            if e["entrypoint_kind"] == "configured"} == declared
    registry = ast.parse((project / "src/shadow_zoo/registry.py").read_text())
    names = {node.args[0].value for node in ast.walk(registry)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "Adapter" and isinstance(node.args[0], ast.Constant)}
    # The initial loop supplies these three names to Adapter(name, ...).
    names.update({"adult", "csv", "synthetic"})
    assert {e["setting_id"].removeprefix("registry.") for e in value["entries"]
            if e["entrypoint_kind"] == "registry"} == names


def test_demand_kind_uses_same_source_header_and_its_own_closed_fields(ownership):
    project, value = ownership
    demand = {
        **value, "table_kind": "input_demands", "sources": [value["sources"][0]], "entries": [{
        "setting_id": "fixture.input_demands", "operation": "fixture.declaration",
        "classification": "repository_original", "review_status": "source_static_only",
        "reason": "Synthetic schema fixture only; no H07 coverage claim",
        "next_condition": (
            "H07-W01 supplies source-traced actual demands and fixture specifications"
        ),
        "source_ids": [value["sources"][0]["source_id"]], "required_roles": ["background"],
        "calculation_columns": ["declared_feature"], "tie_order_columns": [],
        "fit_reference": "background", "uses_query_batch": False, "needs_model": False,
        "needs_auxiliary": False, "output_identity": "ordered_query", "panel_scope": "individual",
        "fixture_conditions": ["required column missing"],
        "oracle_expectations": ["Future strict wrapper rejects before calculation"],
    }]}
    assert validate_metadata(demand, project) == demand
    demand["entries"][0]["kernel_sources"] = []
    with pytest.raises(ValueError, match="fields"):
        validate_metadata(demand, project)


@pytest.mark.parametrize("field", [
    "unknown", "truth", "rows", "predictions", "receipt", "payload_bytes", "runtime",
])
def test_runtime_and_unknown_fields_are_refused_in_header_entry_and_source(ownership, field):
    project, original = ownership
    for location in ("header", "entry", "source"):
        value = copy.deepcopy(original)
        target = (
            value if location == "header"
            else value["entries" if location == "entry" else "sources"][0]
        )
        target[field] = [1, 2]
        with pytest.raises(ValueError):
            validate_metadata(value, project)


@pytest.mark.parametrize("mutation", [
    "unknown_kind", "unknown_version", "duplicate_setting", "duplicate_source", "bad_hash",
    "hash_mismatch", "missing_symbol", "unknown_source", "wrong_type", "absolute_path",
    "parent_path", "private_path", "wrong_suffix", "unknown_review",
])
def test_invalid_metadata_and_snapshot_references_are_refused(ownership, mutation):
    project, original = ownership
    value = copy.deepcopy(original)
    source, entry = value["sources"][0], value["entries"][0]
    if mutation == "unknown_kind":
        value["table_kind"] = "runtime"
    elif mutation == "unknown_version":
        value["schema_version"] = "method-metadata-v99"
    elif mutation == "duplicate_setting":
        value["entries"].append(copy.deepcopy(entry))
    elif mutation == "duplicate_source":
        value["sources"].append(copy.deepcopy(source))
    elif mutation == "bad_hash":
        source["sha256"] = "z" * 64
    elif mutation == "hash_mismatch":
        source["sha256"] = "0" * 64
    elif mutation == "missing_symbol":
        source["symbol"] = "unavailable_symbol"
    elif mutation == "unknown_source":
        entry["execution_source"] = "unknown_source"
    elif mutation == "wrong_type":
        entry["named_settings"] = [123]
    elif mutation == "absolute_path":
        source["path"] = "/" + "tmp/source.py"
    elif mutation == "parent_path":
        source["path"] = "../source.py"
    elif mutation == "private_path":
        source["path"] = "docs/private/source.md"
    elif mutation == "wrong_suffix":
        source["path"] = "docs/rows.csv"
    else:
        entry["review_status"] = "approved"
    with pytest.raises(ValueError):
        validate_metadata(value, project)


def test_private_text_in_an_allowed_field_is_refused(ownership):
    project, original = ownership
    value = copy.deepcopy(original)
    value["entries"][0]["reason"] = "/" + "home/example/private"
    with pytest.raises(ValueError, match="Private"):
        validate_metadata(value, project)


def test_source_symlink_is_refused(ownership, tmp_path):
    project, value = ownership
    target = tmp_path / "project"
    (target / "src/shadow_zoo/methods").mkdir(parents=True)
    source = value["sources"][0]
    linked = target / source["path"]
    linked.parent.mkdir(parents=True, exist_ok=True)
    linked.symlink_to(project / source["path"])
    with pytest.raises(ValueError):
        validate_metadata(value, target)


def test_registered_preparation_callbacks_resolve_to_their_actual_owners(ownership):
    project, value = ownership
    registry = ast.parse((project / "src/shadow_zoo/registry.py").read_text())
    imports, module_imports = {}, {}
    for node in ast.walk(registry):
        if isinstance(node, ast.ImportFrom):
            for item in node.names:
                if node.module == "methods" and item.name == "configured":
                    module_imports[item.asname or item.name] = (
                        "src/shadow_zoo/methods/configured.py"
                    )
                elif node.module in {"tabular", "attribute", "methods.api"}:
                    imports[item.asname or item.name] = (
                        "src/shadow_zoo/" + node.module.replace(".", "/") + ".py", item.name,
                    )
    callbacks = {}
    for node in ast.walk(registry):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "Adapter" and isinstance(node.args[0], ast.Constant)):
            continue
        for keyword in node.keywords:
            if keyword.arg != "prepare_inputs":
                continue
            callback = keyword.value
            if isinstance(callback, ast.Name):
                owner = imports[callback.id]
            else:
                assert isinstance(callback, ast.Attribute) and isinstance(callback.value, ast.Name)
                owner = (module_imports[callback.value.id], callback.attr)
            callbacks[node.args[0].value] = owner
    sources = {source["source_id"]: source for source in value["sources"]}
    rows = {entry["setting_id"].removeprefix("registry."): entry for entry in value["entries"]
            if entry["entrypoint_kind"] == "registry"}
    for name, owner in callbacks.items():
        refs = rows[name]["profile_sources"]
        assert owner in {(sources[sid]["path"], sources[sid]["symbol"]) for sid in refs}
    assert callbacks, "Current snapshot declares preparation callbacks"


def test_external_recorded_csv_interfaces_have_explicit_ownership_without_registry_credit(
    ownership,
):
    project, value = ownership
    prefix = "native_interface.llm_csv."
    rows = {entry["setting_id"].removeprefix(prefix): entry for entry in value["entries"]
            if entry["setting_id"].startswith(prefix)}
    assert set(rows) == {"core", "exports", "recorded_attempt"}
    sources = {source["source_id"]: source for source in value["sources"]}
    core_path = "src/shadow_zoo/methods/generators/llm_csv/core.py"
    adapter_path = "src/shadow_zoo/llm_csv_source.py"
    exported = ast.parse((project / "src/shadow_zoo/methods/generators/llm_csv/__init__.py")
                         .read_text())
    names = next(ast.literal_eval(node.value) for node in exported.body
                 if isinstance(node, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets))
    assert {sources[sid]["symbol"] for sid in rows["exports"]["kernel_sources"]} == set(names)
    assert all(sources[sid]["path"] == core_path
               for sid in rows["exports"]["kernel_sources"])
    adapter = ast.parse((project / adapter_path).read_text())
    entrypoint = next(node for node in adapter.body if isinstance(node, ast.FunctionDef)
                      and node.name == "save_recorded_attempt")
    arguments = entrypoint.args.posonlyargs + entrypoint.args.args + entrypoint.args.kwonlyargs
    assert rows["recorded_attempt"]["parameter_names"] == [arg.arg for arg in arguments]
    assert sources[rows["recorded_attempt"]["execution_source"]]["path"] == adapter_path
    assert all(row["classification"] == "repository_original" for row in rows.values())
    assert all(row["review_status"] == "source_static_only" for row in rows.values())
    assert all(not row["backend_sources"] and not row["named_settings"] for row in rows.values())
    assert all(not row["setting_id"].startswith("registry.") for row in rows.values())
    registry = ast.parse((project / "src/shadow_zoo/registry.py").read_text())
    assert not any(isinstance(node, ast.ImportFrom) and node.module
                   and "llm_csv" in node.module for node in ast.walk(registry))


def test_current_source_extensions_and_actual_versions_are_completely_traced(ownership):
    project, value = ownership
    test_configured_and_registry_declarations_are_completely_traced(ownership)
    test_registered_preparation_callbacks_resolve_to_their_actual_owners(ownership)
    test_external_recorded_csv_interfaces_have_explicit_ownership_without_registry_credit(ownership)
    sources = {source["source_id"]: source for source in value["sources"]}
    rows = {row["setting_id"]: row for row in value["entries"]}
    modules = (
        'audit_sources',
        'change_protocol',
        'evidence_verification',
        'exposure_ledger',
        'feature_contracts',
        'feature_contract',
        'generator_group_metrics',
        'hypothesis_workflow',
        'literature_registry',
        'metric_definitions',
        'model_codec',
        'research_memory',
        'study_seeds',
        'workflow_receipts',
    )
    for module in modules:
        name = f"src/shadow_zoo/{module}.py"
        tree = ast.parse((project / name).read_text())
        declared = {node.name for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                    and not node.name.startswith("_")}
        row = rows[f"native_interface.support.{module}"]
        refs = [row["execution_source"], *row["profile_sources"], *row["kernel_sources"],
                *row["facade_sources"]]
        covered = {sources[sid]["symbol"] for sid in refs if sources[sid]["path"] == name}
        assert declared <= covered
        assert row["classification"] == "repository_original"
        assert row["review_status"] == "source_static_only"
    lifecycle = ast.parse((project /
        "src/shadow_zoo/methods/generators/empirical/lifecycle.py").read_text())
    revision = next(ast.literal_eval(node.value) for node in lifecycle.body
                    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name)
                    and t.id == "IMPLEMENTATION_REVISION" for t in node.targets))
    learning = ast.parse((project / "src/shadow_zoo/learning.py").read_text())
    adapter_version = next(node.args[1].value for node in ast.walk(learning)
                          if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                          and node.func.id == "GeneratorLifecycle"
                          and isinstance(node.args[0], ast.Constant)
                          and node.args[0].value == "empirical_controls")
    text = rows["learning.empirical_controls"]["score_contract"]
    assert f"implementation_revision={revision}" in text
    assert f"adapter version={adapter_version}" in text


def test_sparse171_public_roles_and_canonical_prediction_boundary(ownership):
    project, value = ownership
    test_current_source_extensions_and_actual_versions_are_completely_traced(ownership)
    sources = {source["source_id"]: source for source in value["sources"]}
    rows = {row["setting_id"]: row for row in value["entries"]}
    paths = {
        "native_interface.support.literature_catalog": "src/shadow_zoo/literature_catalog.py",
        "native_interface.support.workflow_descriptions": "src/shadow_zoo/workflow_descriptions.py",
        "native_interface.methods.attribute_prediction":
            "src/shadow_zoo/methods/common/attribute_prediction.py",
    }
    for identity, path in paths.items():
        tree = ast.parse((project / path).read_text())
        expected = {node.name for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                    and not node.name.startswith("_")}
        row = rows[identity]
        refs = [row["execution_source"], *row["kernel_sources"], *row["profile_sources"]]
        actual = {sources[sid]["symbol"] for sid in refs if sources[sid]["path"] == path}
        assert expected <= actual
        assert row["review_status"] == "source_static_only"
    common = ast.parse((project /
        "src/shadow_zoo/methods/common/attribute_prediction.py").read_text())
    assert not any(isinstance(node, ast.ImportFrom) and node.module
                   and "aia_evaluation" in node.module for node in ast.walk(common))
    evaluator = rows["native_interface.evaluator.metric_results_v2"]
    assert sources[evaluator["execution_source"]]["symbol"] == "MetricResultV2"
    assert {(sources[sid]["path"], sources[sid]["symbol"])
            for sid in evaluator["kernel_sources"]} == {
        ("src/shadow_zoo/aia_evaluation.py", "categorical_raw_log_loss_v2"),
        ("src/shadow_zoo/aia_evaluation.py", "aggregate_metric_results"),
        ("src/shadow_zoo/aia_evaluation.py", "metric_weight_plan"),
        ("src/shadow_zoo/methods/common/prediction_metrics.py",
         "negative_log_probability"),
    }


def test_final_current_support_roles_and_resource_boundary(ownership):
    project, value = ownership
    test_sparse171_public_roles_and_canonical_prediction_boundary(ownership)
    sources = {source["source_id"]: source for source in value["sources"]}
    rows = {row["setting_id"]: row for row in value["entries"]}
    for identity, path in {
        "native_interface.support.metric_status": "src/shadow_zoo/metric_status.py",
        "native_interface.support.release_audit": "src/shadow_zoo/release_audit.py",
    }.items():
        tree = ast.parse((project / path).read_text())
        public = {node.name for node in tree.body
                  if isinstance(node, (ast.FunctionDef, ast.ClassDef))
                  and not node.name.startswith("_")}
        row = rows[identity]
        refs = [row["execution_source"], *row["kernel_sources"], *row["profile_sources"]]
        assert public <= {sources[sid]["symbol"] for sid in refs
                          if sources[sid]["path"] == path}
        assert row["review_status"] == "source_static_only"
    tree = ast.parse((project / "src/shadow_zoo/release_audit.py").read_text())
    declarations = {target.id: node.value for node in tree.body
                    if isinstance(node, ast.Assign) for target in node.targets
                    if isinstance(target, ast.Name)}
    documents = ast.literal_eval(declarations["DOCUMENT_HASHES"])
    catalog = project / "docs/literature_registry.json"
    assert documents["docs/literature_registry.json"] == (
        hashlib.sha256(catalog.read_bytes()).hexdigest()
    )


def test_z06_paired_contrast_roles_and_canonical_registry(ownership):
    """Reporting ownership is explicit; this does not execute a method or scorer."""
    import ast
    import hashlib
    import tomllib

    project, value = ownership
    sources = {source["source_id"]: source for source in value["sources"]}
    rows = {entry["setting_id"]: entry for entry in value["entries"]}
    row = rows["native_interface.support.metric_contrasts"]
    path = "src/shadow_zoo/metric_contrasts.py"
    tree = ast.parse((project / path).read_text())
    public = {
        node.name for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef))
        and not node.name.startswith("_")
    }
    refs = [row["execution_source"], *row["kernel_sources"], *row["profile_sources"]]
    assert public <= {
        sources[sid]["symbol"] for sid in refs if sources[sid]["path"] == path
    }
    assert sources[row["execution_source"]]["symbol"] == "paired_contrasts"
    assert {sources[sid]["symbol"] for sid in row["kernel_sources"]} == {
        "paired_contrasts", "_number",
    }
    declarations = {
        target.id: node.value for node in tree.body if isinstance(node, ast.Assign)
        for target in node.targets if isinstance(target, ast.Name)
    }
    assert row["named_settings"] == [ast.literal_eval(declarations["VERSION"])]
    assert ast.literal_eval(declarations["KEY_FIELDS"]) == (
        "episode", "release", "query", "target", "role",
    )
    function = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef) and node.name == "paired_contrasts")
    arguments = [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
    assert set(row["parameter_names"]) == {argument.arg for argument in arguments}
    canonical = project / "src/shadow_zoo/metric_definitions.py"
    canonical_sha = hashlib.sha256(canonical.read_bytes()).hexdigest()
    bound = [sources[sid] for sid in row["profile_sources"]
             if sources[sid]["path"] == "src/shadow_zoo/metric_definitions.py"]
    assert {source["symbol"] for source in bound} == {
        "MetricDefinition", "require_same_definition",
    }
    assert all(source["sha256"] == canonical_sha for source in bound)
    assert row["placement_status"] == "binding_only"
    assert row["review_status"] == "source_static_only"
    manifest = tomllib.loads((project / "docs/distribution_manifest.toml").read_text())
    assert "shadow_zoo/metric_contrasts.py" in manifest["wheel"]["required_modules"]


# H07-W01 documentation-only demand contract; no scientific method execution.
def test_input_demands_table_matches_source_snapshot_and_captured_ownership(ownership):
    project, owner = ownership
    demand = read_metadata(project / "docs/method_input_demands.toml", project)
    assert demand["table_kind"] == "input_demands"
    by_id = {entry["setting_id"]: entry for entry in demand["entries"]}
    owner_ids = [entry["setting_id"] for entry in owner["entries"]]
    # Later integration units renew affected metadata, rather than limiting future catalogs.
    assert [entry["setting_id"] for entry in demand["entries"]
            if entry["setting_id"] in owner_ids] == owner_ids
    assert all(by_id[name]["source_ids"] for name in owner_ids)
    for entry in demand["entries"]:
        assert entry["fixture_conditions"] and entry["oracle_expectations"]
    # H07-W01's reviewed batch keeps its original wording and identity.
    # Later API entries carry their own source-bound fixture and next condition.
    historical_h07 = demand["entries"][:454]
    assert len(historical_h07) == 454
    historical_ids = "\0".join(entry["setting_id"] for entry in historical_h07)
    assert hashlib.sha256(historical_ids.encode()).hexdigest() == (
        "a4bea2a884902ff5c58410d1b58aed81ce26d632e126eafeec16994c8833f39b"
    )
    for entry in historical_h07:
        assert "minimum" in " ".join(entry["oracle_expectations"])
        assert "H07-W02" in entry["next_condition"]


def test_input_demands_static_read_routes_preserve_distinct_information_budgets(ownership):
    project, _ = ownership
    demand = read_metadata(project / "docs/method_input_demands.toml", project)
    entries = {entry["setting_id"]: entry for entry in demand["entries"]}
    fixed = entries["baseline.setting.aia_constant_ten"]
    aggregate = entries["tabular.aia.constant"]
    assert not fixed["uses_query_batch"] and not fixed["needs_model"]
    assert "background" in " ".join(aggregate["calculation_columns"])
    assert aggregate["uses_query_batch"]  # actual eager K preparation, distinct from fixed helper
    local = entries["native_api.methods.mia.local_influence.kde.local_influence"]
    assert "selected encoded dimensions" in " ".join(local["calculation_columns"])
    assert not local["needs_model"]
    blocked = entries["native_api.methods.aia.nearest.reference.blocked_nearest"]
    assert "Q:numeric,block_keys" in blocked["calculation_columns"]
    nearest = entries["backend.nearest_time"]
    assert "C:all COLUMNS stable sort" in nearest["tie_order_columns"]
    panel = entries["catalog.mia.distance_matching.panel"]
    assert "All16 outputs" in panel["panel_scope"]
    assert "full COLUMNS" in " ".join(panel["calculation_columns"])
    assert "owner-generation:aligned boolean rare_mask" in entries[
        "clinical.parent.rare_covariance_bootstrap"
    ]["required_roles"]
    assert "needs_source" == entries["backend.generate_release"]["review_status"]


@pytest.mark.parametrize("mutation", [
    "raw_truth", "prediction_values", "runtime", "private_path", "unknown_field",
    "wrong_hash", "unknown_source", "int_flag", "wrong_table_kind", "absent_symbol",
])
def test_actual_input_demands_refuse_payloads_unknown_fields_and_changed_sources(
    ownership, mutation,
):
    project, _ = ownership
    value = tomllib.loads((project / "docs/method_input_demands.toml").read_text())
    if mutation in {"raw_truth", "prediction_values", "runtime", "unknown_field"}:
        value["entries"][0][mutation] = [1]
    elif mutation == "private_path":
        value["entries"][0]["reason"] = "/" + "home/example/private"
    elif mutation == "wrong_hash":
        value["sources"][0]["sha256"] = "0" * 64
    elif mutation == "unknown_source":
        value["entries"][0]["source_ids"] = ["not_a_source"]
    elif mutation == "int_flag":
        value["entries"][0]["uses_query_batch"] = 1
    elif mutation == "wrong_table_kind":
        value["table_kind"] = "runtime"
    else:
        value["sources"][0]["symbol"] = "absent_H07_symbol"
    with pytest.raises(ValueError):
        validate_metadata(value, project)
