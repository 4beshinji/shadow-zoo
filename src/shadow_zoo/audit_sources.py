"""Offline primary-artifact integrity checks for Zoo-original audit declarations.

Integrity binds selected bytes to declared provenance; it cannot authenticate an
issuer or replace a reviewer's comparison. No acquisition or network I/O occurs.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from copy import deepcopy
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .audit_contracts import _path, _reference, _sha, _text

SCHEMA = "method-audit-reference-store-v1"


def _fail(reason: str) -> ValueError:
    return ValueError(f"reference_unverified: {reason}")


def _fields(value: object, fields: set[str], label: str) -> dict:
    if type(value) is not dict or set(value) != fields:
        raise _fail(f"invalid {label} fields")
    return value


def _canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def _open_directory(path: Path) -> int:
    """Open a lexical absolute directory, rejecting symlinks at every component."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            following = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


class ReferenceArtifacts:
    """Snapshot a provenance manifest and explicitly permitted local roots.

    Root locations are runtime permissions and excluded from the portable digest.
    ``previous`` enforces append-only reference history when extending a store.
    Every verification reads selected files afresh and returns detached evidence.
    """

    def __init__(
        self,
        document: dict,
        allowed_roots: dict[str, Path],
        *,
        previous: ReferenceArtifacts | None = None,
    ):
        try:
            document = deepcopy(document)
            _fields(document, {"schema_version", "references"}, "reference manifest")
            if document["schema_version"] != SCHEMA:
                raise _fail("unsupported reference manifest schema")
            if type(document["references"]) is not dict:
                raise _fail("reference index must be a mapping")
            for identifier, entry in document["references"].items():
                _text(identifier, "reference ID")
                self._validate_entry(identifier, entry)
            references = document["references"]
            for identifier, entry in references.items():
                seen = {identifier}
                parent = entry["parent_reference_id"]
                while parent is not None:
                    if parent not in references or parent in seen:
                        raise _fail("missing or cyclic reference history")
                    seen.add(parent)
                    parent = references[parent]["parent_reference_id"]
            if previous is not None:
                if type(previous) is not ReferenceArtifacts:
                    raise _fail("previous store must be ReferenceArtifacts")
                for identifier, entry in previous.document["references"].items():
                    if references.get(identifier) != entry:
                        raise _fail("reference history changed; assign a new reference ID")
            if type(allowed_roots) is not dict:
                raise _fail("allowed roots must be an explicit mapping")
            roots = {}
            for identifier, path in allowed_roots.items():
                _text(identifier, "root ID")
                root = Path(path)
                if not root.is_absolute() or root.anchor != "/" or ".." in root.parts:
                    raise _fail(
                        "allowed root must be an absolute directory without parent traversal"
                    )
                descriptor = _open_directory(root)
                os.close(descriptor)
                # Keep the caller's lexical boundary. Resolving symlinks here would
                # silently authorize a different location before verification.
                roots[identifier] = root
            self._document = document
            self._roots = roots
            self._digest = hashlib.sha256(_canonical(document)).hexdigest()
        except (ValueError, TypeError, OSError) as error:
            if str(error).startswith("reference_unverified:"):
                raise
            raise _fail(str(error)) from error

    @staticmethod
    def _validate_entry(identifier: str, entry: object) -> None:
        entry = _fields(
            entry,
            {"reference", "url", "revision", "retrieved_on", "byte_length", "sha256",
             "artifact_location", "viewing_scope", "status", "reason", "parent_reference_id"},
            "reference entry",
        )
        reference = _reference(entry["reference"])
        if reference.reference_id != identifier:
            raise _fail("reference index differs from reference ID")
        url = urlsplit(_text(entry["url"], "source URL"))
        if url.scheme not in {"https", "http"} or not url.netloc or url.username or url.password:
            raise _fail("source URL must identify an HTTP(S) source without credentials")
        revision = _text(entry["revision"], "full source revision")
        original = entry["reference"]
        revision_field = {"paper": "version", "original_implementation": "commit",
                          "original_spec": "revision"}[reference.kind]
        if revision != original[revision_field] or revision.lower() in {"main", "master", "head"}:
            raise _fail("source revision differs or is a moving branch")
        scope = entry["viewing_scope"]
        if type(scope) is not list or not scope or len(set(map(str, scope))) != len(scope):
            raise _fail("viewing scope requires distinct locations")
        if set(_text(item, "viewed location") for item in scope) != set(reference.locations):
            raise _fail("viewing scope must cover exactly the declared reference locations")
        _text(entry["reason"], "acquisition reason")
        parent = entry["parent_reference_id"]
        if parent is not None:
            _text(parent, "parent reference ID")
        if entry["status"] == "unverified":
            if any(entry[key] is not None for key in
                   ("retrieved_on", "byte_length", "sha256", "artifact_location")):
                raise _fail("unverified reference cannot declare acquired artifact metadata")
            return
        if entry["status"] != "acquired" or reference.acquisition_status != "acquired":
            raise _fail("invalid reference acquisition status")
        day = _text(entry["retrieved_on"], "acquisition date")
        if date.fromisoformat(day).isoformat() != day:
            raise _fail("acquisition date must be YYYY-MM-DD")
        if type(entry["byte_length"]) is not int or entry["byte_length"] < 0:
            raise _fail("byte length must be a nonnegative integer")
        if _sha(entry["sha256"], "artifact hash") != reference.sha256:
            raise _fail("artifact hash differs from primary reference")
        location = _fields(entry["artifact_location"], {"root_id", "path"}, "artifact location")
        _text(location["root_id"], "root ID")
        _path(location["path"])

    @property
    def document(self) -> dict:
        return deepcopy(self._document)

    @property
    def digest(self) -> str:
        return self._digest

    @classmethod
    def read(cls, path: Path, allowed_roots: dict[str, Path], **kwargs) -> ReferenceArtifacts:
        """Read a local manifest with duplicate JSON keys rejected."""
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise _fail("duplicate JSON key")
                result[key] = value
            return result

        return cls(json.loads(Path(path).read_text(), object_pairs_hook=unique),
                   allowed_roots, **kwargs)

    def _verify_file(self, entry: dict) -> None:
        location = entry["artifact_location"]
        root = self._roots.get(location["root_id"])
        if root is None:
            raise _fail("artifact root is not permitted")
        descriptors = []
        try:
            directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            descriptor = _open_directory(root)
            descriptors.append(descriptor)
            parts = location["path"].split("/")
            for part in parts[:-1]:
                descriptor = os.open(part, directory_flags, dir_fd=descriptor)
                descriptors.append(descriptor)
            descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=descriptor)
            descriptors.append(descriptor)
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or before.st_size != entry["byte_length"]:
                raise _fail("artifact is not a regular file of the declared byte length")
            digest, length = hashlib.sha256(), 0
            while chunk := os.read(descriptor, min(1024 * 1024, entry["byte_length"] - length + 1)):
                length += len(chunk)
                if length > entry["byte_length"]:
                    raise _fail("artifact length changed during verification")
                digest.update(chunk)
            after = os.fstat(descriptor)
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns
            ) or length != entry["byte_length"] or digest.hexdigest() != entry["sha256"]:
                raise _fail("artifact bytes differ or changed during verification")
        except OSError as error:
            raise _fail(
                "artifact missing, inaccessible, or outside the permitted file boundary"
            ) from error
        finally:
            for descriptor in reversed(descriptors):
                os.close(descriptor)

    def verify(self, references: list[dict]) -> dict:
        """Verify only the requested, exact v2 declarations; never approve a review."""
        if type(references) is not list or not references:
            raise _fail("explicit nonempty reference selection required")
        evidence = {}
        for declaration in deepcopy(references):
            try:
                reference = _reference(declaration)
            except (ValueError, TypeError) as error:
                raise _fail("invalid primary reference declaration") from error
            identifier = reference.reference_id
            if identifier in evidence:
                raise _fail("duplicate selected reference ID")
            entry = self._document["references"].get(identifier)
            if entry is None or entry["status"] != "acquired":
                raise _fail(f"missing acquired artifact: {identifier}")
            if entry["reference"] != declaration:
                raise _fail(f"primary reference provenance differs: {identifier}")
            if reference.artifact_status != "verified":
                raise _fail(f"primary reference declaration remains unverified: {identifier}")
            self._verify_file(entry)
            evidence[identifier] = {
                "sha256": entry["sha256"], "byte_length": entry["byte_length"],
                "revision": entry["revision"], "viewing_scope": deepcopy(entry["viewing_scope"]),
                "artifact_integrity_status": "verified",
            }
        return {"reference_manifest_sha256": self.digest, "references": evidence,
                "reference_bytes_verified": True, "human_comparison_verified": False,
                "issuer_authenticated": False}
