"""Equation-level independent fixtures; no original full-pipeline parity claim.

Expected values use scalar direct mixtures, hand covariance and hand encoding.
Production functions and SciPy KDE appear only on the actual-value side.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import gaussian_kde

from shadow_zoo.contracts import TableSchema
from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density as method_gaussian
from shadow_zoo.methods.mia.local_influence.kde import local_influence as method_local
from shadow_zoo.preprocessing import TabularPreprocessor
from shadow_zoo.tabular import gaussian_log_density as bank_gaussian
from shadow_zoo.tabular import local_influence as bank_local

from .oracles import density_scalar as oracle

GAUSSIANS = (bank_gaussian, method_gaussian)
LOCALS = (bank_local, method_local)
TOL = {"abs": 1e-12, "rel": 1e-12}


def test_oracle_has_only_standard_scalar_imports():
    tree = ast.parse(Path(oracle.__file__).read_text())
    imports = {
        node.module if isinstance(node, ast.ImportFrom) else alias.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert imports == {"__future__", "math", "decimal"}


@pytest.mark.parametrize("gaussian", GAUSSIANS, ids=("bank", "method"))
@pytest.mark.parametrize("bandwidth", (0.5, 1.0, 2.0))
@pytest.mark.parametrize("duplicates", (1, 2))
def test_origin_normalizer_and_duplicate_reference(gaussian, bandwidth, duplicates):
    expected = -math.log(math.sqrt(2 * math.pi)) - math.log(bandwidth)
    reference = ((0.0,),) * duplicates
    assert oracle.isotropic_log_density((0.0,), reference, bandwidth) == pytest.approx(
        expected, **TOL
    )
    actual = gaussian(np.array([[0.0]]), np.array(reference), bandwidth)
    assert actual == pytest.approx([expected], **TOL)


@pytest.mark.parametrize("gaussian", GAUSSIANS, ids=("bank", "method"))
@pytest.mark.parametrize("bandwidth", (0.5, 1.0, 2.0))
@pytest.mark.parametrize("dimension", (1, 2))
def test_asymmetric_direct_mixture(gaussian, bandwidth, dimension):
    reference = ((-2.0,), (0.5,), (3.0,)) if dimension == 1 else (
        (-2.0, 1.0), (0.5, -1.0), (3.0, 2.0)
    )
    queries = ((0.0,), (1.25,), (-0.75,)) if dimension == 1 else (
        (0.0, 1.0), (1.25, -0.25), (-0.75, 2.0)
    )
    expected = [oracle.isotropic_log_density(q, reference, bandwidth) for q in queries]
    actual = gaussian(np.array(queries), np.array(reference), bandwidth)
    assert actual == pytest.approx(expected, **TOL)


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "method"))
@pytest.mark.parametrize("bandwidth", (0.5, 1.0, 2.0))
@pytest.mark.parametrize("duplicates", (1, 2))
def test_add_one_closed_form(local, bandwidth, duplicates):
    # KDE(R+[1]) / KDE(R) at s=1 is (n + exp(1/(2h^2))) / (n+1).
    reference, release, queries = ((0.0,),) * duplicates, ((1.0,),), ((1.0,),)
    expected = math.log((duplicates + math.exp(1 / (2 * bandwidth**2))) / (duplicates + 1))
    direct = oracle.add_one_log_ratios(reference, release, queries, (1,), bandwidth)
    assert direct[1] == pytest.approx([expected], **TOL)
    actual = local(np.array(reference), np.array(release), np.array(queries), (1,), bandwidth)
    assert actual[1] == pytest.approx([expected], **TOL)


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "method"))
@pytest.mark.parametrize("bandwidth", (0.5, 1.0, 2.0))
@pytest.mark.parametrize("dimension", (1, 2))
def test_add_one_asymmetric_literal_refit(local, bandwidth, dimension):
    reference = ((-2.0,), (0.5,), (3.0,)) if dimension == 1 else (
        (-2.0, 1.0), (0.5, -1.0), (3.0, 2.0)
    )
    release = ((2.0,), (-1.0,), (0.0,)) if dimension == 1 else (
        (2.0, 0.0), (-1.0, 2.0), (0.0, -1.0)
    )
    queries = ((0.25,), (1.0,)) if dimension == 1 else ((0.25, 0.5), (1.0, -0.5))
    expected = oracle.add_one_log_ratios(reference, release, queries, (1, 2, 3), bandwidth)
    actual = local(np.array(reference), np.array(release), np.array(queries), (1, 2, 3), bandwidth)
    for k in (1, 2, 3):
        assert actual[k] == pytest.approx(expected[k], **TOL)


@pytest.mark.parametrize("gaussian", GAUSSIANS, ids=("bank", "method"))
def test_gaussian_query_order_is_preserved(gaussian):
    reference, queries = ((-2.0,), (0.5,), (3.0,)), ((1.0,), (-1.0,), (1.0,))
    expected = [oracle.isotropic_log_density(q, reference, 0.5) for q in queries]
    actual = gaussian(np.array(queries), np.array(reference), 0.5)
    assert actual == pytest.approx(expected, **TOL)
    assert actual[0] == actual[2]
    assert actual[0] != actual[1]


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "method"))
def test_local_query_order_is_preserved(local):
    reference, release = ((-2.0,), (0.5,), (3.0,)), ((2.0,), (-1.0,), (0.0,))
    queries = ((1.0,), (-0.25,), (1.0,))
    expected = oracle.add_one_log_ratios(reference, release, queries, (1, 3), 0.5)
    actual = local(np.array(reference), np.array(release), np.array(queries), (1, 3), 0.5)
    for k in (1, 3):
        assert actual[k] == pytest.approx(expected[k], **TOL)
        assert actual[k][0] == actual[k][2]
        assert actual[k][0] != actual[k][1]


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "method"))
@pytest.mark.parametrize("reverse_release", (False, True))
def test_release_distance_ties_are_lexicographic(local, reverse_release):
    reference, queries = ((-3.0,), (-2.0,)), ((0.0,),)
    release = ((-1.0,), (1.0,))
    if reverse_release:
        release = release[::-1]
    expected = oracle.add_one_log_ratios(reference, release, queries, (1, 2), 1.0)
    left = oracle.isotropic_log_density((-1.0,), reference + queries, 1.0)
    left -= oracle.isotropic_log_density((-1.0,), reference, 1.0)
    right = oracle.isotropic_log_density((1.0,), reference + queries, 1.0)
    right -= oracle.isotropic_log_density((1.0,), reference, 1.0)
    assert left != pytest.approx(right, **TOL)
    assert expected[1] == pytest.approx([left], **TOL)
    actual = local(np.array(reference), np.array(release), np.array(queries), (1, 2), 1.0)
    for k in (1, 2):
        assert actual[k] == pytest.approx(expected[k], **TOL)


@pytest.mark.parametrize("factor", (0.5, 1.0, 2.0))
def test_anisotropic_covariance_from_hand_matrix(factor):
    # mean=(0,0), unbiased sample covariance=[[1,1],[1,4]], det=3.
    # Inverse is [[4,-1],[-1,1]]/3; scalar factor multiplies covariance by factor^2.
    reference = ((-1.0, -2.0), (1.0, 0.0), (0.0, 2.0))
    queries = ((0.0, 0.0), (1.0, -1.0), (-0.5, 2.0))
    covariance = ((factor**2, factor**2), (factor**2, 4 * factor**2))
    expected = [oracle.covariance_density_2d(q, reference, covariance) for q in queries]
    actual = gaussian_kde(np.array(reference).T, bw_method=factor)
    assert actual.covariance == pytest.approx(np.array(covariance), **TOL)
    assert actual(np.array(queries).T) == pytest.approx(expected, **TOL)
    assert actual.logpdf(np.array(queries).T) == pytest.approx(
        [math.log(v) for v in expected], **TOL
    )


def test_background_standardization_is_hand_computed():
    schema = TableSchema(("value", "constant"), ("value", "constant"), ())
    background = pd.DataFrame({"value": [0.0, 2.0], "constant": [5.0, 5.0]})
    query = pd.DataFrame({"value": [1.0, 4.0], "constant": [5.0, 7.0]})
    # population mean=1, SD=1 for value; constant scale=1.
    expected_background, expected_query = ((-1.0, 0.0), (1.0, 0.0)), ((0.0, 0.0), (3.0, 2.0))
    state = TabularPreprocessor.fit(background, schema, schema.columns)
    assert state.transform(background) == pytest.approx(np.array(expected_background), **TOL)
    assert state.transform(query) == pytest.approx(np.array(expected_query), **TOL)
    assert state.state["parameters"] == {
        "value": {"kind": "numeric", "mean": 1.0, "scale": 1.0},
        "constant": {"kind": "numeric", "mean": 5.0, "scale": 1.0},
    }
    for gaussian in GAUSSIANS:
        expected = [oracle.isotropic_log_density(q, expected_background, 0.5)
                    for q in expected_query]
        actual = gaussian(state.transform(query), state.transform(background), 0.5)
        assert actual == pytest.approx(expected, **TOL)


def test_category_order_unknown_bin_and_requested_column_order():
    schema = TableSchema(("value", "kind"), ("value",), ("kind",))
    background = pd.DataFrame({"value": [0.0, 2.0], "kind": ["z", "a"]})
    query = pd.DataFrame({"value": [1.0, 4.0, 0.0], "kind": ["new", "a", "z"]})
    columns = ("kind", "value")
    # Sorted categories a,z, then the separate unknown bin, then value.
    expected_background = ((0.0, 1.0, 0.0, -1.0), (1.0, 0.0, 0.0, 1.0))
    expected_query = ((0.0, 0.0, 1.0, 0.0), (1.0, 0.0, 0.0, 3.0), (0.0, 1.0, 0.0, -1.0))
    state = TabularPreprocessor.fit(background, schema, columns)
    assert state.transform(background) == pytest.approx(np.array(expected_background), **TOL)
    assert state.transform(query) == pytest.approx(np.array(expected_query), **TOL)
    assert state.state["parameters"]["kind"] == {
        "kind": "categorical", "levels": ["a", "z"], "unknown": "separate_bin"
    }
    for local in LOCALS:
        expected = oracle.add_one_log_ratios(
            expected_background, expected_background, expected_query, (1, 2), 1.0
        )
        actual = local(state.transform(background), state.transform(background),
                       state.transform(query), (1, 2), 1.0)
        for k in (1, 2):
            assert actual[k] == pytest.approx(expected[k], **TOL)


@pytest.mark.parametrize("gaussian", GAUSSIANS, ids=("bank", "method"))
@pytest.mark.parametrize("query", (40, 2000))
def test_extreme_density_against_decimal_direct_sum(gaussian, query):
    # Exact integer square/2, then a rounded O(1) normalizer subtraction:
    # two final-result ULPs cover the normalizer and subtraction roundings.
    expected = float(oracle.decimal_log_density((query,), ((0,),)))
    assert math.exp(-query**2 / 2) == 0.0
    actual = gaussian(np.array([[float(query)]]), np.array([[0.0]]), 1.0)[0]
    assert math.isfinite(actual)
    assert abs(actual - expected) <= 2 * math.ulp(expected)


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "method"))
def test_extreme_add_one_against_decimal_direct_refit(local):
    # Distances are exact; base log-density and kernel-normalizer cancellation
    # contribute at most two large-result roundings plus O(1) log errors.
    # Four result ULPs conservatively cover that operation sequence.
    expected = float(oracle.decimal_add_one_log_ratio((40,), ((0,),)))
    actual = local(np.array([[0.0]]), np.array([[40.0]]), np.array([[40.0]]), (1,), 1.0)[1][0]
    assert math.isfinite(actual)
    assert abs(actual - expected) <= 4 * math.ulp(expected)
