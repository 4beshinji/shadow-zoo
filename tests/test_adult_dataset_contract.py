"""Handmade Adult-format ZIP expectations, not an official-corpus experiment.

All rows below are invented. fnlwgt is retained once as an ordinary numeric
feature by this loader; this fixture does not apply it as an evaluation weight.
Complete-record hashes are not evidence of people or independent observations.
"""

import hashlib
import io
import zipfile

import pandas as pd
import pytest

from shadow_zoo.datasets import load_adult, load_adult_projection

COLUMNS = (
    "age",
    "workclass",
    "fnlwgt",
    "education",
    "education_num",
    "marital_status",
    "occupation",
    "relationship",
    "race",
    "sex",
    "capital_gain",
    "capital_loss",
    "hours_per_week",
    "native_country",
    "income",
)
NUMERIC = ("age", "fnlwgt", "education_num", "capital_gain", "capital_loss", "hours_per_week")
CATEGORICAL = (
    "workclass",
    "education",
    "marital_status",
    "occupation",
    "relationship",
    "race",
    "sex",
    "native_country",
    "income",
)
TRAIN = (
    b"31, Private, 101, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, <=50K\n"
    b"31, Private, 999999, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, <=50K\n"
    b"31, Private, 101, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, <=50K\n"
    b"47, ?, 303, HS-grad, 9, Divorced, ?, Unmarried, Black, Male, 0, 5, 20, ?, >50K\n"
)
TEST = (
    b"| synthetic Adult-format test comment, not a data record\n"
    b"31, Private, 101, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, <=50K.\n"
    b"31, Private, 101, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, >50K.\n"
    b"22, Self-emp-not-inc, 404, Assoc-acdm, 12, Never-married,"
    b" Craft-repair, Own-child, Other, Male, 0, 0, 40, Toy.Land., <=50K.\n"
    b"31, Private, 999999, Some-college, 10, Never-married, Sales,"
    b" Not-in-family, White, Female, 7, 3, 35, Toy-land, <=50K.\n"
)
# Literal normalized15-column tables, independently specified from the raw bytes.
EXPECTED = {
    "train": [
        [
            31,
            "Private",
            101,
            "Some-college",
            10,
            "Never-married",
            "Sales",
            "Not-in-family",
            "White",
            "Female",
            7,
            3,
            35,
            "Toy-land",
            "<=50K",
        ],
        [
            31,
            "Private",
            999999,
            "Some-college",
            10,
            "Never-married",
            "Sales",
            "Not-in-family",
            "White",
            "Female",
            7,
            3,
            35,
            "Toy-land",
            "<=50K",
        ],
        [
            47,
            "?",
            303,
            "HS-grad",
            9,
            "Divorced",
            "?",
            "Unmarried",
            "Black",
            "Male",
            0,
            5,
            20,
            "?",
            ">50K",
        ],
    ],
    "test": [
        [
            31,
            "Private",
            101,
            "Some-college",
            10,
            "Never-married",
            "Sales",
            "Not-in-family",
            "White",
            "Female",
            7,
            3,
            35,
            "Toy-land",
            ">50K",
        ],
        [
            22,
            "Self-emp-not-inc",
            404,
            "Assoc-acdm",
            12,
            "Never-married",
            "Craft-repair",
            "Own-child",
            "Other",
            "Male",
            0,
            0,
            40,
            "Toy.Land.",
            "<=50K",
        ],
    ],
}
# This byte oracle does not call record_hashes, itertuples, or serialize a loaded
# frame. It explicitly fixes the complete normalized record's JSON spelling.
CANONICAL_RECORD_BYTES = {
    "train": [
        b'[31,"Private",101,"Some-college",10,"Never-married","Sales",'
        b'"Not-in-family","White","Female",7,3,35,"Toy-land","<=50K"]',
        b'[31,"Private",999999,"Some-college",10,"Never-married","Sales",'
        b'"Not-in-family","White","Female",7,3,35,"Toy-land","<=50K"]',
        b'[47,"?",303,"HS-grad",9,"Divorced","?","Unmarried","Black","Male",0,5,20,"?",">50K"]',
    ],
    "test": [
        b'[31,"Private",101,"Some-college",10,"Never-married","Sales",'
        b'"Not-in-family","White","Female",7,3,35,"Toy-land",">50K"]',
        b'[22,"Self-emp-not-inc",404,"Assoc-acdm",12,"Never-married",'
        b'"Craft-repair","Own-child","Other","Male",0,0,40,"Toy.Land.","<=50K"]',
    ],
}
PROFILES = {
    "train": {
        "raw_rows": 4,
        "retained_rows": 3,
        "removed_exact_records": 1,
        "original_source_positions": [0, 1, 3],
    },
    "test": {
        "raw_rows": 4,
        "retained_rows": 2,
        "removed_exact_records": 2,
        "original_source_positions": [1, 2],
    },
}


