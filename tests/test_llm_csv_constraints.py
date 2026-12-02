"""Literal, recorded settings for project-original row constraints."""

import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from shadow_zoo.llm_csv_source import save_recorded_attempt
from shadow_zoo.methods.generators.llm_csv import (
    Column,
    Comparison,
    CSVSpec,
    RowConstraint,
    validate_csv,
)
from shadow_zoo.methods.generators.llm_csv.core import canonical

CASES = [
    {
        "name": "eq_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "eq_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n3,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "ne_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "ne",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n3,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "ne_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "ne",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "lt_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "lt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "lt_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "lt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "le_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "le_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n3,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "gt_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "gt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n3,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "gt_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "gt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "ge_valid",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "ge",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n2,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "ge_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "ge",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "large_int_gt_binary64",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "gt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n9007199254740993,9007199254740992\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "large_int_not_equal_binary64",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n9007199254740993,9007199254740992\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "enormous_int",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "gt",
                        "right": 1000000000000000000000000000000,
                        "right_kind": "literal",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1000000000000000000000000000001,0\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "fractional_literal",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "lt",
                        "right": 1.5,
                        "right_kind": "literal",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1,0\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "signed_zero",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n0,-0.0\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "null_left_reject",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\nNULL,1\n",
        "status": "invalid",
        "reason": "row_constraint_null",
    },
    {
        "name": "null_right_reject",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1,NULL\n",
        "status": "invalid",
        "reason": "row_constraint_null",
    },
    {
        "name": "null_skip",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "skip",
                }
            ],
        },
        "raw": "a,b\nNULL,NULL\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "implication_true_true",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": {
                        "left": "a",
                        "operator": "gt",
                        "right": 0,
                        "right_kind": "literal",
                    },
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n1,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "implication_true_false",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": {
                        "left": "a",
                        "operator": "gt",
                        "right": 0,
                        "right_kind": "literal",
                    },
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n3,2\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "implication_false_null",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": {
                        "left": "a",
                        "operator": "gt",
                        "right": 0,
                        "right_kind": "literal",
                    },
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n-1,NULL\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "implication_unknown_reject",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": {
                        "left": "a",
                        "operator": "gt",
                        "right": 0,
                        "right_kind": "literal",
                    },
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\nNULL,2\n",
        "status": "invalid",
        "reason": "row_constraint_null",
    },
    {
        "name": "implication_unknown_skip",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "integer",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": True,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "le",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": {
                        "left": "a",
                        "operator": "gt",
                        "right": 0,
                        "right_kind": "literal",
                    },
                    "null_policy": "skip",
                }
            ],
        },
        "raw": "a,b\nNULL,2\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "literal_exact_string",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "string",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                }
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "01",
                        "right_kind": "literal",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a\n01\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "literal_string_no_trim",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "string",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                }
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "01",
                        "right_kind": "literal",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a\n 01\n",
        "status": "invalid",
        "reason": "row_constraint_failed",
    },
    {
        "name": "literal_empty_string",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "string",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                }
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "eq",
                        "right": "",
                        "right_kind": "literal",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": 'a\n""\n',
        "status": "valid",
        "reason": None,
    },
    {
        "name": "string_column_ne",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "a",
                    "kind": "string",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "string",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "a",
                        "operator": "ne",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "a,b\n01,1\n",
        "status": "valid",
        "reason": None,
    },
    {
        "name": "literal_dotted_column",
        "spec": {
            "schema_version": "shadow-zoo-llm-csv-v2",
            "columns": [
                {
                    "name": "x.1",
                    "kind": "integer",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
                {
                    "name": "b",
                    "kind": "number",
                    "nullable": False,
                    "minimum": None,
                    "maximum": None,
                    "vocabulary": None,
                },
            ],
            "requested_rows": 1,
            "duplicate_policy": "preserve",
            "null_token": "NULL",
            "max_bytes": 8388608,
            "encoding": "utf-8-strict",
            "dialect": "python-csv-excel-strict",
            "numeric_storage": "native_integer_or_binary64",
            "constraint_semantics": "native-comparison-implication-unknown-v1",
            "row_constraints": [
                {
                    "name": "rule",
                    "conclusion": {
                        "left": "x.1",
                        "operator": "lt",
                        "right": "b",
                        "right_kind": "column",
                    },
                    "antecedent": None,
                    "null_policy": "reject",
                }
            ],
        },
        "raw": "x.1,b\n1,2\n",
        "status": "valid",
        "reason": None,
    },
]


