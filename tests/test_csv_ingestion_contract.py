"""Measured pandas2.3.3 expectations for the existing CSV and table contracts.

This is a version-pinned observation table, not a parser repair or csv_v2 entry.
Raw duplicate headers remain an explicitly reproduced legacy acceptance.
"""

import hashlib
import io
import warnings

import pandas as pd
import pytest

from shadow_zoo.contracts import TableSchema
from shadow_zoo.csv_reading import read_csv, read_options
from shadow_zoo.datasets import load_csv
from shadow_zoo.input_contracts import InputContractError, validate_table

SCHEMA = TableSchema(("value", "code"), ("value",), ("code",))
TOKENS = ("NA", "", '""', "?", "01", "unknown", "None", "N", " ", "1.5", "inf", "nan")
# Each row follows TOKENS exactly.  text preserves CSV spelling (quoted empty
# becomes empty); missing is pandas NA, integer/decimal/infinity are numbers;
# error is a reader-level dtype conversion error.  Numeric schema checking is
# a separate stage and cannot be inferred from whether parsing succeeded.
PARSE_EXPECTATIONS = {
    ("infer", False): (
        "text",
        "text",
        "text",
        "text",
        "integer",
        "text",
        "text",
        "text",
        "text",
        "decimal",
        "infinity",
        "text",
    ),
    ("infer", True): (
        "missing",
        "missing",
        "missing",
        "text",
        "integer",
        "text",
        "missing",
        "text",
        "text",
        "decimal",
        "infinity",
        "missing",
    ),
    ("int64", False): (
        "error",
        "error",
        "error",
        "error",
        "integer",
        "error",
        "error",
        "error",
        "error",
        "error",
        "error",
        "error",
    ),
    ("int64", True): (
        "error",
        "error",
        "error",
        "error",
        "integer",
        "error",
        "error",
        "error",
        "error",
        "error",
        "error",
        "error",
    ),
    ("float64", False): (
        "error",
        "error",
        "error",
        "error",
        "integer",
        "error",
        "error",
        "error",
        "error",
        "decimal",
        "infinity",
        "error",
    ),
    ("float64", True): (
        "missing",
        "missing",
        "missing",
        "error",
        "integer",
        "error",
        "missing",
        "error",
        "error",
        "decimal",
        "infinity",
        "missing",
    ),
    ("str", False): ("text",) * 12,
    ("str", True): (
        "missing",
        "missing",
        "missing",
        "text",
        "text",
        "text",
        "missing",
        "text",
        "text",
        "text",
        "text",
        "missing",
    ),
    ("string", False): ("text",) * 12,
    ("string", True): (
        "missing",
        "missing",
        "missing",
        "text",
        "text",
        "text",
        "missing",
        "text",
        "text",
        "text",
        "text",
        "missing",
    ),
    ("category", False): ("text",) * 12,
    ("category", True): (
        "missing",
        "missing",
        "missing",
        "text",
        "text",
        "text",
        "missing",
        "text",
        "text",
        "text",
        "text",
        "missing",
    ),
}
TOKEN_CASES = [
    (dtype, keep, token, outcome)
    for (dtype, keep), outcomes in PARSE_EXPECTATIONS.items()
    for token, outcome in zip(TOKENS, outcomes, strict=True)
]


def _params(tmp_path, *, train, test, schema=SCHEMA, options=None):
    for split, content in (("train", train), ("test", test)):
        (tmp_path / f"{split}.csv").write_bytes(content)
    return {
        "train": str(tmp_path / "train.csv"),
        "test": str(tmp_path / "test.csv"),
        "schema": schema.as_dict(),
        "read_options": options or {},
    }


def _error(error, *, method, role, requirement, observed):
    assert error.details == {
        "status": "input_incompatible",
        "method": method,
        "role": role,
        "requirement": requirement,
        "observed": observed,
    }