def _zip_bytes(*, train=TRAIN, test=TEST, comment=b"fixture-v1"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, content in (("adult.data", train), ("adult.test", test)):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, content)
        archive.comment = comment
    return stream.getvalue()


def _archive(tmp_path, **kwargs):
    path = tmp_path / "handmade-adult.zip"
    path.write_bytes(_zip_bytes(**kwargs))
    return path


def _expected_ids():
    return {
        split: [hashlib.sha256(row).hexdigest() for row in rows]
        for split, rows in CANONICAL_RECORD_BYTES.items()
    }


def _assert_expected(bundle):
    assert bundle.schema.as_dict() == {
        "columns": list(COLUMNS),
        "numeric": list(NUMERIC),
        "categorical": list(CATEGORICAL),
    }
    assert list(bundle.partitions) == ["train", "test"]
    for split, rows in EXPECTED.items():
        frame = bundle.partitions[split]
        assert frame.columns.tolist() == list(COLUMNS)
        assert frame.to_numpy().tolist() == rows
        assert frame.index.tolist() == list(range(len(rows)))
        assert {str(frame[c].dtype) for c in NUMERIC} == {"int64"}
        assert {str(frame[c].dtype) for c in CATEGORICAL} == {"object"}
    assert bundle.source_ids == _expected_ids()
    assert bundle.custody["profiles"] == PROFILES


def test_handmade_full15_table_and_train_priority_are_exact(tmp_path):
    archive = _archive(tmp_path)
    bundle = load_adult({"archive": str(archive)})
    _assert_expected(bundle)
    assert len(set(bundle.source_ids["train"] + bundle.source_ids["test"])) == 5
    # A and C differ only in income. A and B differ only in fnlwgt. They are
    # distinct full records, not evidence for distinct real people.
    assert EXPECTED["train"][0][:-1] == EXPECTED["test"][0][:-1]
    assert bundle.source_ids["train"][0] != bundle.source_ids["test"][0]
    assert bundle.source_ids["train"][0] != bundle.source_ids["train"][1]
    assert bundle.source_files == (archive.resolve(),)
    assert bundle.custody["loaded_source_hashes"] == {
        str(archive.resolve()): hashlib.sha256(archive.read_bytes()).hexdigest()
    }
    assert bundle.custody["source_scope"] == "one_Adult_corpus"
    assert bundle.custody["deduplication"] == "normalized_complete_record_across_source_partitions"
    assert (
        bundle.custody["normalization"] == "income_terminal_period_removed;question_mark_retained"
    )
    assert bundle.custody["physical_people_identity_verified"] is False


def test_question_marks_and_non_income_period_are_literal(tmp_path):
    bundle = load_adult({"archive": str(_archive(tmp_path))})
    row = bundle.partitions["train"].iloc[2]
    assert row.workclass == row.occupation == row.native_country == "?"
    assert not row.isna().any()
    assert bundle.partitions["test"].native_country.tolist() == ["Toy-land", "Toy.Land."]
    assert bundle.partitions["test"].income.tolist() == [">50K", "<=50K"]