def build(settings):
    values = dict(settings)
    columns = tuple(
        Column(**{**c, "vocabulary": None if c["vocabulary"] is None else tuple(c["vocabulary"])})
        for c in values.pop("columns")
    )
    constraints = tuple(
        RowConstraint(
            c["name"],
            Comparison(**c["conclusion"]),
            None if c["antecedent"] is None else Comparison(**c["antecedent"]),
            c["null_policy"],
        )
        for c in values.pop("row_constraints")
    )
    for key in ("schema_version", "constraint_semantics", "encoding", "dialect", "numeric_storage"):
        values.pop(key)
    return CSVSpec(columns, row_constraints=constraints, **values)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_literal_comparisons_implications_and_declared_parameter_identity(case):
    spec = build(case["spec"])
    assert spec.as_dict() == case["spec"]
    assert canonical(spec.as_dict()) == canonical(case["spec"])
    result = validate_csv(case["raw"].encode(), spec)
    assert (result.status, result.reason) == (case["status"], case["reason"])
    if result.status == "invalid":
        assert result.rows is None and result.metadata()["accepted_rows"] == 0
        assert result.record_number == 2 and result.constraint == "rule"
    else:
        assert len(result.rows) == 1
    if case["name"] == "large_int_gt_binary64":
        assert result.rows == ((9007199254740993, 9007199254740992.0),)
    if case["name"] == "enormous_int":
        assert result.rows[0][0] == 10**30 + 1
    if case["name"] == "null_skip":
        assert result.rows == ((None, None),)


@pytest.mark.parametrize(
    "changes",
    [
        {"left": "missing"},
        {"right": "missing"},
        {"operator": "eval"},
        {"operator": True},
        {"right_kind": "auto"},
        {"right": True, "right_kind": "literal"},
        {"right": None, "right_kind": "literal"},
        {"right": float("inf"), "right_kind": "literal"},
        {"right": float("nan"), "right_kind": "literal"},
        {"right": [], "right_kind": "literal"},
        {"right": "x", "right_kind": "literal"},
        {"left": ""},
        {"left": "a\x00"},
    ],
)
def test_malformed_or_incompatible_comparison_is_rejected(changes):
    values = dict(left="a", operator="le", right="b")
    values.update(changes)
    with pytest.raises(ValueError):
        CSVSpec(
            (Column("a", "integer"), Column("b", "number")),
            1,
            row_constraints=(RowConstraint("rule", Comparison(**values)),),
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": 1},
        {"name": "x\x00"},
        {"conclusion": {}},
        {"antecedent": []},
        {"null_policy": "coerce"},
        {"null_policy": True},
    ],
)
def test_malformed_constraint_is_rejected(changes):
    values = dict(name="rule", conclusion=Comparison("a", "le", "b"))
    values.update(changes)
    with pytest.raises(ValueError):
        RowConstraint(**values)


def test_schema_rejects_wrong_containers_duplicate_names_and_string_order():
    columns = (Column("a", "integer"), Column("b", "number"))
    rule = RowConstraint("rule", Comparison("a", "le", "b"))
    for constraints in ([rule], ({},), (rule, rule)):
        with pytest.raises(ValueError):
            CSVSpec(columns, 1, row_constraints=constraints)
    with pytest.raises(ValueError):
        CSVSpec((Column("a", "string"), Column("b", "string")), 1, row_constraints=(rule,))
    with pytest.raises(ValueError):
        CSVSpec(columns, 1, row_constraints=(replace(rule, antecedent=Comparison("a", "eq", "z")),))