@pytest.mark.parametrize("kind", ["numeric", "categorical"])
@pytest.mark.parametrize("encoding", ["utf-8", "shift_jis"])
@pytest.mark.parametrize("dtype,keep,token,outcome", TOKEN_CASES)
def test_pinned_token_dtype_expectation_table(kind, encoding, dtype, keep, token, outcome):
    assert pd.__version__ == "2.3.3"
    column = "value" if kind == "numeric" else "code"
    text = (
        f"value,code\n{token},a\n2,b\n" if kind == "numeric" else f"value,code\n1,{token}\n2,02\n"
    )
    declarations = {} if dtype == "infer" else {"dtype": {column: dtype}}
    options = read_options(
        {"keep_default_na": keep, "encoding": encoding, **declarations}, SCHEMA.columns
    )
    with warnings.catch_warnings(record=True) as reported:
        warnings.simplefilter("always")
        if outcome == "error":
            with pytest.raises(InputContractError) as caught:
                read_csv(text.encode(encoding), options, role="train")
            _error(
                caught.value,
                method="csv",
                role="train",
                requirement="CSV parsing failed under declared read_options",
                observed={"error_type": "ValueError", "declared_dtypes": {column: dtype}},
            )
        else:
            frame = read_csv(text.encode(encoding), options, role="train")
    if dtype == "int64" and token == "inf":
        assert [(w.category.__name__, str(w.message)) for w in reported] == [
            ("RuntimeWarning", "invalid value encountered in cast")
        ]
    else:
        assert not reported
    if outcome == "error":
        return
    expected_dtype = {
        "infer": "object" if outcome == "text" else "int64" if outcome == "integer" else "float64",
        "str": "object",
    }.get(dtype, dtype)
    assert list(frame.columns) == ["value", "code"]
    assert frame.index.tolist() == [0, 1]
    assert str(frame[column].dtype) == expected_dtype
    first = list(frame[column])[0]
    if outcome == "missing":
        assert pd.isna(first)
        assert type(first).__name__ == ("NAType" if dtype == "string" else "float")
    elif outcome == "text":
        assert type(first) is str
        assert first == ("" if token == '""' else token)
        assert list(frame[column])[1] == ("2" if kind == "numeric" else "02")
    else:
        assert type(first) is (int if expected_dtype == "int64" else float)
        assert first == {"integer": 1, "decimal": 1.5, "infinity": float("inf")}[outcome]
        assert list(frame[column])[1] == 2
    requirement = (
        (
            "Nonfinite numeric values or missing values are unsupported"
            if kind == "numeric"
            else "missing values are unsupported"
        )
        if outcome == "missing"
        else "requires a real numeric dtype"
        if kind == "numeric" and expected_dtype not in {"int64", "float64"}
        else (
            "Nonfinite visible numeric value" if kind == "numeric" else "Invalid categorical value"
        )
        if outcome == "infinity"
        else None
    )
    if requirement is None:
        validate_table(frame, SCHEMA)
    else:
        with pytest.raises(InputContractError) as caught:
            validate_table(frame, SCHEMA)
        _error(
            caught.value,
            method="table",
            role="visible",
            requirement=requirement,
            observed={"column": column, "dtype": expected_dtype, "rows": 2},
        )


@pytest.mark.parametrize("encoding", ["utf-8", "shift_jis"])
@pytest.mark.parametrize("order", [("value", "code"), ("code", "value")])
def test_unicode_column_order_and_actual_source_bytes(tmp_path, encoding, order):
    def data(offset):
        rows = [{"value": str(offset + i), "code": code} for i, code in [(1, "東京"), (2, "大阪")]]
        return (
            ",".join(order) + "\n" + "".join(",".join(row[c] for c in order) + "\n" for row in rows)
        ).encode(encoding)

    train, test = data(0), data(10)
    bundle = load_csv(
        _params(
            tmp_path,
            train=train,
            test=test,
            options={"encoding": encoding, "dtype": {"value": "float64", "code": "string"}},
        )
    )
    # Parsed input order can differ, but the adapter emits declared schema order.
    assert read_csv(
        train, read_options({"encoding": encoding}, SCHEMA.columns), role="train"
    ).columns.tolist() == list(order)
    assert bundle.partitions["train"].columns.tolist() == list(SCHEMA.columns)
    assert bundle.partitions["train"].code.tolist() == ["東京", "大阪"]
    assert bundle.partitions["test"].value.tolist() == [11.0, 12.0]
    assert bundle.custody["loaded_source_hashes"] == {
        str((tmp_path / "train.csv").resolve()): hashlib.sha256(train).hexdigest(),
        str((tmp_path / "test.csv").resolve()): hashlib.sha256(test).hexdigest(),
    }
    assert bundle.custody["read_options"]["on_bad_lines"] == "error"
    assert bundle.custody["read_options"]["skip_blank_lines"] is False


@pytest.mark.parametrize("raw_header", ["x,x", "x,x.1"])
def test_raw_duplicate_and_legitimate_suffix_are_same_legacy_parsed_names(tmp_path, raw_header):
    schema = TableSchema(("x", "x.1"), ("x", "x.1"), ())
    train, test = f"{raw_header}\n1,2\n3,4\n".encode(), f"{raw_header}\n5,6\n7,8\n".encode()
    frame = read_csv(train, read_options({}, schema.columns), role="train")
    assert frame.columns.tolist() == ["x", "x.1"]
    bundle = load_csv(_params(tmp_path, train=train, test=test, schema=schema))
    assert bundle.partitions["train"].to_numpy().tolist() == [[1, 2], [3, 4]]
    assert bundle.custody["profiles"]["train"]["original_source_positions"] == [0, 1]
    mismatched = TableSchema(("x", "y"), ("x", "y"), ())
    with pytest.raises(InputContractError) as caught:
        validate_table(frame, mismatched)
    _error(
        caught.value,
        method="table",
        role="visible",
        requirement="Visible schema has missing or extra columns/values",
        observed={"rows": 2, "columns": ["x", "x.1"], "expected_columns": ["x", "y"]},
    )