@pytest.mark.parametrize(
    "columns",
    [
        ["age", "sex"],
        ["sex", "age"],
        ["education_num"],
        ["fnlwgt"],
        ["income"],
    ],
)
def test_projection_preserves_distinct_complete_source_ids(tmp_path, columns):
    archive = _archive(tmp_path)
    full = load_adult({"archive": str(archive)})
    projected = load_adult_projection({"archive": str(archive), "columns": columns})
    assert projected.schema.columns == tuple(columns)
    assert projected.schema.numeric == tuple(c for c in columns if c in NUMERIC)
    assert projected.schema.categorical == tuple(c for c in columns if c in CATEGORICAL)
    for split, rows in EXPECTED.items():
        expected_values = [[row[COLUMNS.index(c)] for c in columns] for row in rows]
        assert projected.partitions[split].to_numpy().tolist() == expected_values
        assert projected.partitions[split].columns.tolist() == columns
        assert projected.source_ids[split] == _expected_ids()[split] == full.source_ids[split]
    assert projected.custody["profiles"] == PROFILES
    assert projected.custody["projection"] == columns
    assert (
        projected.custody["identity_scope"]
        == "complete_normalized_source_record_not_projected_values_or_person"
    )
    if columns in (["age", "sex"], ["sex", "age"], ["education_num"], ["income"]):
        assert projected.partitions["train"].iloc[0].equals(projected.partitions["train"].iloc[1])
        assert projected.source_ids["train"][0] != projected.source_ids["train"][1]
    assert projected.source_ids["train"][0] != hashlib.sha256(b'[31,"Female"]').hexdigest()


def test_fnlwgt_is_a_retained_numeric_feature_not_loader_weighting(tmp_path):
    bundle = load_adult({"archive": str(_archive(tmp_path))})
    assert "fnlwgt" in bundle.schema.numeric
    assert bundle.partitions["train"].fnlwgt.tolist() == [101, 999999, 303]
    assert bundle.partitions["test"].fnlwgt.tolist() == [101, 404]
    assert [len(bundle.partitions[s]) for s in ("train", "test")] == [3, 2]
    assert bundle.custody["profiles"] == PROFILES


def test_reloading_same_archive_keeps_frames_ids_and_profiles(tmp_path):
    archive = _archive(tmp_path)
    first = load_adult({"archive": str(archive)})
    again = load_adult({"archive": str(archive)})
    _assert_expected(first)
    _assert_expected(again)
    for split in ("train", "test"):
        pd.testing.assert_frame_equal(first.partitions[split], again.partitions[split])
    assert first.source_ids == again.source_ids == _expected_ids()
    assert first.custody == again.custody


def test_archive_comment_bytes_change_hash_without_changing_members_or_records(tmp_path):
    archive = _archive(tmp_path)
    old_bytes = archive.read_bytes()
    before = load_adult({"archive": str(archive)})
    archive.write_bytes(_zip_bytes(comment=b"fixture-v2"))
    new_bytes = archive.read_bytes()
    assert old_bytes != new_bytes
    with (
        zipfile.ZipFile(io.BytesIO(old_bytes)) as old,
        zipfile.ZipFile(io.BytesIO(new_bytes)) as new,
    ):
        assert old.namelist() == new.namelist() == ["adult.data", "adult.test"]
        for member in old.namelist():
            assert old.read(member) == new.read(member)
    after = load_adult({"archive": str(archive)})
    _assert_expected(before)
    _assert_expected(after)
    assert (
        before.source_ids == after.source_ids
        and before.custody["profiles"] == after.custody["profiles"]
    )
    assert (
        before.custody["loaded_source_hashes"][str(archive.resolve())]
        == hashlib.sha256(old_bytes).hexdigest()
    )
    assert (
        after.custody["loaded_source_hashes"][str(archive.resolve())]
        == hashlib.sha256(new_bytes).hexdigest()
    )
    assert before.custody["loaded_source_hashes"] != after.custody["loaded_source_hashes"]


@pytest.mark.parametrize(
    "raw_income,expected_income",
    [
        ("<=50K.", "<=50K"),
        (">50K.", ">50K"),
        ("toy.label.", "toy.label"),
        ("toy..", "toy."),
        ("toy", "toy"),
        ("<=50K. ", "<=50K. "),
    ],
)
def test_income_removes_one_terminal_period_only(tmp_path, raw_income, expected_income):
    test = (
        "| synthetic comment\n"
        "22, Self-emp-not-inc, 404, Assoc-acdm, 12, Never-married,"
        " Craft-repair, Own-child, Other, Male, 0, 0, 40, Toy.Land., " + raw_income + "\n"
    ).encode()
    bundle = load_adult({"archive": str(_archive(tmp_path, test=test))})
    expected = EXPECTED["test"][1][:-1] + [expected_income]
    assert bundle.partitions["test"].to_numpy().tolist() == [expected]
    assert bundle.partitions["test"].native_country.tolist() == ["Toy.Land."]
