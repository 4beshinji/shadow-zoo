"""Independent exact-value and custody regressions for Q07-W02's opt-in API."""

from __future__ import annotations

import hashlib
import io
import json
import math
import struct
from dataclasses import FrozenInstanceError
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from shadow_zoo.contracts import TableSchema
from shadow_zoo.dataset_identity import deduplicate_v2, record_hashes_v2
from shadow_zoo.datasets import deduplicate, record_hashes
from shadow_zoo.record_identity import (
    RecordIdentityError,
    RecordIdentityPolicy,
    _group_record_sha256,
    canonical_record_bytes,
    record_sha256,
    scalar_token,
)

NUMERIC = TableSchema(("x",), ("x",), ())
CATEGORY = TableSchema(("x",), (), ("x",))
POLICY = RecordIdentityPolicy("numeric-rational-v2", "fixture-complete-record")


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def _expected_bytes(values, schema=NUMERIC, scope="fixture-complete-record"):
    return _json(
        {
            "domain": "shadow-zoo/record-identity",
            "identity_scope": scope,
            "policy": "numeric-rational-v2",
            "schema": schema.as_dict(),
            "values": values,
        }
    )


def _ratio_from_ieee(value):
    """Independent binary64 bit decomposition, never float.as_integer_ratio."""
    bits = struct.unpack(">Q", struct.pack(">d", value))[0]
    exponent = (bits >> 52) & 0x7FF
    mantissa = bits & ((1 << 52) - 1)
    if exponent:
        mantissa += 1 << 52
    power = (exponent - 1023 - 52) if exponent else -1074
    numerator = mantissa * (-1 if bits >> 63 else 1)
    denominator = 1
    if power < 0:
        denominator <<= -power
    else:
        numerator <<= power
    gcd = math.gcd(numerator, denominator)
    return numerator // gcd, denominator // gcd


@pytest.mark.parametrize(
    "value",
    [
        0,
        1,
        -1,
        2**53 + 1,
        -(2**53 + 1),
        2**127 + 37,
        0.0,
        -0.0,
        1.0,
        -1.0,
        0.5,
        0.1,
        -0.1,
        float.fromhex("0x0.0000000000001p-1022"),
        float.fromhex("0x1.fffffffffffffp+1023"),
        np.int8(-7),
        np.uint64(2**64 - 1),
        np.float32(0.1),
        np.float64(-0.5),
    ],
)
def test_exact_numeric_payload_matches_independent_integer_ieee_oracle(value):
    number = int(value) if isinstance(value, (int, np.integer)) else float(value)
    numerator, denominator = (number, 1) if type(number) is int else _ratio_from_ieee(number)
    expected = _expected_bytes(
        [
            {
                "kind": "numeric-rational",
                "numerator": str(numerator),
                "denominator": str(denominator),
            }
        ]
    )
    assert canonical_record_bytes([value], NUMERIC, POLICY) == expected
    assert record_sha256([value], NUMERIC, POLICY) == hashlib.sha256(expected).hexdigest()


def test_literal_canonical_bytes_match_accepted_q07_decision():
    policy = RecordIdentityPolicy(
        "numeric-rational-v2", "complete-normalized-record/corpus-example-v1"
    )
    literal = (
        b'{"domain":"shadow-zoo/record-identity","identity_scope":"complete-normalized-record/'
        b'corpus-example-v1","policy":"numeric-rational-v2","schema":{"categorical":[],"columns":'
        b'["x"],"numeric":["x"]},"values":[{"denominator":"1","kind":"numeric-rational",'
        b'"numerator":"1"}]}'
    )
    assert canonical_record_bytes([1], NUMERIC, policy) == literal


@pytest.mark.parametrize(
    "values,classes",
    [
        ([1, 1.0], 1),
        ([0, 0.0, -0.0], 1),
        ([2**53 + 1, float(2**53), 2**53], 2),
        ([1, 1.0, 0, 0.0, -0.0, 2**53 + 1, float(2**53), 0.5, 0.1], 6),
    ],
)
def test_expected_numeric_equivalence_classes(values, classes):
    ids = {record_sha256([value], NUMERIC, POLICY) for value in values}
    assert len(ids) == classes