@pytest.mark.parametrize("bad_split", ["train", "test"])
def test_wrong_encoding_reports_actual_reader_split(tmp_path, bad_split):
    good, bad = b"value,code\n1,a\n2,b\n", "value,code\n3,あ\n4,い\n".encode("shift_jis")
    params = _params(
        tmp_path,
        train=bad if bad_split == "train" else good,
        test=bad if bad_split == "test" else good,
    )
    with pytest.raises(InputContractError) as caught:
        load_csv(params)
    _error(
        caught.value,
        method="csv",
        role=bad_split,
        requirement="CSV parsing failed under declared read_options",
        observed={"error_type": "UnicodeDecodeError", "declared_dtypes": {}},
    )


@pytest.mark.parametrize("bad_split", ["train", "test"])
@pytest.mark.parametrize(
    "content,requirement,dtype",
    [
        (b"value,code\nunknown,a\n2,b\n", "requires a real numeric dtype", "object"),
        (b"value,code\ninf,a\n2,b\n", "Nonfinite visible numeric value", "float64"),
        (
            b"value,code\nNA,a\n2,b\n",
            "Nonfinite numeric values or missing values are unsupported",
            "float64",
        ),
    ],
)
def test_downstream_numeric_errors_keep_default_visible_role(
    tmp_path, bad_split, content, requirement, dtype
):
    good = b"value,code\n11,c\n12,d\n"
    with pytest.raises(InputContractError) as caught:
        load_csv(
            _params(
                tmp_path,
                train=content if bad_split == "train" else good,
                test=content if bad_split == "test" else good,
            )
        )
    _error(
        caught.value,
        method="table",
        role="visible",
        requirement=requirement,
        observed={"column": "value", "dtype": dtype, "rows": 2},
    )
    assert "split" not in caught.value.details
    assert "line" not in caught.value.details["observed"]


@pytest.mark.parametrize("keep", [False, True])
def test_string_na_via_adapter_is_literal_or_visible_rejection(tmp_path, keep):
    params = _params(
        tmp_path,
        train=b"value,code\n1,NA\n2,b\n",
        test=b"value,code\n3,c\n4,d\n",
        options={"keep_default_na": keep, "dtype": {"code": "string"}},
    )
    if keep:
        with pytest.raises(InputContractError) as caught:
            load_csv(params)
        _error(
            caught.value,
            method="table",
            role="visible",
            requirement="missing values are unsupported",
            observed={"column": "code", "dtype": "string", "rows": 2},
        )
    else:
        assert load_csv(params).partitions["train"].code.tolist() == ["NA", "b"]


@pytest.mark.parametrize(
    "content,line,fields",
    [
        (b"value,code\n\n1,a\n", 2, 0),
        (b"value,code\n1,a\n\n2,b\n", 3, 0),
        (b"value,code\n1,a\n2,b,c\n", 3, 3),
        (b"value,code\n1,a,b\n2,c\n", 2, 3),
        (b"value,code\n1\n", 2, 1),
        (b"value,code\n1,a,\n", 2, 3),
    ],
)
@pytest.mark.parametrize("role", ["train", "test"])
def test_current_logical_width_preflight_rejects_before_pandas(content, line, fields, role):
    options = read_options({}, SCHEMA.columns)
    assert options["on_bad_lines"] == "error" and options["skip_blank_lines"] is False
    with pytest.raises(InputContractError) as caught:
        read_csv(content, options, role=role)
    _error(
        caught.value,
        method="csv",
        role=role,
        requirement="CSV record width differs from header",
        observed={"line": line, "fields": fields, "expected_fields": 2},
    )


def test_blank_lines_distinguish_physical_lines_and_parsed_positions():
    content = b"value,code\n1,a\n\n2,b\n"
    skipped = pd.read_csv(io.BytesIO(content))
    retained = pd.read_csv(io.BytesIO(content), skip_blank_lines=False)
    assert skipped.index.tolist() == [0, 1] and skipped.value.tolist() == [1, 2]
    assert retained.index.tolist() == [0, 1, 2]
    assert retained.index[retained.value.isna()].tolist() == [1]
    # Physical blank line3 maps to parsed position1 only in the direct no-skip
    # pandas reference. Zoo preflight rejects physical line3, above.
    with pytest.raises(InputContractError) as caught:
        validate_table(retained, SCHEMA)
    _error(
        caught.value,
        method="table",
        role="visible",
        requirement="Nonfinite numeric values or missing values are unsupported",
        observed={"column": "value", "dtype": "float64", "rows": 3},
    )


