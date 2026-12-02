"""Fixed-bandwidth locality counts release rows, with encoded lexicographic ties.

The scalar expectations are independent of production kernels. A larger k sums
more row contributions and can change sign. Duplicate release rows each count;
reference n does not change with k. Legacy k1/k10 outputs share the same ordered
query batch, but their clinical midranks are separate from native log scores.
Canonical helper support rejects k=0 and k>len(release); the older raw tabular
helper has no equivalent local guard. No method defaults or calculations change.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from shadow_zoo import tabular
from shadow_zoo.methods.mia.density_ratio import covariance
from shadow_zoo.methods.mia.local_influence import kde

from .oracles import density_scalar as scalar

TOL = {"abs": 1e-12, "rel": 1e-10}
KERNELS = {"canonical": kde.local_influence, "legacy": tabular.local_influence}
CLINICAL_COLUMNS = (
    "age",
    "sex",
    "prefecture",
    "BMI",
    "SBP",
    "TG",
    "HDL",
    "ALT",
    "smoking",
    "FPG",
    "time",
    "onset",
    "death",
)
CLINICAL_CATEGORICAL = {"sex", "prefecture", "smoking", "onset", "death"}
PAIRED_RELEASE = (-1.5, -1.0, -0.5, 0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 2.5)
PAIRED_QUERY = (1.25, -0.6, 0.5, 1.25)


def run_local(kernel, reference, release, query, neighbors, bandwidth):
    """Only the actual-value side converts declared scalar rows to arrays."""
    return KERNELS[kernel](
        np.array(reference, dtype=float),
        np.array(release, dtype=float),
        np.array(query, dtype=float),
        neighbors,
        bandwidth,
    )


@pytest.mark.parametrize("kernel", KERNELS)
def test_larger_k_can_reverse_the_score_sign(kernel):
    expected = {
        1: math.log((1 + math.exp(0.1)) / 2),
        2: math.log((1 + math.exp(0.1)) * (1 + math.exp(-1.1)) / 4),
    }
    actual = run_local(kernel, ((0.0,),), ((0.6,), (-0.6,)), ((1.0,),), (1, 2), 1.0)
    for k in (1, 2):
        assert actual[k] == pytest.approx([expected[k]], **TOL)
    assert actual[1][0] > 0 > actual[2][0]


@pytest.mark.parametrize("kernel", KERNELS)
@pytest.mark.parametrize("reverse_release", [False, True])
def test_lexicographic_tie_can_change_under_reflection(kernel, reverse_release):
    scores = []
    for reference, release, exponent in (
        (-1.0, (-1.0, 1.0), -0.5),
        (1.0, (1.0, -1.0), 1.5),
    ):
        if reverse_release:
            release = release[::-1]
        expected = math.log((1 + math.exp(exponent)) / 2)
        actual = run_local(
            kernel,
            ((reference,),),
            tuple((x,) for x in release),
            ((0.0,),),
            (1,),
            1.0,
        )[1][0]
        assert actual == pytest.approx(expected, **TOL)
        scores.append(actual)
    assert abs(scores[0] - scores[1]) > 0.1


@pytest.mark.parametrize("neighbors", [(0,), (3,)])
def test_canonical_helper_rejects_k_outside_release_support(neighbors):
    with pytest.raises(ValueError, match="Invalid locality"):
        run_local("canonical", ((0.0,),), ((-0.6,), (0.6,)), ((1.0,),), neighbors, 1.0)


@pytest.mark.parametrize("kernel", KERNELS)
@pytest.mark.parametrize("order", [(0, 1, 2), (2, 0, 1), (1, 2, 0)])
def test_release_permutations_preserve_each_query_and_k(kernel, order):
    reference = ((-1.0,), (1.0,))
    release = ((-2.0,), (0.25,), (2.0,))
    query = ((0.5,), (1.5,))
    expected = scalar.add_one_log_ratios(reference, release, query, (1, 2, 3), 0.75)
    actual = run_local(
        kernel,
        reference,
        tuple(release[i] for i in order),
        query,
        (1, 2, 3),
        0.75,
    )
    for k in (1, 2, 3):
        assert actual[k] == pytest.approx(expected[k], **TOL)


@pytest.mark.parametrize("kernel", KERNELS)
@pytest.mark.parametrize("sign,shift", [(1.0, 0.0), (1.0, 3.25), (-1.0, 0.0), (-1.0, 3.25)])
def test_isometries_preserve_scores_when_there_is_no_distance_tie(kernel, sign, shift):
    reference = ((-1.0,), (1.0,))
    release = ((-2.0,), (0.25,), (2.0,))
    query = ((0.5,), (1.5,))
    expected = scalar.add_one_log_ratios(reference, release, query, (1, 2, 3), 0.75)
    for point in query:
        distances = [(point[0] - row[0]) ** 2 for row in release]
        assert len(set(distances)) == len(release)  # No boundary tie to reorder.

    def transform(rows):
        return tuple((sign * row[0] + shift,) for row in rows)

    actual = run_local(
        kernel,
        transform(reference),
        transform(release),
        transform(query),
        (1, 2, 3),
        0.75,
    )
    for k in (1, 2, 3):
        assert actual[k] == pytest.approx(expected[k], **TOL)


@pytest.mark.parametrize("kernel", KERNELS)
@pytest.mark.parametrize("n", [1, 2])
@pytest.mark.parametrize("neighbors", [(1, 2, 3), (3, 1, 2)])
def test_duplicate_release_rows_add_terms_without_changing_reference_n(
    monkeypatch,
    kernel,
    n,
    neighbors,
):
    owner = kde if kernel == "canonical" else tabular
    density = owner.gaussian_log_density
    calls = []

    def observed_density(release, reference, bandwidth):
        calls.append((release.copy(), reference.copy(), bandwidth))
        return density(release, reference, bandwidth)

    monkeypatch.setattr(owner, "gaussian_log_density", observed_density)
    reference = ((0.0,),) * n
    step = math.log((n + math.exp(0.1)) / (n + 1))
    actual = run_local(kernel, reference, ((0.6,),) * 3, ((1.0,),), neighbors, 1.0)
    assert list(actual) == list(neighbors)
    for k in neighbors:
        assert actual[k] == pytest.approx([k * step], **TOL)
    assert len(calls) == 1  # One unchanged reference KDE for every requested k.
    np.testing.assert_array_equal(calls[0][0], [[0.6], [0.6], [0.6]])
    np.testing.assert_array_equal(calls[0][1], reference)
    assert calls[0][2] == 1.0


def clinical_age_frame(ages):
    """A literal clinical profile; only age varies, and background age SD is one."""
    data = {
        column: ["a" if column in CLINICAL_CATEGORICAL else 0.0] * len(ages)
        for column in CLINICAL_COLUMNS
    }
    data["age"] = list(ages)
    return pd.DataFrame(data)


def literal_encoded_age_rows(ages, encoding):
    """Declared expected coordinates, without calling the production encoder."""
    rows = []
    for age in ages:
        row = []
        for column in CLINICAL_COLUMNS:
            if column == "age":
                row.append(age)
            elif column in CLINICAL_CATEGORICAL:
                row.extend([1.0, 0.0] if encoding == "onehot" else [0.0])
            else:
                row.append(0.0)
        rows.append(row)
    return rows


@pytest.mark.parametrize("encoding,dimension", [("ordinal", 13), ("onehot", 18)])
def test_legacy_k1_and_k10_share_the_same_ordered_query_batch(monkeypatch, encoding, dimension):
    queries = tuple((x,) for x in PAIRED_QUERY)
    release = tuple((x,) for x in PAIRED_RELEASE)
    reference = ((-1.0,), (1.0,))
    h = (2 * (dimension + 2) / 4) ** (-1 / (dimension + 4))
    expected = scalar.add_one_log_ratios(reference, release, queries, (1, 10), h)
    calls = []
    local = covariance.local_influence

    def observed_local(b, c, q, neighbors, bandwidth):
        values = local(b, c, q, neighbors, bandwidth)
        calls.append((b.copy(), c.copy(), q.copy(), neighbors, bandwidth, values))
        return values

    monkeypatch.setattr(covariance, "local_influence", observed_local)
    names = tuple(f"mia_gen_lra_{encoding}_k{k}" for k in (1, 10))
    actual, metadata = covariance.density_attacks(
        clinical_age_frame(PAIRED_RELEASE),
        clinical_age_frame((-1.0, 1.0)),
        clinical_age_frame(PAIRED_QUERY),
        methods=names,
    )
    assert list(actual) == list(names)
    assert metadata["domias_covariance_fallback"] is None
    assert len(calls) == 1
    b, c, q, neighbors, bandwidth, raw = calls[0]
    assert neighbors == (1, 10)
    assert bandwidth == pytest.approx(h, **TOL)
    np.testing.assert_array_equal(b, literal_encoded_age_rows((-1.0, 1.0), encoding))
    np.testing.assert_array_equal(c, literal_encoded_age_rows(PAIRED_RELEASE, encoding))
    np.testing.assert_array_equal(q, literal_encoded_age_rows(PAIRED_QUERY, encoding))
    assert q.shape == (4, dimension)
    for k in (1, 10):
        assert raw[k] == pytest.approx(expected[k], **TOL)
        ranks = scalar.j10_midranks(tuple(expected[k]))
        assert actual[f"mia_gen_lra_{encoding}_k{k}"] == pytest.approx(ranks, **TOL)
        assert (
            actual[f"mia_gen_lra_{encoding}_k{k}"][0] == actual[f"mia_gen_lra_{encoding}_k{k}"][3]
        )  # Duplicate query rows remain paired in both outputs.