def test_failure_preserves_complete_count_and_no_partial_rows():
    s = replace(build(CASES[0]["spec"]), requested_rows=3)
    result = validate_csv(b"a,b\n1,1\n2,3\n4,4\n", s)
    assert result.metadata() == dict(
        status="invalid",
        reason="row_constraint_failed",
        observed_rows=3,
        duplicate_rows=None,
        record_number=3,
        column=None,
        accepted_rows=0,
        constraint="rule",
    )
    assert result.rows is None


def test_constraint_declaration_and_record_order_and_scalar_precedence():
    cols = (Column("a", "integer"), Column("b", "number"))
    rules = (
        RowConstraint("first", Comparison("a", "lt", "b")),
        RowConstraint("second", Comparison("a", "gt", "b")),
    )
    s = CSVSpec(cols, 1, row_constraints=rules)
    assert validate_csv(b"a,b\n2,1\n", s).constraint == "first"
    assert validate_csv(b"a,b\n1,2\n", s).constraint == "second"
    result = validate_csv(b"a,b\n2,no\n", s)
    assert result.reason == "invalid_number" and result.constraint is None


def test_constraint_skip_preserves_duplicate_rows_and_reject_policy():
    s = replace(build(CASES[19]["spec"]), requested_rows=2)
    raw = b"a,b\nNULL,NULL\nNULL,NULL\n"
    result = validate_csv(raw, s)
    assert result.rows == ((None, None), (None, None)) and result.duplicate_rows == 1
    assert validate_csv(raw, replace(s, duplicate_policy="reject")).reason == "duplicate_rows"


def test_legacy_no_constraints_exact_metadata_and_spec_hash():
    s = CSVSpec((Column("id", "integer"), Column("code", "string")), 2)
    assert hashlib.sha256(canonical(s.as_dict())).hexdigest() == (
        "7f83572a109714400443e90cced3011ac6697001a792d93a73b37e7f6ea62164"
    )
    assert "row_constraints" not in s.as_dict()
    assert validate_csv(b"id,code\n1,01\n2,02\n", s).metadata() == dict(
        status="valid",
        reason=None,
        observed_rows=2,
        duplicate_rows=0,
        record_number=None,
        column=None,
        accepted_rows=2,
    )


@pytest.mark.parametrize("valid", [True, False])
def test_recorded_attempt_keeps_constraint_setting_hash_and_failed_raw_bytes(tmp_path, valid):
    spec = build(CASES[0]["spec"])
    raw = b"a,b\n2,2\n" if valid else b"a,b\n3,2\n"
    target, result = save_recorded_attempt(
        tmp_path,
        attempt_id="first",
        spec=spec,
        prompt=b"declared schema constraints",
        visible_inputs=(),
        response=raw,
        provider="recorded-fixture",
        model_revision="fixture-v1",
        prompt_mode="schema_only",
        call_id=None,
        generation_parameters={},
        usage=None,
        wall_seconds=None,
    )
    request = json.loads((target / "request.json").read_bytes())
    receipt = json.loads((target / "receipt.json").read_bytes())
    assert request["spec"] == CASES[0]["spec"]
    assert receipt["spec_sha256"] == hashlib.sha256(canonical(CASES[0]["spec"])).hexdigest()
    assert (
        receipt["request_sha256"]
        == hashlib.sha256((target / "request.json").read_bytes()).hexdigest()
    )
    assert (target / "candidate.csv").read_bytes() == raw == (target / "response.bin").read_bytes()
    assert (result.status == "valid") is valid
    assert receipt["validation"] == result.metadata()
    assert receipt["provider_called_by_adapter"] is False
    if not valid:
        assert result.rows is None and receipt["validation"]["accepted_rows"] == 0
    for rel, sha in receipt["implementation_sha256"].items():
        import shadow_zoo

        assert (
            hashlib.sha256((Path(shadow_zoo.__file__).parent.parent / rel).read_bytes()).hexdigest()
            == sha
        )


def test_metadata_rejects_nonfinite_or_non_native_values():
    for value in (math.inf, math.nan, {"nested": (1, 2)}, {1: "bad"}):
        with pytest.raises(ValueError):
            canonical(value)