def test_multiline_records_dedup_positions_are_not_physical_lines(tmp_path):
    train = b'value,code\n1,"a\nb"\n1,"a\nb"\n2,c\n'
    test = b"value,code\n11,d\n12,e\n"
    bundle = load_csv(_params(tmp_path, train=train, test=test))
    assert bundle.partitions["train"].to_dict("list") == {"value": [1, 2], "code": ["a\nb", "c"]}
    assert bundle.custody["profiles"]["train"] == {
        "raw_rows": 3,
        "retained_rows": 2,
        "removed_exact_records": 1,
        "original_source_positions": [0, 2],
    }
    # Parsed records0,1,2 span physical lines2-3,4-5,6. The stored[0,2]
    # positions are neither physical line numbers nor raw byte offsets.


@pytest.mark.parametrize("token", ["?", "unknown", "NA"])
def test_explicit_na_values_only_marks_declared_token(token):
    content = f"value,code\n1,{token}\n2,b\n".encode()
    frame = read_csv(
        content,
        read_options(
            {"keep_default_na": False, "dtype": {"code": "string"}, "na_values": ["?"]},
            SCHEMA.columns,
        ),
        role="train",
    )
    if token == "?":
        assert frame.code.isna().tolist() == [True, False]
        with pytest.raises(InputContractError) as caught:
            validate_table(frame, SCHEMA)
        _error(
            caught.value,
            method="table",
            role="visible",
            requirement="missing values are unsupported",
            observed={"column": "code", "dtype": "string", "rows": 2},
        )
    else:
        validate_table(frame, SCHEMA)
        assert frame.code.tolist() == [token, "b"]


def test_existing_options_do_not_allow_overriding_error_or_blank_line_policy():
    for key, value in [("on_bad_lines", "skip"), ("skip_blank_lines", True)]:
        with pytest.raises(InputContractError) as caught:
            read_options({key: value}, SCHEMA.columns)
        _error(
            caught.value,
            method="csv",
            role="reader",
            requirement="unsupported read_options",
            observed={},
        )
    frame = pd.DataFrame({"value": [1.0, 2.0], "code": [None, "a"]})
    with pytest.raises(InputContractError) as caught:
        validate_table(frame, SCHEMA)
    _error(
        caught.value,
        method="table",
        role="visible",
        requirement="missing values are unsupported",
        observed={"column": "code", "dtype": "object", "rows": 2},
    )


def test_quoted_physical_blank_line_is_not_an_empty_logical_record():
    frame = read_csv(
        b'value,code\n1,"a\n\nb"\n2,c\n', read_options({}, SCHEMA.columns), role="train"
    )
    validate_table(frame, SCHEMA)
    assert frame.code.tolist() == ["a\n\nb", "c"]
    assert frame.index.tolist() == [0, 1]


def test_pandas_error_option_alone_does_not_prevent_first_row_index_inference():
    content = b"value,code\n9,1,2\n"
    reference = pd.read_csv(io.BytesIO(content), on_bad_lines="error")
    assert reference.index.tolist() == [9]
    assert reference.to_numpy().tolist() == [[1, 2]]
    with pytest.raises(InputContractError) as caught:
        read_csv(content, read_options({}, SCHEMA.columns), role="test")
    _error(
        caught.value,
        method="csv",
        role="test",
        requirement="CSV record width differs from header",
        observed={"line": 2, "fields": 3, "expected_fields": 2},
    )


@pytest.mark.parametrize("code_dtype", [None, "string"])
def test_legacy_role_crossing_scalar_inference_is_observed_not_v2_guard(tmp_path, code_dtype):
    options = {} if code_dtype is None else {"dtype": {"code": code_dtype}}
    bundle = load_csv(
        _params(
            tmp_path,
            train=b"value,code\n1,01\n2,02\n",
            test=b"value,code\n3,unknown\n4,03\n",
            options=options,
        )
    )
    train, test = bundle.partitions["train"], bundle.partitions["test"]
    if code_dtype is None:
        assert str(train.code.dtype) == "int64"
        assert train.code.tolist() == [1, 2]
        assert str(test.code.dtype) == "object"
        assert test.code.tolist() == ["unknown", "03"]
    else:
        assert str(train.code.dtype) == str(test.code.dtype) == "string"
        assert train.code.tolist() == ["01", "02"]
        assert test.code.tolist() == ["unknown", "03"]
