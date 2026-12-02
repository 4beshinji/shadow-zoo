"""Atomic immutable leaves and verified receipts for resumable stages."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, NoReturn


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def fingerprint(value: object) -> str:
    return hashlib.sha256(json_bytes(value)).hexdigest()


def read_json(path: Path) -> Any:
    import math

    def reject(value: str) -> NoReturn:
        raise ValueError(f"Nonfinite JSON value: {value}")

    def finite_float(value: str) -> float:
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("Nonfinite JSON number")
        return parsed

    return json.loads(
        path.read_text(encoding="utf-8"), parse_constant=reject, parse_float=finite_float
    )


def publish(path: Path, content: bytes) -> None:
    """Publish complete bytes once; a conflicting or corrupt leaf is an error."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise ValueError("Artifact must not be a symlink")
    descriptor, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != content:
                raise ValueError(f"Immutable artifact differs: {path.name}") from None
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def publish_json(path: Path, value: object) -> None:
    publish(path, json_bytes(value))


def reference(path: Path, root: Path) -> dict:
    resolved, root = path.resolve(), root.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file() or path.is_symlink():
        raise ValueError("Artifact must be a regular file inside its root")
    with resolved.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "path": resolved.relative_to(root).as_posix(),
        "sha256": digest,
        "bytes": resolved.stat().st_size,
    }


def verify(root: Path, records: list[dict]) -> None:
    for record in records:
        name = record["path"]
        if not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe artifact reference")
        if reference(root / name, root) != record:
            raise ValueError(f"Artifact hash mismatch: {name}")


def verified_json(root: Path, record: dict) -> Any:
    verify(root, [record])
    return read_json(root / record["path"])


class ArtifactReadError(ValueError):
    """Sanitized failure for the explicit read-only evidence API."""

    def __init__(self, code: str):
        self.code = code
        self.details = {"status": "invalid", "code": code}
        super().__init__(code)


def checked_reference(record: dict) -> dict:
    """Capture one strict relative path/size/SHA256 reference, without filesystem I/O."""
    if type(record) is not dict or set(record) != {"path", "sha256", "bytes"}:
        raise ArtifactReadError("invalid_reference")
    name, digest, size = record["path"], record["sha256"], record["bytes"]
    if (
        type(name) is not str
        or not name
        or name.startswith("/")
        or "\\" in name
        or "\x00" in name
        or any(p in ("", ".", "..") for p in name.split("/"))
    ):
        raise ArtifactReadError("unsafe_reference")
    if (
        type(digest) is not str
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
        or type(size) is not int
        or size < 0
    ):
        raise ArtifactReadError("invalid_reference")
    return {"path": name, "sha256": digest, "bytes": size}


def verified_bytes_once(root: Path, record: dict) -> bytes:
    """Read a regular file through no-symlink descriptors and check those exact bytes.

    This is a snapshot read, not authentication or an OS permission boundary.
    Existing verify/verified_json behavior remains unchanged.
    """
    import stat

    ref = checked_reference(record)
    directory = descriptor = None
    try:
        # Walk root ancestors too; resolve() would silently accept symlink traversal.
        parts = Path(os.path.abspath(root)).parts
        directory = os.open(parts[0], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in (*parts[1:], *ref["path"].split("/")[:-1]):
            following = os.open(
                part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory
            )
            os.close(directory)
            directory = following
        descriptor = os.open(
            ref["path"].split("/")[-1],
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory,
        )
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ArtifactReadError("not_regular_file")
        if info.st_size != ref["bytes"]:
            raise ArtifactReadError("size_mismatch")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            content = stream.read(ref["bytes"] + 1)
        if len(content) != ref["bytes"]:
            raise ArtifactReadError("size_mismatch")
        if hashlib.sha256(content).hexdigest() != ref["sha256"]:
            raise ArtifactReadError("hash_mismatch")
        return content
    except (OSError, ValueError, UnicodeError) as error:
        if isinstance(error, ArtifactReadError):
            raise
        raise ArtifactReadError("unreadable_or_unsafe_reference") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if directory is not None:
            os.close(directory)


def parse_checked_json(content: bytes) -> Any:
    """Parse captured bytes, rejecting duplicate keys and all nonfinite numbers."""
    import math

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ArtifactReadError("duplicate_json_key")
            result[key] = value
        return result

    def reject(_):
        raise ArtifactReadError("nonfinite_json")

    def finite(value):
        if type(value) is float and not math.isfinite(value):
            raise ArtifactReadError("nonfinite_json")
        if type(value) is dict:
            for item in value.values():
                finite(item)
        elif type(value) is list:
            for item in value:
                finite(item)

    try:
        value = json.loads(content, object_pairs_hook=pairs, parse_constant=reject)
        finite(value)
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        if isinstance(error, ArtifactReadError):
            raise
        raise ArtifactReadError("invalid_json") from None


def verified_json_once(root: Path, record: dict) -> Any:
    """Hash and parse the same single captured read, without a second file read."""
    return parse_checked_json(verified_bytes_once(root, record))
