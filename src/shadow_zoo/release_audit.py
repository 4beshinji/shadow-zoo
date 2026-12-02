"""Static public-tree and wheel checks; publication retains an explicit owner license hold."""

from __future__ import annotations

import ast
import hashlib
import json
import lzma
import re
import tomllib
import zipfile
import zlib
from pathlib import Path

from . import artifacts as store

IGNORED = {".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", "build", "dist"}
RUNTIME_NAMES = {"truth.json", "prediction.json", "receipt.json", "plan.lock.json", "report.json"}
SECRET = re.compile(rb"\bsk-[A-Za-z0-9_-]{32,}\b|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
# Reviewed historical task specification; a same-name replacement is not approved.
DOCUMENT_HASHES = {
    "docs/static_review_tasks_20261017.json":
        "8810da36dde1b98a837e55b29ec2b0307da7aa9f0dfec9ffad9f8e43578a689d",
    # V01 public bibliographic/game metadata; no primary-byte or method approval.
    "docs/literature_registry.json":
        "30f2f54ef651433224619d8cc0897fe8e4712bffc37392ee26c59b7396e02a03",
    # U02 reviewed, not-deployed contract example; no runtime or security approval.
    "examples/agent_harness_policy.json":
        "32db2e5ff4bdeb5505f9e4b38b4b0bef81fa75940aab387d97d8b01005a35df2",
}


# Q08-W01 canonical schema and its byte-identical built resource.
# A path match never approves changed schema bytes or other JSON artifacts.
PROVENANCE_SCHEMA_SHA256 = "d3264b870300d7ae5f0fcd39d956d382acb6f74989bb4be42b6e59849a7974b2"
PROVENANCE_SCHEMA_PATHS = {
    "schemas/dataset_provenance_v1.json",
    "shadow_zoo/_schemas/dataset_provenance_v1.json",
}


# Z10-W01 canonical opt-in report schema and its byte-identical wheel resource.
REPORT_SCHEMA_SHA256 = "7bc21ec154b7acaee2d8b074297e33f2a7a8888b0529f98e22db4d282500a733"
REPORT_SCHEMA_PATHS = {
    "src/shadow_zoo/schemas/report_v2.json",
    "shadow_zoo/schemas/report_v2.json",
}


def _inspect(name: str, content: bytes) -> list[str]:
    """Retain the existing reason-list interface, including malformed-file reasons."""
    return [item["reason"] for item in _inspect_findings(name, content)]


def _inspect_findings(name: str, content: bytes) -> list[dict]:
    findings, errors = [], []

    def finish():
        return [{"reason": reason} for reason in findings] + errors

    def failed(reason, error):
        errors.append({"reason": reason, "error_type": type(error).__name__})
        return finish()
    path = Path(name)
    allowed = {".py", ".md", ".json", ".toml", ".lock", ".txt"}
    if path.suffix not in allowed and path.name not in {".gitignore", ".python-version", "LICENSE"}:
        findings.append("unapproved_artifact_type")
    if path.name in RUNTIME_NAMES:
        findings.append("runtime_or_truth_artifact")
    if SECRET.search(content):
        findings.append("secret_key_pattern")
    if path.suffix == ".py":
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            return failed("python_decode_error", error)
        try:
            tree = ast.parse(text)
        except (SyntaxError, RecursionError) as error:
            return failed("python_parse_error", error)
        for node in ast.walk(tree):
            modules = (
                [n.name for n in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            if any(m == "pwscup" or m.startswith("pwscup.") for m in modules):
                findings.append("competition_host_import")
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if any(
                    node.value.startswith(prefix) and len(node.value) > len(prefix)
                    for prefix in ("/home/", ".local/")
                ):
                    findings.append("host_private_path_literal")
    if path.suffix == ".toml":
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            return failed("toml_decode_error", error)
        try:
            tomllib.loads(text)
        except (tomllib.TOMLDecodeError, RecursionError) as error:
            return failed("toml_parse_error", error)
    schema = name in PROVENANCE_SCHEMA_PATHS or name in REPORT_SCHEMA_PATHS
    schema_hash = (
        REPORT_SCHEMA_SHA256 if name in REPORT_SCHEMA_PATHS else PROVENANCE_SCHEMA_SHA256
    )
    if schema and hashlib.sha256(content).hexdigest() != schema_hash:
        findings.append("unapproved_schema_bytes")
    if path.suffix == ".json":
        if name in DOCUMENT_HASHES and hashlib.sha256(content).hexdigest() != DOCUMENT_HASHES[name]:
            findings.append("unapproved_document_bytes")
        try:
            value = json.loads(content)
        except UnicodeDecodeError as error:
            return failed("json_decode_error", error)
        except (ValueError, RecursionError) as error:
            return failed("json_parse_error", error)
        if schema:
            return finish()
        if name in DOCUMENT_HASHES:
            if path.parts[0] == "examples" and any(
                prefix in str(value) for prefix in ("/home/", ".local/")
            ):
                findings.append("example_contains_private_source_path")
        elif path.parts[0] == "examples":
            if not isinstance(value, dict) or not str(value.get("schema_version", "")).startswith(
                "shadow-zoo-"
            ):
                findings.append("example_contains_unrecognized_data")
            else:
                from .registry import default_registry
                from .runner import validate_config

                try:
                    if value["schema_version"] == "shadow-zoo-matrix-v1":
                        from .experiment_matrix import expand

                        for cell in expand(value):
                            validate_config(cell["config"], default_registry())
                    elif value["schema_version"] == "shadow-zoo-cross-evaluation-v1":
                        from .cross_evaluation import validate_config as validate_cross

                        validate_cross(value)
                    elif value["schema_version"] == "shadow-zoo-bayesian-search-v1":
                        from .bayesian_search import validate_config as validate_search

                        development, confirmation, _ = validate_search(value)
                        for setting in development + confirmation:
                            for cell in setting["cells"]:
                                validate_config(cell["config"], default_registry())
                    elif value["schema_version"] == "shadow-zoo-generalization-v1":
                        from .generalization import validate_config as validate_generalization
                        from .learning import default_learning_registry

                        validate_generalization(
                            value, default_registry(), default_learning_registry()
                        )
                    elif value["schema_version"] == "shadow-zoo-release-study-v2":
                        from .aia_study import validate_config as validate_aia_study
                        from .learning import default_learning_registry
                        from .registry import default_registry

                        validate_aia_study(value, default_registry(), default_learning_registry())
                    elif value["schema_version"] == "shadow-zoo-release-study-v1":
                        from .release_study import validate_config as validate_study

                        validate_study(value)
                    else:
                        validate_config(value, default_registry())
                except (ValueError, TypeError, KeyError):
                    findings.append("example_contract_invalid")
                if any(prefix in str(value) for prefix in ("/home/", ".local/")):
                    findings.append("example_contains_private_source_path")
        elif name != "docs/dependency_inventory.json":
            findings.append("unapproved_JSON_artifact")
    return finish()


def _failure(path: str, reason: str, error: Exception) -> dict:
    # Messages, repr(error), source lines and payload bytes must never enter diagnostics.
    return {"path": path, "reason": reason, "error_type": type(error).__name__}


def audit(project: Path, wheel: Path | None = None) -> dict:
    """AB04-W02 original diagnostic protocol; no method or publication approval.

    Expected reader/parser failures become path/reason/error_type findings. Only
    the exact read/parse operations are caught; unexpected implementation errors
    propagate. Every readable file/member remains independently inspected. Failed
    or changed reads do not create inventory references. Provenance uses the same
    successfully captured bytes; absent/unusable provenance means unknown owner
    and an explicit hold. No diagnostic contains exception messages/source text.
    Existing byte permissions, secret/path/schema/wheel guards and CLI remain.
    """
    project = project.resolve()
    findings, inventory = [], []
    provenance_bytes = None
    provenance_seen = False
    for path in sorted(project.rglob("*")):
        parts = path.relative_to(project).parts
        if parts[0] in IGNORED or any(
            p in {"__pycache__", ".pytest_cache", ".ruff_cache"} or p.endswith(".egg-info")
            for p in parts
        ):
            continue
        name = path.relative_to(project).as_posix()
        if name == "docs/provenance.toml":
            provenance_seen = True
        if path.is_symlink():
            findings.append({"path": name, "reason": "symlink"})
        elif path.is_file():
            try:
                ref = store.reference(path, project)
            except (OSError, ValueError) as error:
                findings.append(_failure(name, "file_reference_error", error))
                continue
            try:
                content = path.read_bytes()
            except OSError as error:
                findings.append(_failure(name, "file_read_error", error))
                continue
            if len(content) != ref["bytes"] or hashlib.sha256(content).hexdigest() != ref["sha256"]:
                findings.append({"path": name, "reason": "file_changed_during_audit"})
                continue
            inventory.append(ref)
            if name == "docs/provenance.toml":
                provenance_bytes = content
            for item in _inspect_findings(ref["path"], content):
                findings.append({"path": ref["path"], **item})
    wheel_inventory = []
    if wheel is not None:
        try:
            archive = zipfile.ZipFile(wheel)
        except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as error:
            findings.append(_failure(str(wheel), "wheel_read_error", error))
        else:
            with archive:
                seen = set()
                for info in archive.infolist():
                    name = info.filename
                    if info.is_dir():
                        continue
                    if name in seen:
                        findings.append({"path": name, "reason": "wheel_duplicate_path"})
                    seen.add(name)
                    unsafe = Path(name).is_absolute() or ".." in Path(name).parts
                    if unsafe:
                        findings.append({"path": name, "reason": "unsafe_wheel_path"})
                    elif not name.startswith("shadow_zoo/"):
                        if ".dist-info/" not in name:
                            findings.append({"path": name, "reason": "unrecognized_wheel_payload"})
                        elif Path(name).name not in {
                            "METADATA", "WHEEL", "RECORD", "entry_points.txt", "top_level.txt",
                            "LICENSE", "LICENSE.txt",
                        }:
                            findings.append({"path": name, "reason": "unrecognized_wheel_metadata"})
                    if info.external_attr >> 16 & 0o170000 == 0o120000:
                        findings.append({"path": name, "reason": "wheel_symlink"})
                    if info.flag_bits & 1:
                        findings.append({"path": name, "reason": "wheel_encrypted_entry"})
                        continue
                    try:
                        content = archive.read(info)
                    except (OSError, zipfile.BadZipFile, EOFError, NotImplementedError,
                            zlib.error, lzma.LZMAError) as error:
                        findings.append(_failure(name, "wheel_member_read_error", error))
                        continue
                    if not unsafe and name.startswith("shadow_zoo/"):
                        for item in _inspect_findings(name, content):
                            findings.append({"path": name, **item})
                    if SECRET.search(content):
                        findings.append({"path": name, "reason": "secret_key_pattern"})
                    wheel_inventory.append({"path": name, "bytes": info.file_size})
    owner_status = "unknown"
    if provenance_bytes is None:
        if not provenance_seen:
            findings.append(_failure("docs/provenance.toml", "provenance_read_error",
                                     FileNotFoundError()))
        else:
            findings.append({"path": "docs/provenance.toml", "reason": "provenance_unavailable"})
    else:
        try:
            text = provenance_bytes.decode("utf-8")
        except UnicodeDecodeError as error:
            findings.append(_failure("docs/provenance.toml", "provenance_decode_error", error))
        else:
            try:
                provenance = tomllib.loads(text)
            except (tomllib.TOMLDecodeError, RecursionError) as error:
                findings.append(_failure("docs/provenance.toml", "provenance_parse_error", error))
            else:
                try:
                    declared = provenance["project"]["owner_license_status"]
                    if type(declared) is not str or not declared.strip():
                        raise TypeError()
                except (KeyError, TypeError) as error:
                    findings.append(_failure("docs/provenance.toml", "provenance_contract_error",
                                             error))
                else:
                    owner_status = declared
    try:
        license_present = (project / "LICENSE").is_file()
    except OSError as error:
        findings.append(_failure("LICENSE", "license_read_error", error))
        license_present = False
    hold = [] if owner_status == "approved" and license_present else [
        "owner_license_decision_and_LICENSE_required"
    ]
    if owner_status == "unknown":
        hold.append("provenance_verification_required")
    return {
        "technical_tree_check_passed": not findings,
        "findings": findings,
        "source_inventory": inventory,
        "wheel_inventory": wheel_inventory,
        "owner_license_status": owner_status,
        "license_file_present": license_present,
        "publication_ready": not findings and owner_status == "approved" and license_present,
        "publication_hold": hold,
        "scope": "known_artifacts_imports_path_literals_and_key_patterns_not_semantic_rights_proof",
    }
