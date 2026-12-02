"""Captured, scope-aware report reads; canonical artifact primitives own verification.

This module reads evidence, never resumes a runner or authenticates a writer.
Local anchors are untrusted pointers checked against caller expectations when
provided. Report-export purpose explicitly leaves declared truth refs unopened.
"""

from __future__ import annotations

import copy
import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from . import artifacts as store
from .evidence_verification import _truth_path


class ReportReadError(ValueError):
    """Stable diagnostics; no caller paths, private contents or raw exceptions."""

    def __init__(self, code: str):
        self.code = code
        self.details = {"status": "invalid", "code": code}
        super().__init__(code)


def _fail(code: str):
    raise ReportReadError(code)


def _checked(ref: dict) -> dict:
    try:
        return store.checked_reference(ref)
    except store.ArtifactReadError as error:
        raise ReportReadError(error.code) from None


def _implicit_truth(path: str, role: str) -> bool:
    """Apply T01's name profile without treating task/world IDs as data roles."""
    if role == "source_snapshot":
        return False  # A source file named labels.py remains a required opaque source.
    if role == "seal" and re.fullmatch(
        r"stages/(prepare|search|predict|score)/[A-Za-z0-9][A-Za-z0-9_.-]*\.json", path
    ):
        return False  # A task named truth is an ordinary declared native stage ID.
    return _truth_path(Path(path).name)


@dataclass(frozen=True)
class ReportScope:
    """Virtual run-relative base, independent of absolute installation paths."""

    kind: str = "workflow"
    prefix: str = ""
    task_id: str | None = None
    cell_id: str | None = None

    def __post_init__(self):
        if type(self.kind) is not str or self.kind not in {"workflow", "campaign", "task", "cell"}:
            _fail("unsupported_scope")
        if type(self.prefix) is not str:
            _fail("invalid_scope")
        if self.prefix:
            _checked({"path": self.prefix, "sha256": "0" * 64, "bytes": 0})
        for identifier in (self.task_id, self.cell_id):
            if identifier is not None and (
                type(identifier) is not str
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", identifier) is None
            ):
                _fail("invalid_scope_identity")
        if self.kind in {"task", "cell"} and self.task_id is None:
            _fail("task_scope_required")
        if self.kind == "task" and self.prefix != f"tasks/{self.task_id}":
            _fail("task_scope_mismatch")
        if self.kind == "cell" and (
            self.cell_id is None
            or not self.prefix.startswith(f"tasks/{self.task_id}/")
            or self.prefix.split("/")[-1] != self.cell_id
        ):
            _fail("cell_scope_mismatch")
        if self.kind in {"campaign", "workflow"} and (
            self.prefix or self.task_id is not None or self.cell_id is not None
        ):
            _fail("root_scope_mismatch")

    def as_dict(self) -> dict:
        return {
            "scope": self.kind,
            "scope_root": self.prefix or ".",
            "task_id": self.task_id,
            "cell_id": self.cell_id,
        }

    def rebase(self, reference: dict) -> dict:
        ref = _checked(reference)
        return _checked(
            {**ref, "path": f"{self.prefix}/{ref['path']}" if self.prefix else ref["path"]}
        )


