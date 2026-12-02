"""Independent literal CSV expectations and private recorded-attempt boundaries."""

import hashlib
import json
from pathlib import Path

import pytest

from shadow_zoo.llm_csv_source import VisibleInput, save_recorded_attempt
from shadow_zoo.methods.generators.llm_csv import Column, CSVSpec, validate_csv
from shadow_zoo.methods.generators.llm_csv.core import canonical


def spec(rows=2, **kwargs):
    return CSVSpec((Column("id", "integer"), Column("code", "string")), rows, **kwargs)


def test_exact_integer_and_string_code_quoted_csv_and_input_bytes():
    raw = b'id,code\r\n9007199254740993,01\r\n9007199254740992," a,b\nnext "\r\n'
    result = validate_csv(raw, spec())
    assert result.rows == ((9007199254740993, "01"), (9007199254740992, " a,b\nnext "))
    assert result.observed_rows == 2 and result.duplicate_rows == 0
    assert result.status == "valid" and result.reason is None


@pytest.mark.parametrize(
    "raw,reason,count",
    [
        (b"", "missing_header", 0),
        (b"id,id\n1,01\n2,02\n", "header_mismatch", 2),
        (b"code,id\n01,1\n02,2\n", "header_mismatch", 2),
        (b"id,code\n1,01\n\n2,02\n", "row_width", 3),
        (b"id,code\n1,01,extra\n2,02\n", "row_width", 2),
        (b"id,code\n1,01\n", "row_count", 1),
        (b"id,code\n1,01\n2,02\n3,03\n", "row_count", 3),
        (b"```csv\nid,code\n1,01\n2,02\n```\n", "header_mismatch", 4),
        (b'id,code\n1,"unfinished', "csv_syntax", None),
        (b"id,code\n1,\xff", "invalid_utf8", None),
        (b"id,code\n1,\x00\n2,02\n", "nul_in_response", None),
        (b"\xef\xbb\xbfid,code\n1,01\n2,02\n", "header_mismatch", 2),
        (b"id,code\n1.0,01\n2,02\n", "invalid_integer", 2),
        (b"id,code\n 1,01\n2,02\n", "invalid_integer", 2),
    ],
)
def test_invalid_response_is_whole_attempt_failure(raw, reason, count):
    result = validate_csv(raw, spec())
    assert result.status == "invalid" and result.rows is None
    assert result.reason == reason and result.observed_rows == count
    assert result.metadata()["accepted_rows"] == 0


def test_literal_dotted_header_is_valid_but_duplicate_header_is_not():
    s = CSVSpec((Column("x", "string"), Column("x.1", "string")), 1)
    assert validate_csv(b"x,x.1\na,b\n", s).rows == (("a", "b"),)
    assert validate_csv(b"x,x\na,b\n", s).reason == "header_mismatch"


@pytest.mark.parametrize(
    "value,reason",
    [
        ("NaN", "invalid_number"),
        ("Infinity", "invalid_number"),
        ("1e999", "nonfinite_number"),
        ("1e-999", "number_underflow"),
        ("-1", "below_minimum"),
        ("3", "above_maximum"),
    ],
)
def test_numeric_support_and_storage_failures(value, reason):
    s = CSVSpec((Column("x", "number", minimum=0, maximum=2),), 1)
    result = validate_csv(f"x\n{value}\n".encode(), s)
    assert result.reason == reason and result.column == "x" and result.record_number == 2


def test_null_and_vocabulary_are_explicit_and_no_string_trimming():
    s = CSVSpec((Column("x", "string", True, vocabulary=("01", "NA", "")),), 3, null_token="NULL")
    result = validate_csv(b"x\n01\nNA\nNULL\n", s)
    assert result.rows == (("01",), ("NA",), (None,))
    assert validate_csv(b"x\n01\nNA\n 01\n", s).reason == "outside_vocabulary"
    assert validate_csv(b'x\n""\nNA\n01\n', s).rows[0] == ("",)
    assert (
        validate_csv(b"id,code\nNULL,01\n2,02\n", spec(null_token="NULL")).reason
        == "null_not_permitted"
    )


def test_duplicate_policy_preserves_or_rejects_without_dropping_rows():
    raw = b"id,code\n01,01\n1,01\n"
    keep = validate_csv(raw, spec())
    assert keep.rows == ((1, "01"), (1, "01")) and keep.duplicate_rows == 1
    reject = validate_csv(raw, spec(duplicate_policy="reject"))
    assert reject.reason == "duplicate_rows" and reject.rows is None and reject.observed_rows == 2


