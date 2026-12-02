"""A09-W02: loader laws and custody, with independent literal/Fraction expectations.

Artificial group labels and complete-record hashes do not identify people.
No attack/generator is called; native prepare checks only query construction.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from fractions import Fraction

import numpy as np
import pytest

from shadow_zoo import artifacts as store
from shadow_zoo import groups, runner
from shadow_zoo.contracts import Adapter, Registry
from shadow_zoo.datasets import load_csv, load_grouped_csv
from shadow_zoo.input_contracts import InputContractError

CASES = {'99_plus_1': {'loader': 'csv',
               'schema': {'columns': ['value', 'kind'],
                          'numeric': ['value'],
                          'categorical': ['kind']},
               'read_options': {'keep_default_na': True,
                                'dtype': {'value': 'int64', 'kind': 'string'}},
               'files': {'train': 'value,kind\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '0,ordinary\n'
                                  '1,rare\n',
                         'test': 'value,kind\n2,ordinary\n3,rare\n'}},
 'counter_ordinary': {'loader': 'csv',
                      'schema': {'columns': ['value', 'kind'],
                                 'numeric': ['value'],
                                 'categorical': ['kind']},
                      'read_options': {'keep_default_na': True,
                                       'dtype': {'value': 'int64', 'kind': 'string'}},
                      'files': {'train': 'value,kind\n'
                                         '0,ordinary\n'
                                         '1,rare\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n'
                                         '0,ordinary\n',
                                'test': 'value,kind\n2,ordinary\n3,rare\n'}},
 'counter_rare': {'loader': 'csv',
                  'schema': {'columns': ['value', 'kind'],
                             'numeric': ['value'],
                             'categorical': ['kind']},
                  'read_options': {'keep_default_na': True,
                                   'dtype': {'value': 'int64', 'kind': 'string'}},
                  'files': {'train': 'value,kind\n'
                                     '0,ordinary\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n'
                                     '1,rare\n',
                            'test': 'value,kind\n2,ordinary\n3,rare\n'}},
 'group_within': {'loader': 'grouped_csv',
                  'schema': {'columns': ['value', 'kind'],
                             'numeric': ['value'],
                             'categorical': ['kind']},
                  'read_options': {'keep_default_na': True,
                                   'dtype': {'value': 'int64', 'kind': 'string'}},
                  'files': {'train': 'entity,value,kind\n'
                                     'g0,0,same\n'
                                     'g1,0,same\n'
                                     'g0,1,other\n'
                                     'g0,0,same\n',
                            'test': 'entity,value,kind\nt0,2,test\n'},
                  'group_column': 'entity',
                  'group_unit': 'declared_fixture_group',
                  'group_identity_scope': 'artificial_labels_not_people'},
 'group_disjoint': {'loader': 'grouped_csv',
                    'schema': {'columns': ['value', 'kind'],
                               'numeric': ['value'],
                               'categorical': ['kind']},
                    'read_options': {'keep_default_na': True,
                                     'dtype': {'value': 'int64', 'kind': 'string'}},
                    'files': {'train': 'entity,value,kind\ntrain-a,0,same\ntrain-b,0,same\n',
                              'test': 'entity,value,kind\ntest-a,0,same\ntest-b,0,same\n',
                              'background': 'entity,value,kind\n'
                                            'background-a,0,same\n'
                                            'background-b,0,same\n'},
                    'group_column': 'entity',
                    'group_unit': 'declared_fixture_group',
                    'group_identity_scope': 'artificial_labels_not_people'},
 'question_row': {'loader': 'csv',
                  'schema': {'columns': ['value', 'kind'],
                             'numeric': ['value'],
                             'categorical': ['kind']},
                  'read_options': {'keep_default_na': True,
                                   'dtype': {'value': 'int64', 'kind': 'string'}},
                  'files': {'train': 'value,kind\n0,?\n1,ordinary\n',
                            'test': 'value,kind\n2,?\n3,ordinary\n'}},
 'question_group': {'loader': 'grouped_csv',
                    'schema': {'columns': ['value', 'kind'],
                               'numeric': ['value'],
                               'categorical': ['kind']},
                    'read_options': {'keep_default_na': True,
                                     'dtype': {'value': 'int64', 'kind': 'string'}},
                    'files': {'train': 'entity,value,kind\ng0,0,?\ng1,1,ordinary\n',
                              'test': 'entity,value,kind\nt0,2,?\nt1,3,ordinary\n'},
                    'group_column': 'entity',
                    'group_unit': 'declared_fixture_group',
                    'group_identity_scope': 'artificial_labels_not_people'},
 'prepare': {'loader': 'csv',
             'schema': {'columns': ['value', 'kind'],
                        'numeric': ['value'],
                        'categorical': ['kind']},
             'read_options': {'keep_default_na': True,
                              'dtype': {'value': 'int64', 'kind': 'string'}},
             'files': {'train': 'value,kind\n'
                                '0,?\n'
                                '1,ordinary\n'
                                '2,?\n'
                                '3,ordinary\n'
                                '4,?\n'
                                '5,ordinary\n'
                                '6,?\n'
                                '7,ordinary\n'
                                '8,?\n'
                                '9,ordinary\n'
                                '10,?\n'
                                '11,ordinary\n',
                       'test': 'value,kind\n'
                               '100,?\n'
                               '101,ordinary\n'
                               '102,?\n'
                               '103,ordinary\n'
                               '104,?\n'
                               '105,ordinary\n'}},
 'na_train_category': {'loader': 'csv',
                       'schema': {'columns': ['value', 'kind'],
                                  'numeric': ['value'],
                                  'categorical': ['kind']},
                       'read_options': {'keep_default_na': True,
                                        'dtype': {'value': 'float64', 'kind': 'string'}},
                       'files': {'train': 'value,kind\n0,NA\n1,ordinary\n',
                                 'test': 'value,kind\n2,?\n3,ordinary\n'}},
 'na_test_category': {'loader': 'csv',
                      'schema': {'columns': ['value', 'kind'],
                                 'numeric': ['value'],
                                 'categorical': ['kind']},
                      'read_options': {'keep_default_na': True,
                                       'dtype': {'value': 'float64', 'kind': 'string'}},
                      'files': {'train': 'value,kind\n0,?\n1,ordinary\n',
                                'test': 'value,kind\n2,\n3,ordinary\n'}},
 'na_train_numeric': {'loader': 'csv',
                      'schema': {'columns': ['value', 'kind'],
                                 'numeric': ['value'],
                                 'categorical': ['kind']},
                      'read_options': {'keep_default_na': True,
                                       'dtype': {'value': 'float64', 'kind': 'string'}},
                      'files': {'train': 'value,kind\nNA,ordinary\n1,ordinary\n',
                                'test': 'value,kind\n2,?\n3,ordinary\n'}},
 'na_group_category': {'loader': 'grouped_csv',
                       'schema': {'columns': ['value', 'kind'],
                                  'numeric': ['value'],
                                  'categorical': ['kind']},
                       'read_options': {'keep_default_na': True,
                                        'dtype': {'value': 'float64', 'kind': 'string'}},
                       'files': {'train': 'entity,value,kind\ng0,0,NA\ng1,1,ordinary\n',
                                 'test': 'entity,value,kind\nt0,2,?\n'},
                       'group_column': 'entity',
                       'group_unit': 'declared_fixture_group',
                       'group_identity_scope': 'artificial_labels_not_people'},
 'cross_train_test': {'loader': 'grouped_csv',
                      'schema': {'columns': ['value', 'kind'],
                                 'numeric': ['value'],
                                 'categorical': ['kind']},
                      'read_options': {'keep_default_na': True,
                                       'dtype': {'value': 'int64', 'kind': 'string'}},
                      'files': {'train': 'entity,value,kind\nshared,0,same\ntrain-b,1,other\n',
                                'test': 'entity,value,kind\nshared,0,same\ntest-b,1,other\n',
                                'background': 'entity,value,kind\n'
                                              'background-a,0,same\n'
                                              'background-b,1,other\n'},
                      'group_column': 'entity',
                      'group_unit': 'declared_fixture_group',
                      'group_identity_scope': 'artificial_labels_not_people'},
 'cross_train_background': {'loader': 'grouped_csv',
                            'schema': {'columns': ['value', 'kind'],
                                       'numeric': ['value'],
                                       'categorical': ['kind']},
                            'read_options': {'keep_default_na': True,
                                             'dtype': {'value': 'int64', 'kind': 'string'}},
                            'files': {'train': 'entity,value,kind\n'
                                               'shared,0,same\n'
                                               'train-b,1,other\n',
                                      'test': 'entity,value,kind\n'
                                              'test-a,0,same\n'
                                              'test-b,1,other\n',
                                      'background': 'entity,value,kind\n'
                                                    'shared,0,same\n'
                                                    'background-b,1,other\n'},
                            'group_column': 'entity',
                            'group_unit': 'declared_fixture_group',
                            'group_identity_scope': 'artificial_labels_not_people'},
 'cross_test_background': {'loader': 'grouped_csv',
                           'schema': {'columns': ['value', 'kind'],
                                      'numeric': ['value'],
                                      'categorical': ['kind']},
                           'read_options': {'keep_default_na': True,
                                            'dtype': {'value': 'int64', 'kind': 'string'}},
                           'files': {'train': 'entity,value,kind\n'
                                              'train-a,0,same\n'
                                              'train-b,1,other\n',
                                     'test': 'entity,value,kind\nshared,0,same\ntest-b,1,other\n',
                                     'background': 'entity,value,kind\n'
                                                   'shared,0,same\n'
                                                   'background-b,1,other\n'},
                           'group_column': 'entity',
                           'group_unit': 'declared_fixture_group',
                           'group_identity_scope': 'artificial_labels_not_people'}}


def _params(tmp_path, case_id):
    spec = CASES[case_id]
    files = {}
    for role, text in spec["files"].items():
        path = tmp_path / f"{role}.csv"
        path.write_bytes(text.encode())
        files[role] = str(path)
    params = {"schema": spec["schema"], "read_options": spec["read_options"]}
    if spec["loader"] == "csv":
        return {**params, **files}
    return {**params, "partitions": files, **{key: spec[key] for key in
            ["group_column", "group_unit", "group_identity_scope"]}}


def _input_bytes(params):
    paths = params.get("partitions", {role: params[role] for role in ["train", "test"]
                                      if role in params})
    from pathlib import Path

    return {path: Path(path).read_bytes() for path in paths.values()}


def _unchanged(inputs):
    from pathlib import Path

    assert {path: Path(path).read_bytes() for path in inputs} == inputs


def _record_hash(values):
    # Independent legacy source-spec byte encoding, never production record_hashes.
    raw = json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _mean_from_raw_csv(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    return sum((Fraction(row["value"]) for row in rows), Fraction()) / len(rows)


def test_raw_frequency_and_unique_value_means_are_different_estimands(tmp_path):
    params = _params(tmp_path, "99_plus_1")
    inputs = _input_bytes(params)
    bundle = load_csv(params)
    actual = bundle.partitions["train"]
    assert actual.to_dict("records") == [
        {"value": 0, "kind": "ordinary"}, {"value": 1, "kind": "rare"},
    ]
    raw_mean = _mean_from_raw_csv(CASES["99_plus_1"]["files"]["train"])
    unique_mean = sum((Fraction(int(x)) for x in actual.value), Fraction()) / len(actual)
    assert raw_mean == Fraction(1, 100) and unique_mean == Fraction(1, 2)
    assert float(raw_mean) == 0.01 and float(unique_mean) == 0.5
    assert bundle.custody["profiles"]["train"] == {
        "raw_rows": 100, "retained_rows": 2, "removed_exact_records": 98,
        "original_source_positions": [0, 99],
    }
    assert bundle.source_ids["train"] == [
        _record_hash([0, "ordinary"]), _record_hash([1, "rare"]),
    ]
    assert bundle.group_ids is bundle.group_unit is None
    assert bundle.custody["physical_people_identity_verified"] is False
    assert bundle.custody["deduplication"] == "normalized_complete_record_across_source_partitions"
    assert bundle.custody["loaded_source_hashes"] == {
        path: hashlib.sha256(data).hexdigest() for path, data in inputs.items()
    }
    # Owner-side observation, not a new lineage API or invented provenance graph.
    observation = {"raw_rows": 100, "retained_rows": 2, "removed_rows": 98,
                   "raw_frequency_mean": "1/100", "unique_value_mean": "1/2",
                   "record_hash_count": 2, "declared_group_count": None,
                   "person_count": None, "independent_unit": "unknown",
                   "physical_people_identity_verified": False,
                   "provenance_graph_emitted_by_legacy_loader": False}
    (tmp_path / "estimand-observation.json").write_text(json.dumps(observation) + "\n")
    _unchanged(inputs)


@pytest.mark.parametrize("case_id,expected", [
    ("counter_ordinary", Fraction(1, 100)), ("counter_rare", Fraction(99, 100)),
])
def test_same_retained_custody_cannot_recover_lost_frequency(tmp_path, case_id, expected):
    params = _params(tmp_path, case_id)
    inputs = _input_bytes(params)
    bundle = load_csv(params)
    assert bundle.partitions["train"].to_dict("records") == [
        {"value": 0, "kind": "ordinary"}, {"value": 1, "kind": "rare"},
    ]
    assert bundle.custody["profiles"]["train"] == {
        "raw_rows": 100, "retained_rows": 2, "removed_exact_records": 98,
        "original_source_positions": [0, 1],
    }
    assert bundle.source_ids["train"] == [
        _record_hash([0, "ordinary"]), _record_hash([1, "rare"]),
    ]
    assert _mean_from_raw_csv(CASES[case_id]["files"]["train"]) == expected
    assert bundle.custody["physical_people_identity_verified"] is False
    _unchanged(inputs)


def test_same_group_deduplicates_and_different_groups_keep_equal_visible_records(tmp_path):
    params = _params(tmp_path, "group_within")
    inputs = _input_bytes(params)
    bundle = load_grouped_csv(params)
    assert bundle.partitions["train"].to_dict("records") == [
        {"value": 0, "kind": "same"}, {"value": 0, "kind": "same"},
        {"value": 1, "kind": "other"},
    ]
    assert bundle.group_ids["train"] == ["g0", "g1", "g0"]
    assert bundle.custody["profiles"]["train"] == {
        "raw_rows": 4, "retained_rows": 3, "removed_within_group_exact_records": 1,
        "original_source_positions": [0, 1, 2],
    }
    counts = {"retained_rows": len(bundle.partitions["train"]),
              "declared_groups": len(set(bundle.group_ids["train"])), "people": None}
    assert counts == {"retained_rows": 3, "declared_groups": 2, "people": None}
    assert bundle.group_unit == "declared_fixture_group"
    assert bundle.custody["physical_people_identity_verified"] is False
    assert bundle.custody["deduplication"] == "same_declared_group_and_complete_record"
    expected_ids = [hashlib.sha256(json.dumps([group, _record_hash(values)]).encode()).hexdigest()
                    for group, values in [("g0", [0, "same"]), ("g1", [0, "same"]),
                                          ("g0", [1, "other"])]]
    assert bundle.source_ids["train"] == expected_ids
    assert len(set(expected_ids)) == 3
    assert list(bundle.partitions["train"]) == ["value", "kind"]
    groups.validate_groups(bundle, True)
    with pytest.raises(ValueError, match="row split is not permitted"):
        groups.validate_groups(bundle, False)
    _unchanged(inputs)


def test_equal_visible_rows_in_disjoint_source_groups_remain_six_records(tmp_path):
    params = _params(tmp_path, "group_disjoint")
    inputs = _input_bytes(params)
    bundle = load_grouped_csv(params)
    assert list(bundle.partitions) == ["train", "test", "background"]
    assert [len(frame) for frame in bundle.partitions.values()] == [2, 2, 2]
    assert [len(set(ids)) for ids in bundle.group_ids.values()] == [2, 2, 2]
    assert len({i for ids in bundle.source_ids.values() for i in ids}) == 6
    assert all(frame.to_dict("records") == [{"value": 0, "kind": "same"}] * 2
               for frame in bundle.partitions.values())
    assert bundle.custody["physical_people_identity_verified"] is False
    groups.validate_groups(bundle, True)
    _unchanged(inputs)


@pytest.mark.parametrize("case_id", [
    "cross_train_test", "cross_train_background", "cross_test_background",
])
def test_declared_group_crossing_each_source_role_pair_is_rejected(tmp_path, case_id):
    params = _params(tmp_path, case_id)
    inputs = _input_bytes(params)
    with pytest.raises(ValueError, match="group crosses source partitions"):
        load_grouped_csv(params)
    _unchanged(inputs)


@pytest.mark.parametrize("case_id,column,dtype,requirement", [
    ("na_train_category", "kind", "string", "missing values are unsupported"),
    ("na_test_category", "kind", "string", "missing values are unsupported"),
    ("na_train_numeric", "value", "float64",
     "Nonfinite numeric values or missing values are unsupported"),
    ("na_group_category", "kind", "string", "missing values are unsupported"),
])
def test_na_rejection_keeps_source_artifacts_without_drop_or_imputation(
    tmp_path, case_id, column, dtype, requirement,
):
    params = _params(tmp_path, case_id)
    inputs = _input_bytes(params)
    loader = load_grouped_csv if CASES[case_id]["loader"] == "grouped_csv" else load_csv
    with pytest.raises(InputContractError) as caught:
        loader(params)
    assert caught.value.details == {
        "status": "input_incompatible", "method": "table", "role": "visible",
        "requirement": requirement, "observed": {"column": column, "dtype": dtype, "rows": 2},
    }
    _unchanged(inputs)
    assert set(p.name for p in tmp_path.iterdir()) == {p.rsplit("/", 1)[1] for p in inputs}


@pytest.mark.parametrize("case_id", ["question_row", "question_group"])
def test_question_mark_is_a_category_not_a_missing_value(tmp_path, case_id):
    params = _params(tmp_path, case_id)
    inputs = _input_bytes(params)
    loader = load_grouped_csv if CASES[case_id]["loader"] == "grouped_csv" else load_csv
    bundle = loader(params)
    for split in ["train", "test"]:
        assert bundle.partitions[split].kind.tolist() == ["?", "ordinary"]
        assert str(bundle.partitions[split].kind.dtype) == "string"
        assert not bundle.partitions[split].kind.isna().any()
    _unchanged(inputs)


@pytest.mark.parametrize("rule,expected", [("any", [True, True, False]),
                                            ("all", [False, False, False])])
def test_group_rare_annotation_preserves_record_support(rule, expected):
    source = np.array([True, False, False])
    before = source.copy()
    actual = groups.rare_mask(["g0", "g0", "g1"], source, rule)
    assert actual.tolist() == expected
    assert len(actual) == len(source) == 3
    assert source.tolist() == before.tolist() == [True, False, False]


def _never_execute_method(*args, **kwargs):
    raise AssertionError("Loader/query regression must not invoke a generator or attack")


def test_native_rare_equality_marks_queries_without_extracting_rows(tmp_path):
    params = _params(tmp_path, "prepare")
    inputs = _input_bytes(params)
    registry = Registry()
    registry.register("dataset", Adapter("a09_csv", "fixture-v1", load_csv))
    for kind in ["generator", "attack"]:
        registry.register(kind, Adapter("a09_not_called", "fixture-v1", _never_execute_method))
    signatures, rare_supports = [], []
    for name, rare in [("none", None), ("question", {"column": "kind", "equals": "?"}),
                       ("absent", {"column": "kind", "equals": "absent"})]:
        config = {
            "schema_version": "shadow-zoo-mia-v1", "task": "release_mia_row",
            "dataset": {"adapter": "a09_csv", "params": params},
            "generator": {"adapter": "a09_not_called", "params": {}, "outputs": ["unused"]},
            "attack": {"adapter": "a09_not_called", "params": {}, "outputs": ["unused"]},
            "member_count": 2, "background_count": 2,
            "fold_counts": {"fit": 1, "calibration": 1, "evaluation": 1},
            "partition_seed": 17, "processing_seed": 19, "target_fpr": 0.1,
            "baseline": "unused", "rare": rare,
        }
        root = tmp_path / name
        plan = runner.prepare(root, config, registry)
        assert len(plan["episodes"]) == 3
        current, rare_support = [], 0
        for episode in plan["episodes"]:
            query = store.verified_json(root, episode["leaves"][2])
            truth = store.verified_json(root, episode["leaves"][3])
            assert len(query) == len(truth["labels"]) == len(truth["query_ids"]) == 4
            assert len(truth["rare"]) == 4
            expected = [row["kind"] == "?" for row in query] if name == "question" else [False] * 4
            assert truth["rare"] == expected
            rare_support += sum(truth["rare"])
            current.append((query, truth["query_ids"], truth["labels"]))
        signatures.append(current)
        rare_supports.append(rare_support)
        assert not list(root.rglob("receipt.json"))
        assert not (root / "generate-seal.json").exists()
        assert not (root / "predict-seal.json").exists()
        assert not (root / "result.json").exists()
    assert signatures[0] == signatures[1] == signatures[2]
    assert rare_supports[0] == rare_supports[2] == 0
    assert 0 < rare_supports[1] < 12
    _unchanged(inputs)