def _read_local_pointer(root: Path, name: str) -> bytes:
    """Capture untrusted local anchor bytes once, without pretending an expected SHA.

    Referenced payload verification is exclusively artifacts.verified_bytes_once.
    This small path walk is for pointer acquisition, not a second seal verifier.
    """
    _checked({"path": name, "sha256": "0" * 64, "bytes": 0})
    directory = descriptor = None
    try:
        parts = Path(os.path.abspath(root)).parts
        directory = os.open(parts[0], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in (*parts[1:], *name.split("/")[:-1]):
            following = os.open(
                part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
            )
            os.close(directory)
            directory = following
        descriptor = os.open(
            name.split("/")[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
        )
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            _fail("not_regular_file")
        if info.st_size > 65536:
            _fail("local_pointer_too_large")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            content = stream.read(info.st_size + 1)
        if len(content) != info.st_size:
            _fail("pointer_changed")
        return content
    except OSError:
        _fail("unreadable_or_unsafe_reference")
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if directory is not None:
            os.close(directory)


class ReportReader:
    """One captured payload per global path, with explicit scope and purpose.

    The adapter decides the required native chain and metadata roles. This class
    verifies declared refs, not arbitrary transitive dependencies or computation.
    """

    def __init__(self, root: Path, *, purpose: str = "campaign_full"):
        if type(purpose) is not str or purpose not in {"campaign_full", "report_export"}:
            _fail("unsupported_verification_purpose")
        try:
            self._root = Path(os.path.abspath(root))
        except (TypeError, ValueError):
            _fail("invalid_root")
        if "\x00" in str(self._root):
            _fail("invalid_root")
        self._purpose = purpose
        self._refs: dict[str, dict] = {}
        self._bytes: dict[str, bytes] = {}
        self._json: dict[str, Any] = {}
        self._opaque: set[str] = set()
        self._declared_truth: set[str] = set()
        self._entries: dict[tuple, dict] = {}
        self._pointers: dict[str, bytes] = {}
        self._external: set[str] = set()
        self._truth_reads: set[str] = set()
        self._truth_json_reads: set[str] = set()
        self._role_conflicts: set[str] = set()

    @property
    def root(self) -> Path:
        return self._root

    @property
    def purpose(self) -> str:
        return self._purpose

    def _guard(self) -> None:
        if self._role_conflicts:
            _fail("reader_role_conflict")

    def _declare_truth(self, path: str) -> None:
        self._opaque.add(path)
        self._declared_truth.add(path)
        if path in self._bytes:
            self._truth_reads.add(path)
        if path in self._json:
            self._truth_json_reads.add(path)
            self._role_conflicts.add(path)

    def _scope(self, scope: ReportScope | None) -> ReportScope:
        if scope is None:
            return ReportScope()
        if type(scope) is not ReportScope:
            _fail("invalid_scope")
        return scope

    def _bind(self, ref: dict, scope: ReportScope) -> tuple[dict, dict]:
        original = _checked(ref)
        global_ref = scope.rebase(original)
        old = self._refs.get(global_ref["path"])
        if old is not None and old != global_ref:
            _fail("conflicting_reference")
        self._refs[global_ref["path"]] = global_ref
        return original, global_ref

    def _record(
        self,
        ref: dict,
        scope: ReportScope,
        role: str,
        status: str,
        reason: str | None = None,
        *,
        external: bool = False,
        external_provenance: bool = False,
    ) -> dict:
        original = _checked(ref)
        global_ref = None if external_provenance else scope.rebase(original)
        identity = (scope.kind, scope.prefix, scope.task_id, scope.cell_id, original["path"], role)
        entry = {
            **scope.as_dict(),
            "ref": original,
            "global_ref": global_ref,
            "role": role,
            "verification_status": status,
            "reason": reason,
            "externally_expected": external
            or (global_ref is not None and global_ref["path"] in self._external),
        }
        if external_provenance:
            entry.update(scope="external_provenance", scope_root=None)
        self._entries[identity] = entry
        return copy.deepcopy(entry)

    def _capture(self, ref: dict, scope: ReportScope) -> tuple[dict, dict, bytes]:
        original, global_ref = self._bind(ref, scope)
        path = global_ref["path"]
        if path not in self._bytes:
            try:
                self._bytes[path] = store.verified_bytes_once(self._root, global_ref)
            except store.ArtifactReadError as error:
                raise ReportReadError(error.code) from None
        return original, global_ref, self._bytes[path]

    def expect(self, ref: dict, *, scope: ReportScope | None = None) -> dict:
        """Bind a caller-supplied expected ref, never a local-anchor inference."""
        scope = self._scope(scope)
        _, global_ref = self._bind(ref, scope)
        self._external.add(global_ref["path"])
        return copy.deepcopy(global_ref)

    def reference(self, path: str, *, scope: ReportScope | None = None) -> dict:
        """Return a captured ref only; never hash or reopen a caller path."""
        scope = self._scope(scope)
        requested = scope.rebase({"path": path, "sha256": "0" * 64, "bytes": 0})["path"]
        if requested not in self._bytes:
            _fail("uncaptured_reference")
        ref = self._refs[requested]
        return {**ref, "path": path}

    def preserve_reference(
        self, ref: dict, *, scope: ReportScope | None = None, role: str = "truth", reason: str
    ) -> dict:
        """Record permitted truth/export or external-provenance refs without I/O."""
        self._guard()
        scope = self._scope(scope)
        if type(role) is not str or not role:
            _fail("invalid_reference_role")
        if type(reason) is not str or not reason:
            _fail("reference_only_reason_required")
        if role in {"external_dataset", "external_source_contract"}:
            return self._record(
                ref, scope, role, "reference_only", reason, external_provenance=True
            )
        if role not in {"truth", "targets", "labels"} or self._purpose != "report_export":
            _fail("reference_only_role_not_permitted")
        original, global_ref = self._bind(ref, scope)
        path = global_ref["path"]
        was_json, was_bytes = path in self._json, path in self._bytes
        self._declare_truth(path)
        if was_json:
            _fail("truth_metadata_alias")
        if was_bytes:
            self._role_conflicts.add(path)
            _fail("truth_already_opened")
        return self._record(original, scope, role, "reference_only", reason)

    def verify_opaque(
        self, ref: dict, *, scope: ReportScope | None = None, role: str = "opaque"
    ) -> dict:
        self._guard()
        scope = self._scope(scope)
        if type(role) is not str or not role:
            _fail("invalid_reference_role")
        original, global_ref = self._bind(ref, scope)
        path = global_ref["path"]
        truth = (
            role in {"truth", "targets", "labels"}
            or path in self._declared_truth
            or _implicit_truth(original["path"], role)
        )
        if truth:
            self._declare_truth(path)
        if path in self._json:
            self._role_conflicts.add(path)
            _fail("opaque_metadata_alias")
        self._opaque.add(path)
        if truth:
            if self._purpose == "report_export":
                return self.preserve_reference(
                    original,
                    scope=scope,
                    role="truth",
                    reason="declared_truth_outside_report_export_verification_scope",
                )
        self._capture(original, scope)
        if truth:
            self._truth_reads.add(path)
        return self._record(original, scope, role, "hash_verified_opaque")

    def read_json(
        self,
        ref: dict,
        *,
        scope: ReportScope | None = None,
        role: str = "metadata",
        versions: Iterable[str] | None = None,
        version_key: str = "schema_version",
    ) -> Any:
        self._guard()
        scope = self._scope(scope)
        if type(role) is not str or not role:
            _fail("invalid_reference_role")
        if role in {
            "opaque",
            "source_snapshot",
            "episode_data",
            "input_preparation",
            "receipt_input",
            "receipt_output",
            "release",
            "prediction",
            "native_chain_leaf",
        }:
            _fail("opaque_role_not_metadata")
        if versions is not None and (
            not isinstance(versions, (tuple, list, set, frozenset))
            or not versions
            or any(type(v) is not str or not v for v in versions)
            or type(version_key) is not str
            or not version_key
        ):
            _fail("invalid_version_profile")
        original, global_ref = self._bind(ref, scope)
        path = global_ref["path"]
        if role in {"truth", "targets", "labels"}:
            self._declare_truth(path)
        if (
            role in {"truth", "targets", "labels"}
            or path in self._opaque
            or path in self._declared_truth
            or _implicit_truth(original["path"], role)
        ):
            _fail("truth_or_opaque_not_metadata")
        _, _, content = self._capture(original, scope)
        if path not in self._json:
            try:
                self._json[path] = store.parse_checked_json(content)
            except store.ArtifactReadError as error:
                raise ReportReadError(error.code) from None
        value = self._json[path]
        if versions is not None:
            accepted = tuple(versions)
            if not accepted or type(value) is not dict or value.get(version_key) not in accepted:
                _fail("unsupported_workflow_version")
        self._record(original, scope, role, "hash_verified_metadata")
        return copy.deepcopy(value)

    def read_bytes(self, ref: dict, *, scope: ReportScope | None = None) -> bytes:
        """Return exact already-parsed metadata bytes; no open, parse or new authority."""
        self._guard()
        scope = self._scope(scope)
        global_ref = scope.rebase(ref)
        path = global_ref["path"]
        if self._refs.get(path) != global_ref or path not in self._json:
            _fail("uncaptured_metadata_bytes")
        if path in self._opaque or path in self._declared_truth:
            _fail("truth_or_opaque_not_metadata")
        return self._bytes[path]

    def read_seal(
        self,
        name: str,
        *,
        scope: ReportScope | None = None,
        expected: dict | None = None,
        anchor_name: str | None = None,
    ) -> tuple[dict, Any]:
        scope = self._scope(scope)
        _checked({"path": name, "sha256": "0" * 64, "bytes": 0})
        anchor_name = anchor_name if anchor_name is not None else name + ".anchor.json"
        if type(anchor_name) is not str or not anchor_name.endswith(".anchor.json"):
            _fail("invalid_local_anchor_name")
        local_path = scope.rebase({"path": anchor_name, "sha256": "0" * 64, "bytes": 0})["path"]
        if local_path not in self._pointers:
            self._pointers[local_path] = _read_local_pointer(self._root, local_path)
        content = self._pointers[local_path]
        try:
            ref = _checked(store.parse_checked_json(content))
        except store.ArtifactReadError as error:
            raise ReportReadError(error.code) from None
        if ref["path"] != name:
            _fail("local_anchor_target_mismatch")
        if expected is not None:
            if _checked(expected) != ref:
                _fail("external_seal_mismatch")
            self.expect(expected, scope=scope)
        observed = {
            "path": anchor_name,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
        self._record(
            observed,
            scope,
            "local_anchor",
            "untrusted_pointer_captured",
            "local_pointer_is_not_an_external_expectation",
        )
        value = self.read_json(ref, scope=scope, role="seal")
        return copy.deepcopy(ref), value

    def evidence(self) -> list[dict]:
        result = copy.deepcopy(list(self._entries.values()))
        for entry in result:
            ref = entry["global_ref"]
            if ref is not None and ref["path"] in self._external:
                entry["externally_expected"] = True
            entry["role_conflict"] = ref is not None and ref["path"] in self._role_conflicts
        return result

    def documents(self) -> list[dict]:
        self._guard()
        return [
            {"global_ref": copy.deepcopy(self._refs[path]), "value": copy.deepcopy(value)}
            for path, value in self._json.items()
        ]

    def verification_summary(self) -> dict:
        return {
            "purpose": self._purpose,
            "status": "invalid" if self._role_conflicts else "captured",
            "role_conflict_count": len(self._role_conflicts),
            "payloads_read": len(self._bytes),
            "parsed_metadata_files": len(self._json),
            "truth_byte_reads": len(self._truth_reads),
            "truth_json_parses": len(self._truth_json_reads),
            "external_dataset_reads": 0,
            "declared_truth_reference_only": sorted(self._declared_truth - self._truth_reads),
            "externally_expected_paths": sorted(self._external),
            "local_anchor_scope": "untrusted_local_integrity_pointers",
            "single_captured_read_per_payload": True,
            "snapshot_stability_after_capture_established": False,
            "external_holder_authenticated": False,
            "creator_authenticated": False,
            "creation_time_verified": False,
            "prediction_precommitment_established": False,
            "computation_correctness_established": False,
            "independent_populations_established": False,
            "OS_isolation_established": False,
            "publication_authorized": False,
            "arbitrary_graph_confidentiality_established": False,
        }


def write_new_export(
    value: object, *, source_roots: Iterable[Path], output: Path, filename: str = "view.json"
) -> dict:
    """Write one new sidecar in a new disjoint directory, never an input run."""
    _checked({"path": filename, "sha256": "0" * 64, "bytes": 0})
    if "/" in filename:
        _fail("export_filename_must_be_leaf")
    destination = Path(os.path.abspath(output))
    roots = tuple(Path(os.path.abspath(p)) for p in source_roots)
    if not roots:
        _fail("source_roots_required")
    # Every source root and ancestor must itself be a real directory. Otherwise
    # a lexical alias can disguise output inside an input run. This is boundary
    # admission only; artifact payload checks remain canonical read-once checks.
    for root in roots:
        descriptor = None
        try:
            descriptor = os.open(root.parts[0], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            for part in root.parts[1:]:
                following = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor
                )
                os.close(descriptor)
                descriptor = following
        except OSError:
            _fail("unsafe_source_root")
        finally:
            if descriptor is not None:
                os.close(descriptor)
    if any(destination.is_relative_to(p) or p.is_relative_to(destination) for p in roots):
        _fail("output_overlaps_source")
    # Refuse existing destinations and ancestor symlinks before creating a directory.
    try:
        destination.lstat()
    except FileNotFoundError:
        pass
    except OSError:
        _fail("unsafe_output")
    else:
        _fail("output_already_exists")
    try:
        content = store.json_bytes(value)
    except (ValueError, TypeError, RecursionError):
        _fail("invalid_export_document")
    directory = None
    try:
        parts = destination.parts
        directory = os.open(parts[0], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in parts[1:-1]:
            try:
                following = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
                )
            except FileNotFoundError:
                os.mkdir(part, mode=0o700, dir_fd=directory)
                following = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
                )
            os.close(directory)
            directory = following
        os.mkdir(parts[-1], mode=0o700, dir_fd=directory)
    except OSError:
        _fail("unsafe_output")
    finally:
        if directory is not None:
            os.close(directory)
    try:
        store.publish(destination / filename, content)
    except (OSError, ValueError):
        _fail("export_write_failed")
    return {"path": filename, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
