"""Exact value identity kernels; person identity and owner multisets are separate.

Q07-W01's canonical rational payload is the source contract. These functions
consume values already present in memory; they cannot recover CSV token types or
precision lost during ingestion. Payloads/bindings are private custody objects.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass

import numpy as np

from .contracts import TableSchema

RECORD_IDENTITY_POLICY = "numeric-rational-v2"
RECORD_IDENTITY_DOMAIN = "shadow-zoo/record-identity"
_NUMPY_INTEGER_TYPES = (
    np.int8,
    np.int16,
    np.int32,
    np.int64,
    np.uint8,
    np.uint16,
    np.uint32,
    np.uint64,
    np.longlong,
    np.ulonglong,
)


class RecordIdentityError(ValueError):
    """Safe structured rejection with no row values, names or identifiers."""

    def __init__(self, code: str):
        self.details = {
            "status": "input_incompatible",
            "component": "record_identity",
            "code": code,
        }
        super().__init__(f"record_identity: input_incompatible: {code}")


@dataclass(frozen=True)
class RecordIdentityPolicy:
    """Explicit value policy/scope, unrelated to M03 person ID transforms."""

    policy: str
    identity_scope: str

    def __post_init__(self) -> None:
        if type(self.policy) is not str or self.policy != RECORD_IDENTITY_POLICY:
            raise RecordIdentityError("unsupported_policy")
        if type(self.identity_scope) is not str or not self.identity_scope.strip():
            raise RecordIdentityError("invalid_identity_scope")


def canonical_json_bytes(value: dict) -> bytes:
    """Canonical JSON for internally constructed identity/custody objects."""
    try:
        return json.dumps(
            value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, OverflowError) as error:
        raise RecordIdentityError("unserializable_identity") from error


def _integer_text(value: int) -> str:
    # Do not modify the process-wide CPython int-to-string limit. Each decimal
    # chunk is small even for a legitimate native integer with >4300 digits.
    if value == 0:
        return "0"
    negative = value < 0
    value = abs(value)
    chunks = []
    while value:
        value, remainder = divmod(value, 1_000_000_000)
        chunks.append(remainder)
    text = str(chunks.pop()) + "".join(f"{chunk:09d}" for chunk in reversed(chunks))
    return "-" + text if negative else text


def native_scalar(value: object) -> int | float | str:
    """Accept only native scalars and lossless declared NumPy numeric scalars.

    Numeric object columns are allowed here to preserve native arbitrary-size
    integers. Existing CSV adapters retain their own input validation. No string
    parsing, bool conversion, subclass dispatch or extended-float rounding occurs.
    """
    kind = type(value)
    if kind is int or kind is float or kind is str:
        result = value
    elif any(kind is concrete for concrete in _NUMPY_INTEGER_TYPES):
        result = int(value)
    elif kind is np.float32 or kind is np.float64:
        result = float(value)
    else:
        raise RecordIdentityError("unsupported_scalar")
    if type(result) is float and not math.isfinite(result):
        raise RecordIdentityError("nonfinite_scalar")
    return result


def scalar_token(value: object, *, numeric: bool) -> dict:
    """Construct one tagged exact token, preserving categorical type/sign."""
    scalar = native_scalar(value)
    if numeric:
        if type(scalar) is str:
            raise RecordIdentityError("numeric_string")
        numerator, denominator = (scalar, 1) if type(scalar) is int else scalar.as_integer_ratio()
        return {
            "kind": "numeric-rational",
            "numerator": _integer_text(numerator),
            "denominator": _integer_text(denominator),
        }
    if type(scalar) is str:
        kind, text = "str", scalar
    elif type(scalar) is int:
        kind, text = "int", _integer_text(scalar)
    else:
        kind, text = "float", scalar.hex()
    return {"kind": "category", "type": kind, "value": text}


def identity_binding(schema: TableSchema, policy: RecordIdentityPolicy) -> dict:
    """Private binding shared by record IDs from the same declared value domain."""
    if type(schema) is not TableSchema or type(policy) is not RecordIdentityPolicy:
        raise RecordIdentityError("invalid_binding")
    binding = {
        "domain": RECORD_IDENTITY_DOMAIN,
        "policy": policy.policy,
        "schema": schema.as_dict(),
        "identity_scope": policy.identity_scope,
    }
    canonical_json_bytes(binding)
    return binding


def binding_sha256(schema: TableSchema, policy: RecordIdentityPolicy) -> str:
    return hashlib.sha256(canonical_json_bytes(identity_binding(schema, policy))).hexdigest()


def canonical_record_bytes(
    row: tuple | list, schema: TableSchema, policy: RecordIdentityPolicy
) -> bytes:
    """Return the exact Q07-W01 payload; never interpret row position as a person."""
    binding = identity_binding(schema, policy)
    if (type(row) is not tuple and type(row) is not list) or len(row) != len(schema.columns):
        raise RecordIdentityError("record_width")
    values = [
        scalar_token(value, numeric=column in schema.numeric)
        for column, value in zip(schema.columns, row, strict=True)
    ]
    return canonical_json_bytes({**binding, "values": values})


def record_sha256(row: tuple | list, schema: TableSchema, policy: RecordIdentityPolicy) -> str:
    return hashlib.sha256(canonical_record_bytes(row, schema, policy)).hexdigest()


def _group_record_sha256(
    record_digest: str, *, record_binding: str, group_id: str, group_scope: str
) -> str:
    """Private composite domain; no person canonicalization or authentication."""
    if any(
        type(text) is not str or len(text) != 64 or any(c not in "0123456789abcdef" for c in text)
        for text in (record_digest, record_binding)
    ):
        raise RecordIdentityError("invalid_record_digest")
    if any(type(text) is not str or not text.strip() for text in (group_id, group_scope)):
        raise RecordIdentityError("invalid_group_identity")
    payload = {
        "domain": "shadow-zoo/group-record-identity",
        "policy": RECORD_IDENTITY_POLICY,
        "record_binding_sha256": record_binding,
        "record_sha256": record_digest,
        "group_scope": group_scope,
        "group_id": group_id,
    }
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()
