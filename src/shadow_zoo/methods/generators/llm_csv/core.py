"""Schema-general parser for the Zoo-original recorded LLM CSV specification.

Numeric constraints apply to parsed native values. Strings retain every decoded
character. Duplicate detection uses parsed row equality; nothing is dropped.
This parser does not establish distribution quality, privacy, or input authority.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

VERSION = "shadow-zoo-llm-csv-v1"
_INTEGER = re.compile(r"[+-]?[0-9]+\Z")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z")


def canonical(value: object) -> bytes:
    """Stable finite JSON for explicit configuration and provenance hashes."""

    def check(item: object, ancestors: frozenset[int]) -> None:
        if item is None or type(item) in (str, bool, int):
            return
        if type(item) is float:
            if not math.isfinite(item):
                raise ValueError("Nonfinite metadata")
            return
        if type(item) not in (dict, list) or id(item) in ancestors:
            raise ValueError("Metadata must be acyclic native JSON")
        ancestors = ancestors | {id(item)}
        if type(item) is dict:
            if any(type(key) is not str for key in item):
                raise ValueError("Metadata keys must be strings")
            children = item.values()
        else:
            children = item
        for child in children:
            check(child, ancestors)

    check(value, frozenset())
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _finite_number(value: object) -> bool:
    if type(value) is int:
        return True
    return type(value) is float and math.isfinite(value)


@dataclass(frozen=True)
class Column:
    name: str
    kind: str
    nullable: bool = False
    minimum: int | float | None = None
    maximum: int | float | None = None
    vocabulary: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name or "\x00" in self.name:
            raise ValueError("Column requires a nonempty NUL-free name")
        if self.kind not in ("integer", "number", "string") or type(self.nullable) is not bool:
            raise ValueError("Unknown column kind or nullable flag")
        for bound in (self.minimum, self.maximum):
            if bound is not None and (self.kind == "string" or not _finite_number(bound)):
                raise ValueError("Bounds require finite numeric columns")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Column bounds are reversed")
        if self.vocabulary is not None:
            if (
                self.kind != "string"
                or type(self.vocabulary) is not tuple
                or not self.vocabulary
                or any(type(x) is not str or "\x00" in x for x in self.vocabulary)
                or len(set(self.vocabulary)) != len(self.vocabulary)
            ):
                raise ValueError("Vocabulary requires distinct string values")

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "nullable": self.nullable,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "vocabulary": None if self.vocabulary is None else list(self.vocabulary),
        }


@dataclass(frozen=True)
class Comparison:
    """One declared column comparison; right_kind distinguishes names and literals."""

    left: str
    operator: str
    right: str | int | float
    right_kind: str = "column"

    def __post_init__(self) -> None:
        if type(self.left) is not str or not self.left or "\x00" in self.left:
            raise ValueError("Comparison left must name a column")
        if type(self.operator) is not str or self.operator not in (
            "eq",
            "ne",
            "lt",
            "le",
            "gt",
            "ge",
        ):
            raise ValueError("Unknown comparison operator")
        if type(self.right_kind) is not str or self.right_kind not in ("column", "literal"):
            raise ValueError("right_kind must be column or literal")
        if self.right_kind == "column":
            if type(self.right) is not str or not self.right or "\x00" in self.right:
                raise ValueError("Comparison right must name a column")
        elif not (type(self.right) is str or _finite_number(self.right)):
            raise ValueError("Comparison literal must be native string or finite numeric")

    def as_dict(self) -> dict:
        return {
            "left": self.left,
            "operator": self.operator,
            "right": self.right,
            "right_kind": self.right_kind,
        }


@dataclass(frozen=True)
class RowConstraint:
    """A comparison or single-antecedent implication, applied to every parsed row."""

    name: str
    conclusion: Comparison
    antecedent: Comparison | None = None
    null_policy: str = "reject"

    def __post_init__(self) -> None:
        if type(self.name) is not str or not self.name or "\x00" in self.name:
            raise ValueError("Constraint requires a nonempty NUL-free name")
        if type(self.conclusion) is not Comparison or (
            self.antecedent is not None and type(self.antecedent) is not Comparison
        ):
            raise ValueError("Constraint predicates must be Comparison values")
        if type(self.null_policy) is not str or self.null_policy not in ("reject", "skip"):
            raise ValueError("Constraint null_policy must be reject or skip")

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "conclusion": self.conclusion.as_dict(),
            "antecedent": None if self.antecedent is None else self.antecedent.as_dict(),
            "null_policy": self.null_policy,
        }


def _check_comparison(comparison: Comparison, columns: dict[str, Column]) -> None:
    if comparison.left not in columns or (
        comparison.right_kind == "column" and comparison.right not in columns
    ):
        raise ValueError("Constraint references an unknown column")
    left = columns[comparison.left].kind
    right = (
        columns[comparison.right].kind
        if comparison.right_kind == "column"
        else "string"
        if type(comparison.right) is str
        else "number"
    )
    if (left == "string") != (right == "string"):
        raise ValueError("Constraint compares incompatible column/literal types")
    if left == "string" and comparison.operator not in ("eq", "ne"):
        raise ValueError("String constraints support only eq and ne")


def _comparison_value(comparison: Comparison, row: dict) -> bool | None:
    left = row[comparison.left]
    right = row[comparison.right] if comparison.right_kind == "column" else comparison.right
    if left is None or right is None:
        return None
    # Native Python int/float comparisons preserve arbitrary integer precision;
    # no cast, subtraction or tolerance is introduced here.
    if comparison.operator == "eq":
        return left == right
    if comparison.operator == "ne":
        return left != right
    if comparison.operator == "lt":
        return left < right
    if comparison.operator == "le":
        return left <= right
    if comparison.operator == "gt":
        return left > right
    return left >= right


@dataclass(frozen=True)
class CSVSpec:
    columns: tuple[Column, ...]
    requested_rows: int
    duplicate_policy: str = "preserve"
    null_token: str | None = None
    max_bytes: int = 8_388_608
    row_constraints: tuple[RowConstraint, ...] = ()

    def __post_init__(self) -> None:
        if (
            type(self.columns) is not tuple
            or not self.columns
            or any(type(c) is not Column for c in self.columns)
            or len({c.name for c in self.columns}) != len(self.columns)
        ):
            raise ValueError("CSV columns must be ordered, nonempty and distinct")
        if type(self.requested_rows) is not int or self.requested_rows < 1:
            raise ValueError("requested_rows must be a positive integer")
        if type(self.max_bytes) is not int or self.max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if self.duplicate_policy not in ("preserve", "reject"):
            raise ValueError("Unknown duplicate policy; no implicit deduplication")
        if self.null_token is not None and (
            type(self.null_token) is not str or "\x00" in self.null_token
        ):
            raise ValueError("null_token must be explicit NUL-free text or None")
        if any(c.nullable for c in self.columns) and self.null_token is None:
            raise ValueError("Nullable columns require an explicit null_token")
        if type(self.row_constraints) is not tuple or any(
            type(c) is not RowConstraint for c in self.row_constraints
        ):
            raise ValueError("row_constraints must be a tuple of RowConstraint values")
        if len({c.name for c in self.row_constraints}) != len(self.row_constraints):
            raise ValueError("Constraint names must be distinct")
        columns = {c.name: c for c in self.columns}
        for constraint in self.row_constraints:
            _check_comparison(constraint.conclusion, columns)
            if constraint.antecedent is not None:
                _check_comparison(constraint.antecedent, columns)
        # A token cannot simultaneously mean null and a declared category.
        if any(c.vocabulary is not None and self.null_token in c.vocabulary for c in self.columns):
            raise ValueError("null_token conflicts with the category vocabulary")

    def as_dict(self) -> dict:
        result = {
            "schema_version": VERSION,
            "columns": [c.as_dict() for c in self.columns],
            "requested_rows": self.requested_rows,
            "duplicate_policy": self.duplicate_policy,
            "null_token": self.null_token,
            "max_bytes": self.max_bytes,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
        }
        # Empty constraints preserve the exact v1 metadata and configuration hash.
        if self.row_constraints:
            result["schema_version"] = "shadow-zoo-llm-csv-v2"
            result["constraint_semantics"] = "native-comparison-implication-unknown-v1"
            result["row_constraints"] = [c.as_dict() for c in self.row_constraints]
        return result


@dataclass(frozen=True)
class Validation:
    status: str
    reason: str | None
    observed_rows: int | None
    duplicate_rows: int | None
    record_number: int | None
    column: str | None
    rows: tuple[tuple, ...] | None
    constraint: str | None = None

    def metadata(self) -> dict:
        """No row contents; this is structural validation, not quality evaluation."""
        result = {
            "status": self.status,
            "reason": self.reason,
            "observed_rows": self.observed_rows,
            "duplicate_rows": self.duplicate_rows,
            "record_number": self.record_number,
            "column": self.column,
            "accepted_rows": 0 if self.rows is None else len(self.rows),
        }
        if self.constraint is not None:
            result["constraint"] = self.constraint
        return result


def _scalar(token: str, column: Column, spec: CSVSpec):
    if spec.null_token is not None and token == spec.null_token:
        if not column.nullable:
            raise ValueError("null_not_permitted")
        return None
    if column.kind == "string":
        if column.vocabulary is not None and token not in column.vocabulary:
            raise ValueError("outside_vocabulary")
        return token
    if column.kind == "integer":
        if not _INTEGER.fullmatch(token):
            raise ValueError("invalid_integer")
        try:
            value = int(token)
        except ValueError as error:
            raise ValueError("integer_conversion_limit") from error
    else:
        if not _NUMBER.fullmatch(token):
            raise ValueError("invalid_number")
        try:
            decimal = Decimal(token)
            value = float(decimal)
        except (InvalidOperation, OverflowError, ValueError) as error:
            raise ValueError("invalid_number") from error
        if not math.isfinite(value):
            raise ValueError("nonfinite_number")
        if decimal != 0 and value == 0:
            raise ValueError("number_underflow")
    if column.minimum is not None and value < column.minimum:
        raise ValueError("below_minimum")
    if column.maximum is not None and value > column.maximum:
        raise ValueError("above_maximum")
    return value


def validate_csv(raw: bytes, spec: CSVSpec) -> Validation:
    """Validate one whole response as CSV; preserve bytes and every accepted row.

    Code fences, commentary, malformed rows and wrong row counts are failures.
    No retries, extraction, whitespace trimming, row deletion or model calls occur.
    """
    if type(raw) is not bytes or type(spec) is not CSVSpec:
        raise TypeError("Expected immutable response bytes and a CSVSpec")

    def fail(reason, count=None, record=None, column=None, duplicates=None, constraint=None):
        return Validation("invalid", reason, count, duplicates, record, column, None, constraint)

    if len(raw) > spec.max_bytes:
        return fail("response_byte_limit")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return fail("invalid_utf8")
    if "\x00" in text:
        return fail("nul_in_response")
    reader = csv.reader(io.StringIO(text, newline=""), dialect="excel", strict=True)
    try:
        records = list(reader)
    except csv.Error:
        return fail("csv_syntax")
    if not records:
        return fail("missing_header", 0)
    count = len(records) - 1
    if records[0] != [c.name for c in spec.columns]:
        return fail("header_mismatch", count, 1)
    parsed = []
    for number, row in enumerate(records[1:], 2):
        if len(row) != len(spec.columns):
            return fail("row_width", count, number)
        values = []
        for token, column in zip(row, spec.columns, strict=True):
            try:
                values.append(_scalar(token, column, spec))
            except ValueError as error:
                return fail(str(error), count, number, column.name)
        if spec.row_constraints:
            named_row = dict(zip((c.name for c in spec.columns), values, strict=True))
            for constraint in spec.row_constraints:
                antecedent = (
                    True
                    if constraint.antecedent is None
                    else _comparison_value(constraint.antecedent, named_row)
                )
                # False antecedents satisfy the implication even with a null conclusion.
                outcome = (
                    True
                    if antecedent is False
                    else None
                    if antecedent is None
                    else _comparison_value(constraint.conclusion, named_row)
                )
                if outcome is False or (outcome is None and constraint.null_policy == "reject"):
                    reason = "row_constraint_failed" if outcome is False else "row_constraint_null"
                    return fail(reason, count, number, constraint=constraint.name)
        parsed.append(tuple(values))
    duplicates = len(parsed) - len(set(parsed))
    if count != spec.requested_rows:
        return fail("row_count", count, duplicates=duplicates)
    if duplicates and spec.duplicate_policy == "reject":
        return fail("duplicate_rows", count, duplicates=duplicates)
    return Validation("valid", None, count, duplicates, None, None, tuple(parsed))
