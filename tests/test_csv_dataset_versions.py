"""Declared CSVv2 semantics, dialect and prepare contracts over handmade inputs."""

import copy
import csv
import hashlib
import io
import json
from dataclasses import FrozenInstanceError

import pandas as pd
import pytest

from shadow_zoo.contracts import Adapter, TableSchema
from shadow_zoo.csv_reading import read_csv_v2, read_options_v2
from shadow_zoo.dataset_semantics import DatasetSemantics
from shadow_zoo.datasets import load_csv, load_csv_v2
from shadow_zoo.input_contracts import InputContractError

SCHEMA = {"columns": ["value", "code"], "numeric": ["value"], "categorical": ["code"]}


def save(root, name, value):
    content = (
        value
        if type(value) is bytes
        else json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    )
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {"path": str(path), "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def column(name, dtype, scalar, loss):
    return {
        "name": name,
        "storage_dtype": dtype,
        "scalar_kind": scalar,
        "unit": "unknown",
        "measurement_scale": "unknown",
        "vocabulary": {"policy": "unknown", "values": [], "codebook_ref": None},
        "na_values": [],
        "observation_time": {"status": "unknown", "definition": None},
        "target_loss": loss,
    }


def semantics(
    roles=("train", "test"), *, code_dtype="string", code_scalar="string", numeric_dtype="float64"
):
    cols = [
        column("value", numeric_dtype, "integer" if numeric_dtype == "int64" else "number", "mae"),
        column("code", code_dtype, code_scalar, "error"),
    ]
    na = {"keep_default_na": False, "missing": "reject"}
    return {
        "schema_version": "dataset-semantics-v1",
        "columns": cols,
        "na_policy": na,
        "source_roles": {
            role: {"columns": copy.deepcopy(cols), "na_policy": copy.deepcopy(na)} for role in roles
        },
        "identity_policy": {"policy": "numeric-rational-v2", "identity_scope": "toy-csv-v2"},
    }


def synchronize(value):
    for role in value["source_roles"]:
        value["source_roles"][role] = {
            "columns": copy.deepcopy(value["columns"]),
            "na_policy": copy.deepcopy(value["na_policy"]),
        }
    return value


def csv_bytes(
    rows,
    *,
    encoding="utf-8",
    sep=",",
    quoting=csv.QUOTE_MINIMAL,
    quotechar='"',
    doublequote=True,
    escapechar=None,
    lineterminator="\n",
    header=("value", "code"),
):
    text = io.StringIO(newline="")
    writer = csv.writer(
        text,
        delimiter=sep,
        quoting=quoting,
        quotechar=quotechar,
        doublequote=doublequote,
        escapechar=escapechar,
        lineterminator=lineterminator,
    )
    writer.writerow(header)
    writer.writerows(rows)
    return text.getvalue().encode(encoding)


def view(root, value):
    ref = save(root, "semantics.json", value)
    roles = tuple(value["source_roles"])
    return DatasetSemantics.load(
        ref,
        TableSchema.from_dict(SCHEMA),
        roles,
        role_names={role: f"{role}/declared-source" for role in roles},
    )


def options(*, code_dtype="string", numeric_dtype="float64", keep=False, code_na=None, **dialect):
    return read_options_v2(
        dialect,
        ("value", "code"),
        dtypes={"value": numeric_dtype, "code": code_dtype},
        keep_default_na=keep,
        na_values={"value": [], "code": [] if code_na is None else code_na},
        role="train/declared-source",
    )


def parsed(content, *, role="train/declared-source", **kwargs):
    return read_csv_v2(content, options(**kwargs), role=role, columns=("value", "code"))


def dataset(root, *, roles=("train", "test"), value=None, rows=None, read_options=None):
    value = semantics(roles) if value is None else value
    rows = (
        {
            "train": [[1, "01"], [2, "02"]],
            "test": [[3, "1"], [4, "unknown"]],
            "background": [[5, "01"], [6, "02"]],
        }
        if rows is None
        else rows
    )
    partitions = {}
    for role in roles:
        dialect = {} if read_options is None else read_options.get(role, {})
        content = csv_bytes(
            rows[role],
            **{
                k: v
                for k, v in dialect.items()
                if k in {"sep", "encoding", "quoting", "quotechar", "doublequote", "escapechar"}
            },
        )
        path = root / f"{role}.csv"
        path.write_bytes(content)
        partitions[role] = {
            "path": str(path),
            "source_name": f"{role}-source",
            "read_options": dialect,
        }
    return {
        "partitions": partitions,
        "schema": copy.deepcopy(SCHEMA),
        "semantics": save(root, "semantics.json", value),
    }


def error_details(error, role):
    details = error.value.details
    assert details["method"] == "csv_v2" and details["role"] == role
    return details


@pytest.mark.parametrize(
    "mode", [csv.QUOTE_MINIMAL, csv.QUOTE_ALL, csv.QUOTE_NONNUMERIC, csv.QUOTE_NONE]
)
@pytest.mark.parametrize("sep", [",", ";", "\t"])
@pytest.mark.parametrize("encoding", ["utf-8", "shift_jis"])
def test_dialect_matches_declared_lexical_values(mode, sep, encoding):
    expected = f'東京{sep}a"b\nsecond'
    raw = csv_bytes(
        [[1, expected], [2, "01"]], encoding=encoding, sep=sep, quoting=mode, escapechar="\\"
    )
    frame = parsed(raw, encoding=encoding, sep=sep, quoting=mode, escapechar="\\")
    assert frame.value.tolist() == [1.0, 2.0]
    assert frame.code.tolist() == [expected, "01"]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("double", [True, False])
def test_custom_quote_escape_and_record_terminators(newline, double):
    raw = csv_bytes(
        [[1, "a'b,first\nnext"], [2, "01"]],
        quotechar="'",
        doublequote=double,
        escapechar="\\",
        lineterminator=newline,
    )
    frame = parsed(raw, quotechar="'", doublequote=double, escapechar="\\")
    assert frame.code.tolist() == ["a'b,first\nnext", "01"]


def test_nonnumeric_unquoted_header_is_lexically_scanned_without_header_float_conversion():
    frame = parsed(b'value,code\n1,"01"\n', quoting=csv.QUOTE_NONNUMERIC)
    assert frame.columns.tolist() == ["value", "code"] and frame.code.tolist() == ["01"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_initial_bom_agrees_with_pandas_header(encoding):
    raw = (
        '\ufeff"value",code\n1,01\n'.encode("utf-8")
        if encoding == "utf-8"
        else '"value",code\n1,01\n'.encode(encoding)
    )
    frame = parsed(raw, encoding=encoding)
    assert frame.columns.tolist() == ["value", "code"] and frame.code.tolist() == ["01"]


@pytest.mark.parametrize(
    "raw,requirement",
    [
        (b"value,value\n1,2\n", "duplicate"),
        (b"value,\n1,2\n", "empty"),
        (b"value, \n1,2\n", "empty"),
        (b"value,code,extra\n1,a,2\n", "differs"),
        (b"value\n1\n", "differs"),
        (b"\n1,a\n", "nonempty"),
    ],
)
def test_raw_header_failure_precedes_pandas(tmp_path, monkeypatch, raw, requirement):
    def forbidden(*args, **kwargs):
        raise AssertionError("pandas must not be called")

    monkeypatch.setattr(pd, "read_csv", forbidden)
    with pytest.raises(InputContractError) as error:
        parsed(raw, role="test/source-b")
    details = error_details(error, "test/source-b")
    assert requirement in details["requirement"]


def test_duplicate_x_x_rejected_while_legitimate_suffix_is_preserved():
    opts = read_options_v2(
        None,
        ("x", "x.1"),
        dtypes={"x": "string", "x.1": "string"},
        keep_default_na=False,
        na_values={"x": [], "x.1": []},
        role="test",
    )
    with pytest.raises(InputContractError) as error:
        read_csv_v2(b"x,x\n01,02\n", opts, role="test", columns=("x", "x.1"))
    assert "duplicate" in error_details(error, "test")["requirement"]
    frame = read_csv_v2(b"x,x.1\n01,02\n", opts, role="test", columns=("x", "x.1"))
    assert frame.to_numpy().tolist() == [["01", "02"]]


@pytest.mark.parametrize(
    "raw,line,fields",
    [(b"value,code\n\n1,a\n", 2, 0), (b"value,code\n1,a,b\n", 2, 3), (b"value,code\n1\n", 2, 1)],
)
def test_existing_width_guard_keeps_exact_physical_role_details(raw, line, fields):
    with pytest.raises(InputContractError) as error:
        parsed(raw, role="background/source-c")
    details = error_details(error, "background/source-c")
    assert details["requirement"] == "CSV record width differs from header"
    assert details["observed"] == {"line": line, "fields": fields, "expected_fields": 2}


@pytest.mark.parametrize(
    "raw,expected",
    [
        (b"9007199254740993", 9007199254740993),
        (b"1.0", 1),
        (b"1e3", 1000),
        (b"9223372036854775807", 9223372036854775807),
        (b"-9223372036854775808", -9223372036854775808),
    ],
)
def test_explicit_integer_lexemes_retain_exact_value(raw, expected):
    frame = parsed(b"value,code\n" + raw + b",01\n", numeric_dtype="int64")
    assert str(frame.value.dtype) == "int64" and frame.value.tolist() == [expected]


@pytest.mark.parametrize(
    "raw",
    [
        b"value,code\n9007199254740993,01\n1.0,02\n",
        b"value,code\n9007199254740993.0,01\n",
        b"value,code\n9223372036854775808,01\n",
        b"value,code\n18446744073709551615,01\n",
        b"value,code\n-9223372036854775809,01\n",
        b"value,code\n1.5,01\n",
        b"value,code\n1e999999,01\n",
    ],
)
def test_declared_integer_never_silently_rounds_or_changes_storage(raw):
    with pytest.raises(InputContractError) as error:
        parsed(raw, numeric_dtype="int64", role="test/integer-source")
    error_details(error, "test/integer-source")


@pytest.mark.parametrize("token", ["NA", "?", "unknown", "01", "1", "", " "])
def test_declared_strings_remain_lexemes_without_numeric_intent_inference(token):
    frame = parsed(csv_bytes([[1, token]]))
    assert frame.code.tolist() == [token]


@pytest.mark.parametrize("mode", ["default", "explicit"])
def test_declared_na_reaches_actual_role_table_guard(tmp_path, mode):
    value = semantics()
    token = "NA" if mode == "default" else "?"
    value["na_policy"]["keep_default_na"] = mode == "default"
    if mode == "explicit":
        value["columns"][1]["na_values"] = ["?"]
    s = view(tmp_path, synchronize(value))
    frame = parsed(
        csv_bytes([[1, token]]), keep=mode == "default", code_na=[] if mode == "default" else ["?"]
    )
    with pytest.raises(InputContractError) as error:
        s.validate_frame(frame, TableSchema.from_dict(SCHEMA), "test")
    details = error_details(error, "test/declared-source")
    assert details["observed"]["column"] == "code" and "missing" in details["requirement"]


def test_nonfinite_numeric_failure_uses_csv_v2_actual_source_role(tmp_path):
    s = view(tmp_path, semantics())
    frame = parsed(b"value,code\ninf,01\n")
    with pytest.raises(InputContractError) as error:
        s.validate_frame(frame, TableSchema.from_dict(SCHEMA), "train")
    details = error_details(error, "train/declared-source")
    assert details["observed"]["column"] == "value" and "Nonfinite" in details["requirement"]


def test_unknown_meaning_has_concrete_storage_and_no_strong_claim(tmp_path):
    value = semantics()
    for c in value["columns"]:
        c["scalar_kind"] = "unknown"
    s = view(tmp_path, synchronize(value))
    frame = s.validate_frame(parsed(b"value,code\n1,01\n"), TableSchema.from_dict(SCHEMA), "train")
    assert frame.code.tolist() == ["01"]
    custody = s.custody(TableSchema.from_dict(SCHEMA))
    assert (
        custody["clinical_meaning_verified"] is False
        and custody["ordinal_measurement_verified"] is False
    )
    assert custody["target_loss_scale"]["value"]["measurement_truth"] == "unknown"
    assert custody["target_loss_scale"]["value"]["loss"] == "mae"
    assert custody["target_loss_scale"]["code"]["loss"] == "error"
    assert all(c["scalar_kind"] == "unknown" for c in custody["declaration"]["columns"])


@pytest.mark.parametrize("role", ["train", "test", "background"])
@pytest.mark.parametrize(
    "field",
    [
        "scalar_kind",
        "storage_dtype",
        "unit",
        "measurement_scale",
        "na_values",
        "observation_time",
        "target_loss",
    ],
)
def test_contradictory_role_declarations_stop_before_csv_conversion(
    tmp_path, monkeypatch, role, field
):
    value = semantics(("train", "test", "background"))
    col = value["source_roles"][role]["columns"][1]
    changes = {
        "scalar_kind": "unknown",
        "storage_dtype": "category",
        "unit": "declared-unit",
        "measurement_scale": "ordinal",
        "na_values": ["?"],
        "observation_time": {"status": "declared", "definition": "after-event"},
        "target_loss": "mae",
    }
    col[field] = changes[field]

    def forbidden(*args, **kwargs):
        raise AssertionError("no parser may run for contradictory declarations")

    monkeypatch.setattr(pd, "read_csv", forbidden)
    with pytest.raises(InputContractError) as error:
        view(tmp_path, value)
    assert error_details(error, f"{role}/declared-source")["requirement"]


def test_train_string_test_number_is_explicit_declaration_contradiction(tmp_path):
    value = semantics()
    col = value["source_roles"]["test"]["columns"][1]
    col.update(scalar_kind="number", storage_dtype="float64")
    with pytest.raises(InputContractError) as error:
        view(tmp_path, value)
    details = error_details(error, "test/declared-source")
    assert details["observed"]["column"] == "code" and "contradict" in details["requirement"]


@pytest.mark.parametrize("mode", ["string", "category"])
def test_closed_string_vocabulary_precedes_explicit_category_conversion(tmp_path, mode):
    value = semantics(code_dtype=mode)
    value["columns"][1]["vocabulary"] = {
        "policy": "closed",
        "values": ["01", "02"],
        "codebook_ref": None,
    }
    s = view(tmp_path, synchronize(value))
    frame = s.validate_frame(
        parsed(b"value,code\n1,01\n2,02\n", code_dtype=mode), TableSchema.from_dict(SCHEMA), "train"
    )
    assert frame.code.tolist() == ["01", "02"] and str(frame.code.dtype) == mode
    with pytest.raises(InputContractError) as error:
        s.validate_frame(
            parsed(b"value,code\n3,03\n", code_dtype=mode), TableSchema.from_dict(SCHEMA), "test"
        )
    assert "vocabulary" in error_details(error, "test/declared-source")["requirement"]


def attach_codebook(root, value):
    col = value["columns"][1]
    col.update(unit="declared-code-unit", measurement_scale="nominal")
    col["vocabulary"] = {"policy": "closed", "values": ["01", "02"], "codebook_ref": None}
    original = save(
        root, "original-dictionary.txt", b"Synthetic source document; not clinical truth"
    )
    book = {
        "schema_version": "dataset-column-codebook-v1",
        "column": "code",
        **{
            k: copy.deepcopy(col[k])
            for k in (
                "scalar_kind",
                "storage_dtype",
                "unit",
                "measurement_scale",
                "observation_time",
            )
        },
        "vocabulary_policy": "closed",
        "entries": [
            {"value": "01", "meaning": "toy-first"},
            {"value": "02", "meaning": "toy-second"},
        ],
        "source_refs": [original],
    }
    col["vocabulary"]["codebook_ref"] = save(root, "codebook.json", book)
    return synchronize(value), book


def test_recognized_codebook_checks_fields_actual_bytes_and_opaque_source_refs(tmp_path):
    value, _ = attach_codebook(tmp_path, semantics())
    s = view(tmp_path, value)
    assert {p.name for p in s.source_files} == {
        "semantics.json",
        "codebook.json",
        "original-dictionary.txt",
    }
    for p in s.source_files:
        assert s.source_hashes[str(p)] == hashlib.sha256(p.read_bytes()).hexdigest()
    custody = s.custody(TableSchema.from_dict(SCHEMA))
    assert custody["codebook_consistency"]["code"] == "recognized_fields_and_actual_bytes_checked"
    assert custody["meaning_authenticity"] == "declared_unverified"
    assert custody["clinical_meaning_verified"] is False


@pytest.mark.parametrize(
    "field",
    [
        "scalar_kind",
        "storage_dtype",
        "unit",
        "measurement_scale",
        "observation_time",
        "entries",
        "extra",
        "source_bytes",
    ],
)
def test_codebook_content_or_actual_original_bytes_mismatch_rejects(tmp_path, field):
    value, book = attach_codebook(tmp_path, semantics())
    if field == "entries":
        book[field][0]["value"] = "03"
    elif field == "extra":
        book["clinical_truth_verified"] = True
    elif field == "source_bytes":
        (tmp_path / "original-dictionary.txt").write_bytes(b"changed source")
    elif field == "observation_time":
        book[field] = {"status": "declared", "definition": "after-event"}
    else:
        book[field] = "incompatible"
    value["columns"][1]["vocabulary"]["codebook_ref"] = save(tmp_path, "codebook.json", book)
    with pytest.raises(InputContractError) as error:
        view(tmp_path, synchronize(value))
    error_details(error, "train/declared-source")


@pytest.mark.parametrize(
    "kind", ["duplicate_key", "nonfinite", "extra", "version", "opaque_codebook", "wrong_reference"]
)
def test_ambiguous_or_unsupported_metadata_never_silently_normalizes(tmp_path, kind):
    value = semantics()
    ref = save(tmp_path, "semantics.json", value)
    if kind == "duplicate_key":
        ref = save(tmp_path, "semantics.json", b'{"schema_version":"a","schema_version":"b"}')
    elif kind == "nonfinite":
        ref = save(tmp_path, "semantics.json", b'{"x":NaN}')
    elif kind == "extra":
        value["inferred_clinical_meaning"] = True
        ref = save(tmp_path, "semantics.json", value)
    elif kind == "version":
        value["schema_version"] = "unknown-version"
        ref = save(tmp_path, "semantics.json", value)
    elif kind == "opaque_codebook":
        value["columns"][1]["vocabulary"]["codebook_ref"] = save(
            tmp_path, "opaque.pdf", b"opaque bytes only"
        )
        ref = save(tmp_path, "semantics.json", synchronize(value))
    else:
        ref["sha256"] = "0" * 64
    with pytest.raises(InputContractError):
        DatasetSemantics.load(
            ref,
            TableSchema.from_dict(SCHEMA),
            ("train", "test"),
            role_names={"train": "train", "test": "test"},
        )


def test_semantics_snapshot_is_immutable_and_accessors_detached(tmp_path):
    value = semantics()
    s = view(tmp_path, value)
    before = s.sha256
    value["columns"][0]["unit"] = "caller-mutated"
    returned = s.as_dict()
    returned["columns"][0]["unit"] = "returned-mutated"
    hashes = s.source_hashes
    hashes.clear()
    assert s.sha256 == before and s.as_dict()["columns"][0]["unit"] == "unknown" and s.source_hashes
    with pytest.raises(FrozenInstanceError):
        s._json = b"{}"


@pytest.mark.parametrize("policy", ["legacy-json-v1", "numeric-rational-v3", "unknown"])
def test_unsupported_identity_never_falls_back_to_legacy(tmp_path, policy):
    value = semantics()
    value["identity_policy"]["policy"] = policy
    with pytest.raises(InputContractError) as error:
        view(tmp_path, value)
    assert "identity" in error_details(error, "semantics")["requirement"]


@pytest.mark.parametrize("role", ["train", "test"])
def test_declared_bad_encoding_is_bound_to_actual_csv_v2_role(role):
    raw = csv_bytes([[1, "東京"]], encoding="shift_jis")
    with pytest.raises(InputContractError) as error:
        parsed(raw, role=f"{role}/jp", encoding="utf-8")
    assert error_details(error, f"{role}/jp")["observed"]["error_type"] == "UnicodeDecodeError"


# Connection tests run only after the source/settings review and standalone
# dialect/semantics probes have been sealed for the exact candidate bytes.
@pytest.mark.parametrize("roles", [("train", "test"), ("train", "test", "background")])
@pytest.mark.parametrize("code_dtype", ["string", "category"])
def test_connection_v2_declared_storage_and_q07_literal_id_custody(tmp_path, roles, code_dtype):
    params = dataset(tmp_path, roles=roles, value=semantics(roles, code_dtype=code_dtype))
    bundle = load_csv_v2(params)
    assert bundle.partitions["train"].code.tolist() == ["01", "02"]
    assert bundle.partitions["test"].code.tolist() == ["1", "unknown"]
    assert str(bundle.partitions["train"].code.dtype) == code_dtype
    literal = (
        b'{"domain":"shadow-zoo/record-identity","identity_scope":"toy-csv-v2",'
        b'"policy":"numeric-rational-v2","schema":{"categorical":["code"],'
        b'"columns":["value","code"],"numeric":["value"]},"values":[{"denominator":"1",'
        b'"kind":"numeric-rational","numerator":"1"},{"kind":"category","type":"str","value":"01"}]}'
    )
    assert bundle.source_ids["train"][0] == hashlib.sha256(literal).hexdigest()
    assert bundle.custody["dataset_adapter"] == {"name": "csv_v2", "version": "2"}
    assert bundle.custody["identity_policy"] == {
        "policy": "numeric-rational-v2",
        "identity_scope": "toy-csv-v2",
    }
    assert bundle.custody["role_order"] == list(roles)
    for path in bundle.source_files:
        assert (
            bundle.custody["loaded_source_hashes"][str(path)]
            == hashlib.sha256(path.read_bytes()).hexdigest()
        )
    assert bundle.custody["physical_people_identity_verified"] is False


def test_connection_v2_dedup_uses_complete_records_without_dtype_promotion(tmp_path):
    rows = {"train": [[1, "01"], [2, "02"]], "test": [[1.0, "01"], [3, "03"]]}
    bundle = load_csv_v2(dataset(tmp_path, rows=rows))
    assert bundle.partitions["test"].to_numpy().tolist() == [[3.0, "03"]]
    assert bundle.custody["profiles"]["test"]["original_source_positions"] == [1]
    assert bundle.custody["record_identity"]["removed_to_retained"] == [
        {
            "removed_ref": {"role": "test", "position": 0},
            "retained_ref": {"role": "train", "position": 0},
        }
    ]


def test_connection_transport_encoding_order_can_differ_without_semantic_coercion(tmp_path):
    rows = {"train": [[1, "東京"]], "test": [[2, "大阪"]]}
    params = dataset(
        tmp_path,
        rows=rows,
        read_options={
            "train": {"encoding": "utf-8", "sep": ";"},
            "test": {"encoding": "shift_jis", "sep": "\t"},
        },
    )
    # A legitimate file order change is restored to declared schema order.
    test_path = tmp_path / "test.csv"
    test_path.write_bytes(
        csv_bytes([["大阪", 2]], encoding="shift_jis", sep="\t", header=("code", "value"))
    )
    bundle = load_csv_v2(params)
    assert bundle.partitions["test"].columns.tolist() == ["value", "code"]
    assert bundle.partitions["test"].to_numpy().tolist() == [[2.0, "大阪"]]
    assert bundle.custody["raw_headers"]["test"] == ["code", "value"]


def never_fit(*args, **kwargs):
    raise AssertionError("No generator, attack or model fit may execute in this fixture")


def prepare_config(params, target):
    return {
        "schema_version": "shadow-zoo-aia-v1",
        "task": "release_aia_row",
        "dataset": {"adapter": "csv_v2", "params": params},
        "generator": {"adapter": "declared-toy-generator", "params": {}, "outputs": ["toy"]},
        "attack": {"adapter": "declared-toy-attack", "params": {}, "outputs": ["baseline"]},
        "member_count": 2,
        "background_count": 2,
        "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
        "partition_seed": 11,
        "processing_seed": 7,
        "baseline": "baseline",
        "rare": None,
        "attribute": {"target": target, "known_columns": ["value" if target == "code" else "code"]},
        "background_source": "separate",
    }


def prepare_registry():
    from shadow_zoo.registry import default_registry

    registry = default_registry()
    registry.register("generator", Adapter("declared-toy-generator", "1", never_fit))
    registry.register("attack", Adapter("declared-toy-attack", "1", never_fit))
    return registry


def enough_rows():
    return {
        role: [[offset + i, "01" if i % 2 else "02"] for i in range(n)]
        for role, offset, n in [("train", 0, 12), ("test", 100, 6), ("background", 200, 6)]
    }


@pytest.mark.parametrize("target,loss", [("value", "mae"), ("code", "error")])
def test_connection_three_roles_prepare_plan_seal_and_resume_keep_meaning_and_loss(
    tmp_path, target, loss
):
    from shadow_zoo import artifacts
    from shadow_zoo.runner import _read_seal, _seal, prepare

    params = dataset(tmp_path, roles=("train", "test", "background"), rows=enough_rows())
    config = prepare_config(params, target)
    registry = prepare_registry()
    root = tmp_path / "new-run"
    plan = prepare(root, config, registry)
    assert plan["adapters"]["dataset"]["version"] == "2"
    meaning = plan["custody"]["dataset_semantics"]
    assert meaning["sidecar_source"]["sha256"] == params["semantics"]["sha256"]
    assert meaning["target_loss_scale"][target]["loss"] == loss
    assert meaning["target_loss_scale"][target]["measurement_truth"] == "unknown"
    assert plan["custody"]["identity_policy"]["policy"] == "numeric-rational-v2"
    assert len(plan["external_sources"]) == 4
    anchor = artifacts.read_json(root / "plan.anchor.json")
    assert artifacts.verified_json(root, anchor) == plan
    seal = _seal(
        root,
        "csv_v2-contract",
        {"semantics_sha256": meaning["semantics_sha256"], "target_loss": loss},
    )
    assert _read_seal(root, "csv_v2-contract") == {
        "semantics_sha256": meaning["semantics_sha256"],
        "target_loss": loss,
    }
    assert artifacts.verified_json(root, seal) == _read_seal(root, "csv_v2-contract")
    assert prepare(root, copy.deepcopy(config), registry) == plan


@pytest.mark.parametrize("field", ["unit", "scalar_kind", "target_loss"])
def test_connection_semantic_mismatch_fails_prepare_before_any_artifact(tmp_path, field):
    from shadow_zoo.runner import prepare

    roles = ("train", "test", "background")
    value = semantics(roles)
    col = value["source_roles"]["background"]["columns"][1]
    col[field] = {"unit": "incompatible-unit", "scalar_kind": "unknown", "target_loss": "mae"}[
        field
    ]
    params = dataset(tmp_path, roles=roles, value=value, rows=enough_rows())
    root = tmp_path / "must-not-exist"
    with pytest.raises(InputContractError) as error:
        prepare(root, prepare_config(params, "code"), prepare_registry())
    error_details(error, "background/background-source")
    assert not root.exists()


def test_connection_sidecar_or_codebook_byte_changes_stop_new_prepare_and_resume(tmp_path):
    from shadow_zoo.runner import prepare

    roles = ("train", "test", "background")
    value, _ = attach_codebook(tmp_path, semantics(roles))
    params = dataset(tmp_path, roles=roles, value=value, rows=enough_rows())
    config = prepare_config(params, "code")
    registry = prepare_registry()
    root = tmp_path / "run"
    plan = prepare(root, config, registry)
    (tmp_path / "original-dictionary.txt").write_bytes(b"changed bytes")
    with pytest.raises(ValueError, match="External dataset hash mismatch"):
        prepare(root, config, registry)
    new = tmp_path / "no-new-run"
    with pytest.raises(InputContractError):
        prepare(new, config, registry)
    assert not new.exists()
    assert plan["custody"]["dataset_semantics"]["meaning_authenticity"] == "declared_unverified"


def test_connection_legacy_csv_keeps_inferred_cross_role_kinds_and_raw_duplicate_observation(
    tmp_path,
):
    train, test = tmp_path / "train.csv", tmp_path / "test.csv"
    train.write_bytes(b"value,code\n1,01\n2,02\n")
    test.write_bytes(b"value,code\n3,unknown\n4,03\n")
    old = load_csv({"train": str(train), "test": str(test), "schema": SCHEMA})
    assert old.partitions["train"].code.tolist() == [1, 2]
    assert old.partitions["test"].code.tolist() == ["unknown", "03"]
    assert "dataset_semantics" not in old.custody
    train.write_bytes(b"x,x\n1,01\n")
    test.write_bytes(b"x,x\n2,02\n")
    schema = {"columns": ["x", "x.1"], "numeric": ["x"], "categorical": ["x.1"]}
    old = load_csv({"train": str(train), "test": str(test), "schema": schema})
    assert old.partitions["train"].columns.tolist() == ["x", "x.1"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
@pytest.mark.parametrize("dtype", ["int64", "float64", "string"])
@pytest.mark.parametrize("token", ["1\x00garbage", "1.0\x00", "\x001"])
def test_decoded_nul_field_rejected_before_pandas(monkeypatch, encoding, dtype, token):
    def forbidden(*args, **kwargs):
        raise AssertionError("NUL must reject before pandas truncation")

    monkeypatch.setattr(pd, "read_csv", forbidden)
    rows = [[1, token]] if dtype == "string" else [[token, "01"]]
    kwargs = {"numeric_dtype": "float64" if dtype == "string" else dtype}
    with pytest.raises(InputContractError) as error:
        parsed(csv_bytes(rows, encoding=encoding), encoding=encoding, **kwargs)
    details = error_details(error, "train/declared-source")
    assert details["requirement"] == "CSV decoded field contains NUL"
    assert details["observed"] == {"line": 2}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_decoded_nul_header_rejected_before_pandas(monkeypatch, encoding):
    def forbidden(*args, **kwargs):
        raise AssertionError("NUL must reject before pandas header truncation")

    monkeypatch.setattr(pd, "read_csv", forbidden)
    raw = csv_bytes([[1, "01"]], header=("value\x00suffix", "code"), encoding=encoding)
    with pytest.raises(InputContractError) as error:
        parsed(raw, encoding=encoding)
    details = error_details(error, "train/declared-source")
    assert details["requirement"] == "CSV decoded header contains NUL"
    assert details["observed"] == {}


@pytest.mark.parametrize("source", ["sidecar", "codebook"])
def test_oversized_json_integer_has_structured_actual_role(tmp_path, source):
    value = semantics()
    raw = b'{"x":' + b"9" * 5000 + b"}"
    if source == "codebook":
        value["columns"][1]["vocabulary"]["codebook_ref"] = save(tmp_path, "codebook.json", raw)
        reference = save(tmp_path, "semantics.json", synchronize(value))
        role = "train/declared-source"
    else:
        reference = save(tmp_path, "semantics.json", raw)
        role = "semantics"
    with pytest.raises(InputContractError) as error:
        DatasetSemantics.load(
            reference,
            TableSchema.from_dict(SCHEMA),
            ("train", "test"),
            role_names={"train": "train/declared-source", "test": "test/declared-source"},
        )
    details = error_details(error, role)
    assert details["requirement"] in ("invalid semantics JSON", "semantics fields differ")