def test_arbitrary_native_integer_does_not_depend_on_process_digit_limit():
    value = 10**6000
    for signed, prefix in [(value, ""), (-value, "-")]:
        actual = json.loads(canonical_record_bytes([signed], NUMERIC, POLICY))
        assert actual["values"] == [
            {
                "kind": "numeric-rational",
                "numerator": prefix + "1" + "0" * 6000,
                "denominator": "1",
            }
        ]
        assert scalar_token(signed, numeric=False)["value"] == prefix + "1" + "0" * 6000


@pytest.mark.parametrize(
    "value,tag,text",
    [
        ("01", "str", "01"),
        ("1", "str", "1"),
        (" 1", "str", " 1"),
        ("1 ", "str", "1 "),
        ("é", "str", "é"),
        ("e\u0301", "str", "e\u0301"),
        (1, "int", "1"),
        (np.int64(1), "int", "1"),
        (1.0, "float", "0x1.0000000000000p+0"),
        (np.float32(0.5), "float", "0x1.0000000000000p-1"),
        (0.0, "float", "0x0.0p+0"),
        (-0.0, "float", "-0x0.0p+0"),
    ],
)
def test_category_exact_type_value_unicode_and_signed_zero(value, tag, text):
    expected = _expected_bytes([{"kind": "category", "type": tag, "value": text}], CATEGORY)
    assert canonical_record_bytes([value], CATEGORY, POLICY) == expected


def test_all_eight_documentary_category_classes_stay_distinct():
    values = ["01", "1", 1, 1.0, " 1", "1 ", 0.0, -0.0]
    assert len({record_sha256([v], CATEGORY, POLICY) for v in values}) == 8


class _IntSubclass(int):
    pass