def test_response_byte_limit_rejects_before_parsing():
    assert validate_csv(b"id,code\n1,01\n2,02\n", spec(max_bytes=5)).reason == "response_byte_limit"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"requested_rows": True},
        {"requested_rows": 0},
        {"duplicate_policy": "drop"},
        {"columns": (Column("x", "string", True),)},
        {"columns": (Column("x", "string", vocabulary=("NULL",)),), "null_token": "NULL"},
    ],
)
def test_invalid_config_is_not_silently_adjusted(kwargs):
    fields = dict(columns=(Column("x", "string"),), requested_rows=1)
    fields.update(kwargs)
    with pytest.raises(ValueError):
        CSVSpec(**fields)


def save(root, attempt_id="try-1", response=b"id,code\n1,01\n2,02\n", **changes):
    fields = dict(
        attempt_id=attempt_id,
        spec=spec(),
        prompt=b"schema only, two rows",
        visible_inputs=(VisibleInput("schema", "schema", "fixture-owner", b"id,code"),),
        response=response,
        provider="fixture",
        model_revision="recorded-fixture-v1",
        prompt_mode="schema_only",
        call_id=None,
        generation_parameters={"temperature": 0},
        usage=None,
        wall_seconds=None,
    )
    fields.update(changes)
    return save_recorded_attempt(root, **fields)


def test_attempt_stores_exact_private_bytes_hashes_and_unknown_costs(tmp_path):
    parameters = {"temperature": 0, "seed": 8}
    envelope = b'{"text":"fixture output"}'
    target, result = save(tmp_path, generation_parameters=parameters, provider_payload=envelope)
    parameters["seed"] = 9
    request = json.loads((target / "request.json").read_bytes())
    receipt = json.loads((target / "receipt.json").read_bytes())
    assert request["generation_parameters"]["seed"] == 8
    assert (
        receipt["request_sha256"]
        == hashlib.sha256((target / "request.json").read_bytes()).hexdigest()
    )
    for field in ("raw_response", "csv", "provider_payload"):
        r = receipt[field]
        raw = (target / r["path"]).read_bytes()
        assert r["sha256"] == hashlib.sha256(raw).hexdigest() and r["bytes"] == len(raw)
    assert (target / "provider-payload.bin").read_bytes() == envelope
    assert (target / "response.bin").read_bytes() == (target / "candidate.csv").read_bytes()
    assert result.status == "valid" and receipt["validation"]["observed_rows"] == 2
    assert receipt["usage"] is receipt["call_id"] is receipt["wall_seconds"] is None
    assert not receipt["provider_called_by_adapter"] and not receipt["method_connection_approved"]
    assert not (target.stat().st_mode & 0o077)
    assert all(not (p.stat().st_mode & 0o077) for p in target.iterdir())
    assert Path(request["visible_inputs"][0]["path"]).name == "input-0.bin"


def test_failed_attempt_preserved_and_retry_requires_a_new_attempt_id(tmp_path):
    raw = b"id,code\nmalformed,01\n2,02\n"
    target, failed = save(tmp_path, response=raw)
    before = {p.name: p.read_bytes() for p in target.iterdir()}
    assert failed.reason == "invalid_integer" and failed.rows is None
    assert (target / "response.bin").read_bytes() == raw
    with pytest.raises(FileExistsError):
        save(tmp_path)
    _, valid = save(tmp_path, attempt_id="try-2")
    assert valid.status == "valid"
    assert {p.name: p.read_bytes() for p in target.iterdir()} == before


@pytest.mark.parametrize("metadata", [{1: "coerced"}, {"x": float("nan")}, {"x": (1, 2)}])
def test_non_native_or_nonfinite_metadata_fails_before_artifact_creation(tmp_path, metadata):
    with pytest.raises(ValueError):
        save(tmp_path, generation_parameters=metadata)
    assert not list(tmp_path.iterdir())


def test_cyclic_metadata_rejected_and_shared_acyclic_values_allowed():
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError):
        canonical(cycle)
    shared = [1]
    assert canonical([shared, shared]) == b"[[1],[1]]"


@pytest.mark.parametrize("name", ["../escape", "/absolute", "a/b", "", ".."])
def test_attempt_identity_cannot_escape_parent(tmp_path, name):
    with pytest.raises(ValueError):
        save(tmp_path, attempt_id=name)
    assert not list(tmp_path.iterdir())
