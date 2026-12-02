"""Versioned declared column meanings for csv_v2, without inferred authenticity.

This is a Cup/Zoo-original contract. Storage and dictionary consistency can be
checked; CSV tokens, names and file hashes cannot authenticate measurement,
clinical meaning, observation timing, person identity or source scalar intent.
Unknown semantic fields remain unknown even when concrete storage is required.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .contracts import TableSchema
from .input_contracts import InputContractError, validate_table
from .record_identity import (
    RecordIdentityError,
    RecordIdentityPolicy,
    canonical_json_bytes,
    native_scalar,
    scalar_token,
)

SEMANTICS_VERSION = "dataset-semantics-v1"
CODEBOOK_VERSION = "dataset-column-codebook-v1"
_COLUMN_FIELDS = {
    "name",
    "scalar_kind",
    "storage_dtype",
    "unit",
    "measurement_scale",
    "vocabulary",
    "na_values",
    "observation_time",
    "target_loss",
}


def _fail(role: str, requirement: str, **details) -> None:
    raise InputContractError("csv_v2", role, requirement, **details)


def _fields(value: object, fields: set[str], role: str, name: str) -> None:
    if type(value) is not dict or set(value) != fields:
        _fail(role, "semantics fields differ", field=name)


def _snapshot(value: object, role: str) -> tuple[bytes, object]:
    def capture(item, ancestors):
        if item is None or type(item) in (str, bool, int):
            return item
        if type(item) is float:
            if not math.isfinite(item):
                _fail(role, "semantics requires finite native JSON")
            return item
        if type(item) not in (dict, list) or id(item) in ancestors:
            _fail(role, "semantics requires acyclic native JSON")
        ancestors = ancestors | {id(item)}
        if type(item) is list:
            return [capture(x, ancestors) for x in item]
        if any(type(k) is not str for k in item):
            _fail(role, "semantics requires string JSON keys")
        return {k: capture(v, ancestors) for k, v in item.items()}

    captured = capture(value, set())
    try:
        raw = json.dumps(
            captured, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (UnicodeError, ValueError) as error:
        raise InputContractError("csv_v2", role, "semantics JSON cannot be encoded") from error
    return raw, json.loads(raw)


def _parse(content: bytes, role: str) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                _fail(role, "duplicate semantics JSON field", field=key)
            result[key] = value
        return result

    try:
        value = json.loads(
            content,
            object_pairs_hook=pairs,
            parse_constant=lambda _: _fail(role, "nonfinite semantics JSON"),
        )
    except InputContractError:
        raise
    except ValueError as error:
        raise InputContractError("csv_v2", role, "invalid semantics JSON") from error
    return _snapshot(value, role)[1]


def _text(value: object, role: str, name: str) -> None:
    if type(value) is not str or not value.strip():
        _fail(role, "semantics requires explicit text or unknown", field=name)


def _reference(value: object, role: str) -> None:
    _fields(value, {"path", "sha256", "bytes"}, role, "reference")
    _text(value["path"], role, "reference.path")
    if "\x00" in value["path"] or type(value["bytes"]) is not int or value["bytes"] < 0:
        _fail(role, "invalid source reference")
    digest = value["sha256"]
    if (
        type(digest) is not str
        or len(digest) != 64
        or any(c not in "0123456789abcdef" for c in digest)
    ):
        _fail(role, "invalid source reference digest")


def _read(value: dict, base: Path, role: str, captured: dict[Path, bytes]) -> tuple[Path, bytes]:
    _reference(value, role)
    path = (base / value["path"]).resolve()
    if path in captured:
        content = captured[path]
    else:
        try:
            content = path.read_bytes()
        except OSError as error:
            raise InputContractError("csv_v2", role, "declared source unavailable") from error
    if len(content) != value["bytes"] or hashlib.sha256(content).hexdigest() != value["sha256"]:
        _fail(role, "declared source bytes differ from reference")
    captured[path] = content
    return path, content


def _observation(value: object, role: str, column: str) -> None:
    _fields(value, {"status", "definition"}, role, "observation_time")
    if value["status"] == "unknown":
        if value["definition"] is not None:
            _fail(role, "unknown observation time has a definition", column=column)
    elif value["status"] == "declared":
        _text(value["definition"], role, "observation_time.definition")
    else:
        _fail(role, "unsupported observation time status", column=column)


def _value(value: object, column: dict, schema: TableSchema, role: str) -> bytes:
    try:
        scalar = native_scalar(value)
    except RecordIdentityError as error:
        raise InputContractError(
            "csv_v2", role, "invalid typed vocabulary value", column=column["name"]
        ) from error
    dtype = column["storage_dtype"]
    if (
        (dtype in ("string", "category") and type(scalar) is not str)
        or (dtype == "int64" and (type(scalar) is not int or not -(2**63) <= scalar < 2**63))
        or (dtype == "float64" and type(scalar) is not float)
    ):
        _fail(role, "vocabulary scalar differs from storage declaration", column=column["name"])
    return canonical_json_bytes(scalar_token(scalar, numeric=column["name"] in schema.numeric))


def _column(value: dict, schema: TableSchema, role: str) -> None:
    _fields(value, _COLUMN_FIELDS, role, "column")
    name = value["name"]
    if type(name) is not str or name not in schema.columns:
        _fail(role, "undeclared semantic column")
    scalar, dtype = value["scalar_kind"], value["storage_dtype"]
    if scalar not in ("string", "integer", "number", "unknown") or dtype not in (
        "string",
        "category",
        "int64",
        "float64",
    ):
        _fail(role, "unsupported scalar or storage declaration", column=name)
    if (
        (scalar == "string" and dtype not in ("string", "category"))
        or (scalar == "integer" and dtype != "int64")
        or (scalar == "number" and dtype not in ("int64", "float64"))
        or (name in schema.numeric and dtype not in ("int64", "float64"))
    ):
        _fail(role, "scalar/storage/schema declarations contradict", column=name)
    _text(value["unit"], role, "unit")
    if value["measurement_scale"] not in ("unknown", "nominal", "ordinal", "interval", "ratio"):
        _fail(role, "unsupported measurement scale", column=name)
    _observation(value["observation_time"], role, name)
    if value["target_loss"] != ("mae" if name in schema.numeric else "error"):
        _fail(role, "target loss differs from schema scoring scale", column=name)
    nas = value["na_values"]
    if type(nas) is not list or any(type(x) is not str for x in nas) or len(set(nas)) != len(nas):
        _fail(role, "invalid column NA tokens", column=name)
    vocab = value["vocabulary"]
    _fields(vocab, {"policy", "values", "codebook_ref"}, role, "vocabulary")
    if (
        vocab["policy"] not in ("unknown", "unrestricted", "closed")
        or type(vocab["values"]) is not list
    ):
        _fail(role, "unsupported vocabulary policy", column=name)
    if (vocab["policy"] == "closed") != bool(vocab["values"]):
        _fail(role, "vocabulary values contradict policy", column=name)
    tokens = [_value(v, value, schema, role) for v in vocab["values"]]
    if len(set(tokens)) != len(tokens):
        _fail(role, "duplicate typed vocabulary values", column=name)
    if vocab["codebook_ref"] is not None:
        _reference(vocab["codebook_ref"], role)


def _na_policy(value: object, role: str) -> None:
    _fields(value, {"keep_default_na", "missing"}, role, "na_policy")
    if type(value["keep_default_na"]) is not bool or value["missing"] != "reject":
        _fail(role, "unsupported NA policy")


def _declarations(
    value: dict, schema: TableSchema, roles: tuple[str, ...], role_names: dict
) -> None:
    _fields(
        value,
        {"schema_version", "columns", "na_policy", "source_roles", "identity_policy"},
        "semantics",
        "semantics",
    )
    if value["schema_version"] != SEMANTICS_VERSION:
        _fail("semantics", "unsupported semantics version")
    if type(value["columns"]) is not list or [
        c.get("name") if type(c) is dict else None for c in value["columns"]
    ] != list(schema.columns):
        _fail("semantics", "ordered semantic columns differ from schema")
    for column in value["columns"]:
        _column(column, schema, "semantics")
    _na_policy(value["na_policy"], "semantics")
    identity = value["identity_policy"]
    _fields(identity, {"policy", "identity_scope"}, "semantics", "identity_policy")
    try:
        RecordIdentityPolicy(**identity)
    except (ValueError, TypeError) as error:
        raise InputContractError(
            "csv_v2", "semantics", "unsupported explicit identity policy"
        ) from error
    if type(value["source_roles"]) is not dict or set(value["source_roles"]) != set(roles):
        _fail("semantics", "semantic source roles differ from actual sources")
    for role in roles:
        name = role_names[role]
        declared = value["source_roles"][role]
        _fields(declared, {"columns", "na_policy"}, name, "source_role")
        _na_policy(declared["na_policy"], name)
        if type(declared["columns"]) is not list or len(declared["columns"]) != len(
            value["columns"]
        ):
            _fail(name, "role semantic columns differ")
        for expected, actual in zip(value["columns"], declared["columns"], strict=True):
            _column(actual, schema, name)
            if actual != expected:
                differing = [key for key in expected if actual[key] != expected[key]]
                _fail(
                    name,
                    "role column semantics contradict dataset declaration",
                    column=expected["name"],
                    fields=differing,
                )
        if declared["na_policy"] != value["na_policy"]:
            _fail(name, "role NA policy contradicts dataset declaration")


def _codebook(
    ref: dict, column: dict, schema: TableSchema, base: Path, role: str, captured: dict[Path, bytes]
) -> None:
    path, content = _read(ref, base, role, captured)
    book = _parse(content, role)
    _fields(
        book,
        {
            "schema_version",
            "column",
            "scalar_kind",
            "storage_dtype",
            "unit",
            "measurement_scale",
            "observation_time",
            "vocabulary_policy",
            "entries",
            "source_refs",
        },
        role,
        "codebook",
    )
    if book["schema_version"] != CODEBOOK_VERSION or book["column"] != column["name"]:
        _fail(role, "codebook version or column differs", column=column["name"])
    for key in ("scalar_kind", "storage_dtype", "unit", "measurement_scale", "observation_time"):
        if book[key] != column[key]:
            _fail(
                role,
                "codebook column meaning differs from declaration",
                column=column["name"],
                field=key,
            )
    if (
        book["vocabulary_policy"] != column["vocabulary"]["policy"]
        or type(book["entries"]) is not list
    ):
        _fail(role, "codebook vocabulary policy differs", column=column["name"])
    values = []
    for entry in book["entries"]:
        _fields(entry, {"value", "meaning"}, role, "codebook.entry")
        _text(entry["meaning"], role, "codebook.entry.meaning")
        values.append(_value(entry["value"], column, schema, role))
    if values != [_value(v, column, schema, role) for v in column["vocabulary"]["values"]]:
        _fail(role, "typed codebook values differ from declaration", column=column["name"])
    if type(book["source_refs"]) is not list:
        _fail(role, "invalid codebook source references")
    for source in book["source_refs"]:
        # Original documents are byte references only, not automatically read as
        # authenticated clinical dictionaries or executable transformation code.
        _read(source, path.parent, role, captured)


@dataclass(frozen=True, init=False)
class DatasetSemantics:
    """One immutable declared view; all mutable accessors return fresh copies."""

    _json: bytes = field(repr=False)
    _role_names: bytes = field(repr=False)
    _files: tuple[Path, ...] = field(repr=False)
    _hashes: bytes = field(repr=False)
    _reference: bytes = field(repr=False)

    @classmethod
    def load(
        cls,
        reference: dict,
        schema: TableSchema,
        roles: tuple[str, ...],
        *,
        role_names: dict[str, str],
    ) -> DatasetSemantics:
        captured = {}
        reference = _snapshot(reference, "semantics")[1]
        path, content = _read(reference, Path.cwd(), "semantics", captured)
        raw, value = _snapshot(_parse(content, "semantics"), "semantics")
        names_raw, names = _snapshot(role_names, "semantics")
        if (
            type(names) is not dict
            or set(names) != set(roles)
            or any(type(x) is not str or not x for x in names.values())
        ):
            _fail("semantics", "actual source role names differ")
        _declarations(value, schema, roles, names)
        for role in roles:
            for column in value["source_roles"][role]["columns"]:
                book = column["vocabulary"]["codebook_ref"]
                if book is not None:
                    _codebook(book, column, schema, path.parent, names[role], captured)
        instance = object.__new__(cls)
        for key, item in {
            "_json": raw,
            "_role_names": names_raw,
            "_files": tuple(captured),
            "_hashes": canonical_json_bytes(
                {str(p): hashlib.sha256(b).hexdigest() for p, b in captured.items()}
            ),
            "_reference": canonical_json_bytes(
                {
                    "path": str(path),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "bytes": len(content),
                }
            ),
        }.items():
            object.__setattr__(instance, key, item)
        return instance

    def as_dict(self) -> dict:
        return json.loads(self._json)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self._json).hexdigest()

    @property
    def source_files(self) -> tuple[Path, ...]:
        return self._files

    @property
    def source_hashes(self) -> dict:
        return json.loads(self._hashes)

    @property
    def identity_policy(self) -> RecordIdentityPolicy:
        return RecordIdentityPolicy(**self.as_dict()["identity_policy"])

    def parser_declarations(self) -> dict:
        value = self.as_dict()
        return {
            "dtypes": {c["name"]: c["storage_dtype"] for c in value["columns"]},
            "keep_default_na": value["na_policy"]["keep_default_na"],
            "na_values": {c["name"]: c["na_values"] for c in value["columns"]},
        }

    def validate_frame(self, frame: pd.DataFrame, schema: TableSchema, role: str) -> pd.DataFrame:
        name = json.loads(self._role_names)[role]
        value = self.as_dict()
        captured = frame.copy(deep=True)
        validate_table(captured, schema, method="csv_v2", role=name)
        for column in value["columns"]:
            series = captured[column["name"]]
            expected_dtype = (
                "string" if column["storage_dtype"] == "category" else column["storage_dtype"]
            )
            if str(series.dtype) != expected_dtype:
                _fail(
                    name,
                    "observed storage differs from role declaration",
                    column=column["name"],
                    dtype=str(series.dtype),
                    declared_dtype=column["storage_dtype"],
                )
            vocab = column["vocabulary"]
            allowed = {_value(v, column, schema, name) for v in vocab["values"]}
            if vocab["policy"] == "closed" and any(
                _value(v, column, schema, name) not in allowed for v in series
            ):
                _fail(
                    name,
                    "observed value is outside declared vocabulary",
                    column=column["name"],
                    dtype=str(series.dtype),
                    rows=len(series),
                )
            if column["storage_dtype"] == "category":
                captured[column["name"]] = series.astype("category")
        validate_table(captured, schema, method="csv_v2", role=name)
        return captured.loc[:, schema.columns].copy()

    def custody(self, schema: TableSchema) -> dict:
        value = self.as_dict()
        targets = {
            c["name"]: {
                "kind": "numeric" if c["name"] in schema.numeric else "categorical",
                "loss": c["target_loss"],
                "unit": c["unit"],
                "measurement_scale": c["measurement_scale"],
                "normalization": "none",
                "measurement_truth": "unknown"
                if c["measurement_scale"] == "unknown" or c["unit"] == "unknown"
                else "declared_unverified",
            }
            for c in value["columns"]
        }
        return {
            "schema_version": SEMANTICS_VERSION,
            "sidecar_source": json.loads(self._reference),
            "semantics_sha256": self.sha256,
            "declaration": value,
            "target_loss_scale": targets,
            "source_role_names": json.loads(self._role_names),
            "meaning_authenticity": "declared_unverified",
            "clinical_meaning_verified": False,
            "ordinal_measurement_verified": False,
            "codebook_consistency": {
                c["name"]: "not_provided"
                if c["vocabulary"]["codebook_ref"] is None
                else "recognized_fields_and_actual_bytes_checked"
                for c in value["columns"]
            },
            "opaque_codebook_source_documents": "reference_bytes_only",
            "scalar_intent": "explicit_declaration_not_authenticated_by_lexemes",
            "storage_conversions": [
                {
                    "column": c["name"],
                    "from": "string",
                    "to": "category",
                    "stage": "after_vocabulary_validation",
                }
                for c in value["columns"]
                if c["storage_dtype"] == "category"
            ],
            "integer_ingestion": "declared_int64_exact_lexeme_and_storage_checks",
            "float_ingestion": "declared_pandas_binary64_not_exact_raw_decimal_identity",
        }