class _FloatSubclass(float):
    pass


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        np.bool_(True),
        None,
        pd.NA,
        complex(1),
        Decimal("1"),
        Fraction(1),
        np.float16(1),
        np.longdouble(1),
        np.str_("x"),
        _IntSubclass(1),
        _FloatSubclass(1),
        {"secret": "raw-value"},
        [1],
        object(),
        pd.Timestamp("2020-01-01"),
    ],
)
@pytest.mark.parametrize("schema", [NUMERIC, CATEGORY])
def test_unsupported_scalar_types_are_structured_rejections_without_data(value, schema):
    with pytest.raises(RecordIdentityError) as caught:
        canonical_record_bytes([value], schema, POLICY)
    assert caught.value.details == {
        "status": "input_incompatible",
        "component": "record_identity",
        "code": "unsupported_scalar",
    }
    assert "raw-value" not in str(caught.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf"), np.float32("inf")])
@pytest.mark.parametrize("schema", [NUMERIC, CATEGORY])
def test_nonfinite_is_rejected_in_both_column_kinds(value, schema):
    with pytest.raises(RecordIdentityError, match="nonfinite_scalar"):
        canonical_record_bytes([value], schema, POLICY)


def test_numeric_strings_are_never_parsed_and_unencodable_unicode_is_explicit():
    with pytest.raises(RecordIdentityError, match="numeric_string"):
        canonical_record_bytes(["01"], NUMERIC, POLICY)
    with pytest.raises(RecordIdentityError, match="unserializable_identity"):
        canonical_record_bytes(["\ud800"], CATEGORY, POLICY)


@pytest.mark.parametrize(
    "policy,scope",
    [
        ("legacy-json-v1", "scope"),
        ("numeric-rational-v3", "scope"),
        (True, "scope"),
        ("numeric-rational-v2", ""),
        ("numeric-rational-v2", " "),
        ("numeric-rational-v2", 4),
    ],
)
def test_policy_requires_explicit_supported_version_and_scope(policy, scope):
    with pytest.raises(RecordIdentityError):
        RecordIdentityPolicy(policy, scope)


def test_policy_is_immutable_and_bound_ids_reject_other_schema_scope_and_legacy_policy():
    batch = record_hashes_v2(pd.DataFrame({"x": [1]}), NUMERIC, POLICY)
    batch.require_binding(NUMERIC, POLICY)
    for schema, policy in [
        (CATEGORY, POLICY),
        (TableSchema(("y",), ("y",), ()), POLICY),
        (NUMERIC, RecordIdentityPolicy("numeric-rational-v2", "other-scope")),
    ]:
        with pytest.raises(RecordIdentityError, match="identity_binding_mismatch"):
            batch.require_binding(schema, policy)
    with pytest.raises(FrozenInstanceError):
        POLICY.identity_scope = "modified"
    changed = batch.private_binding
    changed["identity_scope"] = "modified"
    assert batch.private_binding["identity_scope"] == "fixture-complete-record"
    with pytest.raises(RecordIdentityError):
        record_hashes_v2(pd.DataFrame({"x": [1]}), NUMERIC, "legacy-json-v1")


def test_schema_column_order_classification_and_names_are_part_of_domain():
    first = TableSchema(("a", "b"), ("a", "b"), ())
    second = TableSchema(("b", "a"), ("b", "a"), ())
    third = TableSchema(("a", "b"), ("a",), ("b",))
    ids = [record_sha256([1, 1], schema, POLICY) for schema in [first, second, third]]
    assert len(set(ids)) == 3
    frame = pd.DataFrame({"b": [2], "a": [1]})
    batch = record_hashes_v2(frame, first, POLICY)
    assert batch.digests == (record_sha256([1, 2], first, POLICY),)


@pytest.mark.parametrize(
    "frame",
    [
        None,
        [],
        ["legacy-hex"],
        pd.DataFrame({"x": []}),
        pd.DataFrame({"y": [1]}),
        pd.DataFrame([[1, 2]], columns=["x", "x"]),
        pd.DataFrame({"x": [1], "y": [2]}),
    ],
)
def test_invalid_tables_and_raw_legacy_ids_are_not_accepted(frame):
    with pytest.raises(RecordIdentityError, match="invalid_visible_table"):
        record_hashes_v2(frame, NUMERIC, POLICY)


@pytest.mark.parametrize("row", [[], [1, 2], "1", {"x": 1}])
def test_record_shape_is_explicit(row):
    with pytest.raises(RecordIdentityError, match="record_width"):
        canonical_record_bytes(row, NUMERIC, POLICY)


def test_exact_object_numbers_are_kept_but_category_string_number_mixture_is_rejected():
    frame = pd.DataFrame({"x": pd.Series([2**53 + 1, float(2**53), 1, 1.0], dtype=object)})
    batch = record_hashes_v2(frame, NUMERIC, POLICY)
    assert batch.digests[0] != batch.digests[1]
    assert batch.digests[2] == batch.digests[3]
    with pytest.raises(RecordIdentityError, match="mixed_category_kinds"):
        record_hashes_v2(pd.DataFrame({"x": ["1", 1]}), CATEGORY, POLICY)
    category = record_hashes_v2(
        pd.DataFrame({"x": pd.Series([1, 1.0], dtype=object)}), CATEGORY, POLICY
    )
    assert category.digests[0] != category.digests[1]


def test_observed_dtype_coercion_is_not_claimed_recoverable():
    frame = pd.read_csv(io.BytesIO(b"x\n9007199254740993\n9007199254740992.0\n"))
    assert frame.x.dtype == np.dtype("float64")
    assert (
        record_hashes_v2(frame, NUMERIC, POLICY).digests[0]
        == record_hashes_v2(frame, NUMERIC, POLICY).digests[1]
    )


def _roles_fixture():
    return {
        role: pd.DataFrame({"x": values})
        for role, values in {
            "train": ["a", "c"],
            "test": ["a", "b", "e"],
            "background": ["a", "b", "d"],
        }.items()
    }


@pytest.mark.parametrize(
    "order,expected,removed",
    [
        (
            ("train", "test", "background"),
            {"train": ["a", "c"], "test": ["b", "e"], "background": ["d"]},
            [
                {
                    "removed_ref": {"role": "test", "position": 0},
                    "retained_ref": {"role": "train", "position": 0},
                },
                {
                    "removed_ref": {"role": "background", "position": 0},
                    "retained_ref": {"role": "train", "position": 0},
                },
                {
                    "removed_ref": {"role": "background", "position": 1},
                    "retained_ref": {"role": "test", "position": 1},
                },
            ],
        ),
        (
            ("background", "test", "train"),
            {"background": ["a", "b", "d"], "test": ["e"], "train": ["c"]},
            [
                {
                    "removed_ref": {"role": "test", "position": 0},
                    "retained_ref": {"role": "background", "position": 0},
                },
                {
                    "removed_ref": {"role": "test", "position": 1},
                    "retained_ref": {"role": "background", "position": 1},
                },
                {
                    "removed_ref": {"role": "train", "position": 0},
                    "retained_ref": {"role": "background", "position": 0},
                },
            ],
        ),
    ],
)
def test_declared_role_priority_overrides_dict_order_with_exact_private_references(
    order, expected, removed
):
    inputs = _roles_fixture()
    result = deduplicate_v2(inputs, CATEGORY, POLICY, role_order=order)
    assert {role: frame.x.tolist() for role, frame in result.partitions.items()} == expected
    assert result.private_diagnostics["removed_to_retained"] == removed
    assert result.public_summary()["totals"] == {
        "raw_rows": 8,
        "retained_rows": 5,
        "removed_rows": 3,
    }
    assert list(result.partitions) == list(order)


def test_90_10_changes_observed_frequency_and_keeps_positions_without_invented_people():
    frame = pd.DataFrame({"x": ["a"] * 90 + ["b"] * 10})
    result = deduplicate_v2({"train": frame}, CATEGORY, POLICY, role_order=["train"])
    profile = result.private_diagnostics["profiles"]["train"]
    assert profile == {
        "raw_rows": 100,
        "retained_rows": 2,
        "removed_rows": 98,
        "original_source_positions": [0, 90],
    }
    assert len(result.private_diagnostics["removed_to_retained"]) == 98
    assert result.private_diagnostics["physical_people_identity_verified"] is False
    assert result.private_diagnostics["event_identity_verified"] is False


@pytest.mark.parametrize(
    "order", [[], ["train", "train"], ["train"], ["train", "test", "missing"], [True], "train"]
)
def test_role_order_requires_exact_complete_unique_declaration(order):
    with pytest.raises(RecordIdentityError, match="invalid_role_order"):
        deduplicate_v2(
            {"train": pd.DataFrame({"x": [1]}), "test": pd.DataFrame({"x": [2]})},
            NUMERIC,
            POLICY,
            role_order=order,
        )


def test_all_rows_removed_fails_without_mutation_or_substitute():
    inputs = {role: pd.DataFrame({"x": [1, 1.0]}) for role in ["train", "test"]}
    originals = {role: frame.copy(deep=True) for role, frame in inputs.items()}
    with pytest.raises(RecordIdentityError) as caught:
        deduplicate_v2(inputs, NUMERIC, POLICY, role_order=["train", "test"])
    assert caught.value.details["status"] == "input_incompatible"
    assert caught.value.details["code"] == "all_rows_removed"
    for role in inputs:
        assert_frame_equal(inputs[role], originals[role])


def test_group_composite_keeps_different_entities_and_removes_same_group_same_value():
    frame = pd.DataFrame({"x": ["a", "a", "a", "b"]})
    result = deduplicate_v2(
        {"train": frame},
        CATEGORY,
        POLICY,
        role_order=["train"],
        group_ids={"train": ["p", "p", "q", "p"]},
        group_scope="issuer/period-v1",
    )
    assert result.partitions["train"].x.tolist() == ["a", "a", "b"]
    assert result.group_ids == {"train": ["p", "q", "p"]}
    assert result.private_diagnostics["profiles"]["train"]["original_source_positions"] == [0, 2, 3]
    assert result.private_diagnostics["removed_to_retained"] == [
        {
            "removed_ref": {"role": "train", "position": 1},
            "retained_ref": {"role": "train", "position": 0},
        }
    ]
    assert len(set(result.source_ids["train"])) == 3
    # Manual composite bytes, not a second call to the same group helper.
    batch = record_hashes_v2(frame.iloc[:1], CATEGORY, POLICY)
    composite = _json(
        {
            "domain": "shadow-zoo/group-record-identity",
            "policy": "numeric-rational-v2",
            "record_binding_sha256": batch.binding_sha256,
            "record_sha256": batch.digests[0],
            "group_id": "p",
            "group_scope": "issuer/period-v1",
        }
    )
    assert result.source_ids["train"][0] == hashlib.sha256(composite).hexdigest()
    assert result.source_ids["train"][0] != _group_record_sha256(
        batch.digests[0],
        record_binding=batch.binding_sha256,
        group_id="p",
        group_scope="other-scope",
    )


@pytest.mark.parametrize(
    "groups,scope,code",
    [
        (None, "orphan", "group_scope_without_roster"),
        ({"train": ["p"]}, None, "invalid_group_scope_or_roster"),
        ({"train": []}, "scope", "group_row_alignment"),
        ({"train": [" "]}, "scope", "invalid_group_identity"),
        ({"train": [1]}, "scope", "invalid_group_identity"),
        ({"other": ["p"]}, "scope", "invalid_group_scope_or_roster"),
    ],
)
def test_group_roster_and_scope_are_explicit(groups, scope, code):
    with pytest.raises(RecordIdentityError, match=code):
        deduplicate_v2(
            {"train": pd.DataFrame({"x": [1]})},
            NUMERIC,
            POLICY,
            role_order=["train"],
            group_ids=groups,
            group_scope=scope,
        )


def test_group_cross_role_reuse_is_rejected_while_different_groups_equal_values_remain():
    parts = {role: pd.DataFrame({"x": [1]}) for role in ["train", "test"]}
    with pytest.raises(RecordIdentityError, match="group_crosses_roles"):
        deduplicate_v2(
            parts,
            NUMERIC,
            POLICY,
            role_order=["train", "test"],
            group_ids={"train": ["p"], "test": ["p"]},
            group_scope="scope",
        )
    result = deduplicate_v2(
        parts,
        NUMERIC,
        POLICY,
        role_order=["train", "test"],
        group_ids={"train": ["p"], "test": ["q"]},
        group_scope="scope",
    )
    assert result.public_summary()["totals"] == {
        "raw_rows": 2,
        "retained_rows": 2,
        "removed_rows": 0,
    }


def test_projection_uses_original_bound_ids_without_rehashing_projected_equal_values():
    schema = TableSchema(("age", "occupation"), ("age",), ("occupation",))
    frame = pd.DataFrame({"age": [30, 30], "occupation": ["A", "B"]})
    result = deduplicate_v2({"train": frame}, schema, POLICY, role_order=["train"])
    projected = result.partitions["train"][["age"]]
    assert projected.age.tolist() == [30, 30]
    assert len(set(result.source_ids["train"])) == 2
    original = record_hashes_v2(frame, schema, POLICY)
    with pytest.raises(RecordIdentityError, match="identity_binding_mismatch"):
        original.require_binding(TableSchema(("age",), ("age",), ()), POLICY)


def test_result_capture_and_public_whitelist_exclude_all_private_values_ids_names_and_refs():
    schema = TableSchema(("secret-column-sentinel",), (), ("secret-column-sentinel",))
    policy = RecordIdentityPolicy("numeric-rational-v2", "secret-scope-sentinel")
    frame = pd.DataFrame({"secret-column-sentinel": ["secret-value-sentinel"] * 2})
    groups = {"secret-role-sentinel": ["secret-group-sentinel"] * 2}
    result = deduplicate_v2(
        {"secret-role-sentinel": frame},
        schema,
        policy,
        role_order=["secret-role-sentinel"],
        group_ids=groups,
        group_scope="secret-group-scope-sentinel",
    )
    before = result.public_summary()
    rendered = json.dumps(before)
    for forbidden in [
        "secret-",
        "position",
        "original_source",
        "removed_ref",
        *result.source_ids["secret-role-sentinel"],
    ]:
        assert forbidden not in rendered
    assert set(before) == {
        "schema_version",
        "policy",
        "identity_binding_sha256",
        "dedup_binding_sha256",
        "totals",
        "roles",
        "physical_people_identity_verified",
        "event_identity_verified",
    }
    frame.iloc[0, 0] = "caller-mutated"
    groups["secret-role-sentinel"][0] = "caller-mutated"
    exposed = result.partitions
    exposed["secret-role-sentinel"].iloc[0, 0] = "accessor-mutated"
    result.source_ids["secret-role-sentinel"].append("modified")
    result.private_diagnostics["profiles"].clear()
    before["roles"][0]["raw_rows"] = -1
    assert result.public_summary()["roles"][0]["raw_rows"] == 2
    assert result.partitions["secret-role-sentinel"].iloc[0, 0] == "secret-value-sentinel"
    assert result.group_ids == {"secret-role-sentinel": ["secret-group-sentinel"]}
    assert "secret-" not in repr(result)


def test_legacy_hashes_frames_profiles_and_source_policy_are_unchanged():
    parts = {"train": pd.DataFrame({"x": [1, 1]}), "test": pd.DataFrame({"x": [1.0, 2.0]})}
    ids_before = {role: record_hashes(frame, NUMERIC) for role, frame in parts.items()}
    expected = {
        "train": [hashlib.sha256(b"[1]").hexdigest()] * 2,
        "test": [hashlib.sha256(b"[1.0]").hexdigest(), hashlib.sha256(b"[2.0]").hexdigest()],
    }
    assert ids_before == expected
    legacy = deduplicate(parts, NUMERIC, (), "legacy-fixture")
    assert legacy.partitions["test"].x.tolist() == [1.0, 2.0]
    modern = deduplicate_v2(parts, NUMERIC, POLICY, role_order=["train", "test"])
    assert modern.partitions["test"].x.tolist() == [2.0]
    assert {role: record_hashes(frame, NUMERIC) for role, frame in parts.items()} == ids_before
    assert legacy.source_ids == {"train": expected["train"][:1], "test": expected["test"]}
    assert legacy.custody["deduplication"] == "normalized_complete_record_across_source_partitions"


def test_duplicate_external_index_is_not_an_identity_or_position_key():
    frame = pd.DataFrame({"x": [1, 1.0, 2]}, index=[99, 99, -4])
    result = deduplicate_v2({"train": frame}, NUMERIC, POLICY, role_order=["train"])
    assert result.partitions["train"].index.tolist() == [0, 1]
    assert result.private_diagnostics["profiles"]["train"]["original_source_positions"] == [0, 2]
    assert result.private_diagnostics["removed_to_retained"] == [
        {
            "removed_ref": {"role": "train", "position": 1},
            "retained_ref": {"role": "train", "position": 0},
        }
    ]
    assert frame.index.tolist() == [99, 99, -4]


def test_exact_group_labels_are_not_person_canonicalized():
    frame = pd.DataFrame({"x": [1, 1, 1, 1]})
    result = deduplicate_v2(
        {"train": frame},
        NUMERIC,
        POLICY,
        role_order=["train"],
        group_ids={"train": ["01", "1", " 1", "1 "]},
        group_scope="raw-label-scope",
    )
    assert result.group_ids == {"train": ["01", "1", " 1", "1 "]}
    assert result.public_summary()["totals"]["retained_rows"] == 4


@pytest.mark.parametrize("group,scope", [("\ud800", "s"), ("g", "\ud800")])
def test_group_unicode_encoding_failure_is_structured(group, scope):
    with pytest.raises(RecordIdentityError, match="unserializable_identity"):
        deduplicate_v2(
            {"train": pd.DataFrame({"x": [1]})},
            NUMERIC,
            POLICY,
            role_order=["train"],
            group_ids={"train": [group]},
            group_scope=scope,
        )


def test_numpy_nullable_numeric_and_category_inputs_preserve_observed_values():
    numeric = pd.DataFrame({"x": pd.Series([1, 2], dtype="Int64")})
    batch = record_hashes_v2(numeric, NUMERIC, POLICY)
    assert batch.digests == tuple(record_sha256([v], NUMERIC, POLICY) for v in [1, 2])
    categories = pd.DataFrame({"x": pd.Series(["01", "1"], dtype="category")})
    categorical = record_hashes_v2(categories, CATEGORY, POLICY)
    assert categorical.digests[0] != categorical.digests[1]
    with pytest.raises(RecordIdentityError, match="unsupported_scalar"):
        record_hashes_v2(pd.DataFrame({"x": pd.Series([1, pd.NA], dtype="Int64")}), NUMERIC, POLICY)


class _WrongNumpyInteger(np.int64):
    conversion_calls = 0

    def __int__(self):
        type(self).conversion_calls += 1
        return 777


@pytest.mark.parametrize("schema", [NUMERIC, CATEGORY])
def test_numpy_integer_subclass_is_rejected_without_running_overridden_conversion(schema):
    _WrongNumpyInteger.conversion_calls = 0
    with pytest.raises(RecordIdentityError, match="unsupported_scalar"):
        canonical_record_bytes([_WrongNumpyInteger(1)], schema, POLICY)
    assert _WrongNumpyInteger.conversion_calls == 0


@pytest.mark.parametrize(
    "scalar_type",
    [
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
    ],
)
def test_known_concrete_numpy_integer_types_keep_exact_native_value(scalar_type):
    assert canonical_record_bytes([scalar_type(1)], NUMERIC, POLICY) == _expected_bytes(
        [
            {
                "kind": "numeric-rational",
                "numerator": "1",
                "denominator": "1",
            }
        ]
    )


class _ChangingFrame(pd.DataFrame):
    reads = 0

    @property
    def _constructor(self):
        return _ChangingFrame

    def __getitem__(self, key):
        result = super().__getitem__(key).copy(deep=True)
        type(self).reads += 1
        if key == "x":
            self.loc[1, "x"] = 1
        return result


@pytest.mark.parametrize("entry", ["batch", "dedup"])
def test_dataframe_subclass_hooks_are_rejected_before_inspection_or_mutation(entry):
    frame = _ChangingFrame({"x": ["a", "b"]})
    _ChangingFrame.reads = 0
    with pytest.raises(RecordIdentityError, match="invalid_visible_table"):
        if entry == "batch":
            record_hashes_v2(frame, CATEGORY, POLICY)
        else:
            deduplicate_v2({"train": frame}, CATEGORY, POLICY, role_order=["train"])
    assert _ChangingFrame.reads == 0
    assert frame.to_numpy().tolist() == [["a"], ["b"]]


def test_plain_dataframe_capture_is_same_validated_rows_used_for_hashing(monkeypatch):
    from shadow_zoo import dataset_identity as view

    live = pd.DataFrame({"x": ["a", "b"]})
    original = view.record_sha256
    calls = []

    def mutate_live_after_capture(row, schema, policy):
        calls.append(row)
        live.iloc[1, 0] = 1
        return original(row, schema, policy)

    monkeypatch.setattr(view, "record_sha256", mutate_live_after_capture)
    batch = view.record_hashes_v2(live, CATEGORY, POLICY)
    assert calls == [("a",), ("b",)]
    expected = tuple(
        hashlib.sha256(
            _expected_bytes(
                [
                    {"kind": "category", "type": "str", "value": value},
                ],
                CATEGORY,
            )
        ).hexdigest()
        for value in ["a", "b"]
    )
    assert batch.digests == expected
    assert live.x.tolist() == ["a", 1]
