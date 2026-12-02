"""J10 v1 finite equation checks, independent expectations and actual calls separated.

Ordinary |x|<=3, h in [0.5,2], scalar Scott fixtures and floors <=1e-6 use
atol=1e-12/rtol=1e-10. Decimal tails use an explicit absolute error budget.
Neither finite fixtures nor source-bound test audit metadata approve a method.
"""

from __future__ import annotations

import ast
import math
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import gaussian_kde

from shadow_zoo import tabular
from shadow_zoo.contracts import TableSchema
from shadow_zoo.methods import configured
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS
from shadow_zoo.methods.mia.density_ratio import covariance
from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density
from shadow_zoo.methods.mia.local_influence.kde import local_influence

from .oracles import density_scalar as oracle

TOL = {"abs": 1e-12, "rel": 1e-10}
GAUSSIANS = (tabular.gaussian_log_density, gaussian_log_density)
LOCALS = (tabular.local_influence, local_influence)
SCHEMA = TableSchema(("x",), ("x",), ())
TAILS = (
    ("40", ("1",), ("0",), "1", "1", "0", "39.5"),
    ("2000", ("1",), ("0",), "1", "1", "0", "1999.5"),
    ("1", ("0", "1"), ("0",), "1", "1", "0", None),
    ("1", ("0", "0", "1"), ("0", "0"), "1", "1", "0", None),
    ("2", ("-1", "1"), ("-1", "1"), "1.5", "1.5", "0.000001", None),
)


def _audit(request):
    """V2 admission after the source-bound 2026-10-20 finite fixture review."""
    from .fixture_v2_review import document

    package = Path(configured.__file__).resolve().parents[1]
    contract = configured.setting_contract(request, SCHEMA, "mia")
    return document(
        {configured.review_key(contract): contract},
        package,
        specification=Path(__file__).read_bytes(),
        spec_id="J10-finite-formula",
        locations=[{"path": "methods/configured.py", "symbol": "predict_mia_bank"}],
        finding="V2 admission replaces v1; the literal independent equations, arrays, "
        "floors, fallback bandwidths and refusal assertions are unchanged.",
    )


def test_oracle_imports_only_standard_scalar_dependencies():
    imports = set()
    for node in ast.walk(ast.parse(Path(oracle.__file__).read_text())):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module)
    assert imports == {"__future__", "math", "decimal"}


@pytest.mark.parametrize("kernel", GAUSSIANS, ids=("bank", "methods"))
@pytest.mark.parametrize("point", (-2.0, 0.0, 1.0, 3.0))
def test_unit_gaussian_ratio_has_hand_linear_form(kernel, point):
    expected = point - 0.5
    assert oracle.j10_log_ratio_1d(point, (1.0,), (0.0,), 1.0, 1.0) == pytest.approx(
        expected, **TOL
    )
    query = np.array([[point]])
    actual = kernel(query, np.array([[1.0]]), 1.0) - kernel(query, np.array([[0.0]]), 1.0)
    assert actual == pytest.approx([expected], **TOL)
    assert abs(-expected - expected) > 1e-3  # Swapping numerator/base is detectable.


@pytest.mark.parametrize("kernel", GAUSSIANS, ids=("bank", "methods"))
@pytest.mark.parametrize("bandwidth", (0.5, 1.0, 2.0))
@pytest.mark.parametrize("n", (1, 2))
def test_scalar_kernel_normalization_and_bandwidth(kernel, bandwidth, n):
    expected = -math.log(math.sqrt(2 * math.pi) * bandwidth) - 1 / (2 * bandwidth**2)
    reference = ((0.0,),) * n
    assert oracle.isotropic_log_density((1.0,), reference, bandwidth) == pytest.approx(
        expected, **TOL
    )
    assert kernel(np.array([[1.0]]), np.array(reference), bandwidth) == pytest.approx(
        [expected], **TOL
    )
    if n == 2:
        assert abs(expected + math.log(n) - expected) > 0.1
    if bandwidth != 1:
        wrong_kernel = -math.log(math.sqrt(2 * math.pi) * bandwidth) - 1 / (2 * bandwidth)
        assert abs(wrong_kernel - expected) > 0.1


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "methods"))
@pytest.mark.parametrize("n", (1, 2))
def test_literal_add_one_n_and_n_plus_one(local, n):
    expected = math.log((n + math.exp(0.5)) / (n + 1))
    reference = ((0.0,),) * n
    direct = oracle.add_one_log_ratios(reference, ((1.0,),), ((1.0,),), (1,), 1.0)
    assert direct[1] == pytest.approx([expected], **TOL)
    actual = local(np.array(reference), np.array([[1.0]]), np.array([[1.0]]), (1,), 1.0)
    assert actual[1] == pytest.approx([expected], **TOL)
    assert abs(math.log((n + math.exp(0.5)) / n) - expected) > 0.1


@pytest.mark.parametrize("floor", (1e-10, 1e-6))
def test_scott_covariance_floor_has_hand_identical_density_form(floor):
    reference, points = (-1.0, 1.0), (0.0, 0.5, 2.0)
    variance = 2 * 2 ** (-2 / 5)
    assert oracle.j10_scott_variance_1d(reference) == pytest.approx(variance, **TOL)
    kde = gaussian_kde(np.array(reference))  # Actual-value side only.
    assert kde.covariance[0, 0] == pytest.approx(variance, **TOL)
    expected = [-math.log1p(floor / oracle.j10_density_1d(x, reference, variance)) for x in points]
    for x, value in zip(points, expected, strict=True):
        assert oracle.j10_log_ratio_1d(
            x, reference, reference, variance, variance, floor
        ) == pytest.approx(value, **TOL)
        assert value != 0.0  # Removing floor is observable even for identical KDEs.
    frame, query = pd.DataFrame({"x": reference}), pd.DataFrame({"x": points})
    if floor == 1e-10:
        actual, detail = tabular.predict_bank(
            frame, frame, query, SCHEMA, {"methods": ["domias_numeric_covariance"]}
        )
        values = actual["domias_numeric_covariance"]
        assert detail["DOMIAS_covariance_fallback"] is False
    else:
        request = {
            "id": "covariance",
            "method": "tabular.mia.covariance_logratio",
            "parameters": {
                "columns": ["x"],
                "bandwidth": "scott",
                "denominator_floor": floor,
                "fallback_bandwidth": 0.75,
            },
        }
        actual, detail = configured.predict_mia_bank(
            frame, frame, query, SCHEMA, {"methods": [request], "static_audit": _audit(request)}
        )
        values = actual["covariance"]
        assert detail["methods"]["covariance"]["covariance_fallback"] is False
    assert values == pytest.approx(expected, **TOL)


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "methods"))
def test_fixed_h_and_covariance_refit_are_distinct_estimators(local):
    reference, added, point = (-1.0, 1.0), 2.0, 1.0
    old_variance = oracle.j10_scott_variance_1d(reference)
    new_variance = oracle.j10_scott_variance_1d(reference + (added,))
    fixed = oracle.j10_log_ratio_1d(
        point, reference + (added,), reference, old_variance, old_variance
    )
    refit = oracle.j10_log_ratio_1d(
        point, reference + (added,), reference, new_variance, old_variance
    )
    actual_fixed = local(
        np.array(reference)[:, None],
        np.array([[point]]),
        np.array([[added]]),
        (1,),
        math.sqrt(old_variance),
    )[1][0]
    actual_refit = (
        gaussian_kde(np.array(reference + (added,))).logpdf([point])[0]
        - gaussian_kde(np.array(reference)).logpdf([point])[0]
    )
    assert actual_fixed == pytest.approx(fixed, **TOL)
    assert actual_refit == pytest.approx(refit, **TOL)
    assert abs(fixed - refit) > 1e-3


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "methods"))
def test_k_sign_reversal_is_not_monotonic(local):
    expected = {
        1: math.log((1 + math.exp(0.1)) / 2),
        2: math.log((1 + math.exp(0.1)) * (1 + math.exp(-1.1)) / 4),
    }
    direct = oracle.add_one_log_ratios(((0.0,),), ((0.6,), (-0.6,)), ((1.0,),), (1, 2), 1)
    actual = local(np.array([[0.0]]), np.array([[0.6], [-0.6]]), np.array([[1.0]]), (1, 2), 1)
    for k in (1, 2):
        assert direct[k] == pytest.approx([expected[k]], **TOL)
        assert actual[k] == pytest.approx([expected[k]], **TOL)
    assert expected[1] > 0 > expected[2]


@pytest.mark.parametrize("local", LOCALS, ids=("bank", "methods"))
def test_lexicographic_tie_is_permutation_invariant_but_not_reflection_invariant(local):
    values = []
    for reference, release, exponent in ((-1.0, (-1.0, 1.0), -0.5), (1.0, (1.0, -1.0), 1.5)):
        expected = math.log((1 + math.exp(exponent)) / 2)
        for order in (release, release[::-1]):
            direct = oracle.add_one_log_ratios(
                ((reference,),), tuple((x,) for x in order), ((0.0,),), (1,), 1
            )
            actual = local(
                np.array([[reference]]), np.array(order)[:, None], np.array([[0.0]]), (1,), 1
            )[1]
            assert direct[1] == pytest.approx([expected], **TOL)
            assert actual == pytest.approx([expected], **TOL)
        values.append(expected)
    assert abs(values[0] - values[1]) > 0.1


def test_native_rank_scale_uses_n_plus_one_and_explicit_midranks():
    def frame(xs):
        data = {column: ["a" if column in CATEGORICAL else 0.0] * len(xs) for column in COLUMNS}
        data["age"] = list(xs)
        return pd.DataFrame(data)

    h = (2 * (len(COLUMNS) + 2) / 4) ** (-1 / (len(COLUMNS) + 4))
    raw = oracle.add_one_log_ratios(
        ((-1.0,), (1.0,)), ((0.0,),), ((-2.0,), (0.0,), (0.0,), (2.0,)), (1,), h
    )[1]
    assert raw[0] == raw[3] < raw[1] == raw[2]
    expected = oracle.j10_midranks(tuple(raw))
    assert expected == [0.3, 0.7, 0.7, 0.3]
    assert oracle.j10_midranks(tuple(raw), extra_denominator=0) == [0.375, 0.875, 0.875, 0.375]
    result, _ = covariance.density_attacks(
        frame((0.0,)),
        frame((-1.0, 1.0)),
        frame((-2.0, 0.0, 0.0, 2.0)),
        methods=("mia_gen_lra_ordinal_k1",),
    )
    assert result["mia_gen_lra_ordinal_k1"] == pytest.approx(expected, **TOL)


@pytest.mark.parametrize("case", TAILS, ids=("tail40", "tail2000", "n1", "n2", "floor"))
def test_decimal_precision_convergence_with_explicit_error_budget(case):
    point, release, reference, hs, hr, floor, closed_form = case
    values = [
        oracle.j10_decimal_log_ratio_1d(
            point, release, reference, hs, hr, floor, precision=precision
        )
        for precision in (30, 60, 80)
    ]
    with localcontext() as ctx:
        ctx.prec = 90
        if closed_form is not None:
            expected = Decimal(closed_form)
        elif floor == "0":
            n = Decimal(len(reference))
            expected = ((n + Decimal("0.5").exp()) / (n + 1)).ln()
        else:
            # Independent density evaluation using one symmetric closed-form pair.
            q, variance = Decimal(point), Decimal(hs)
            density = (
                (-((q + 1) ** 2) / (2 * variance)).exp() + (-((q - 1) ** 2) / (2 * variance)).exp()
            ) / (2 * (2 * oracle._PI * variance).sqrt())
            expected = -(1 + Decimal(floor) / density).ln()
        errors = [abs(v - expected) for v in values]
        assert errors[0] < Decimal("1e-20")
        assert errors[1] < Decimal("1e-50")
        assert errors[2] < Decimal("1e-70")
        assert errors[1] <= errors[0] and errors[2] <= errors[1]
    if closed_form is not None:
        for kernel in GAUSSIANS:
            actual = kernel(np.array([[float(point)]]), np.array(release, float)[:, None], 1)
            actual -= kernel(np.array([[float(point)]]), np.array(reference, float)[:, None], 1)
            # Tail log subtraction has an absolute, not relative-density, budget.
            assert actual == pytest.approx([float(values[-1])], abs=1e-9, rel=0)


@pytest.mark.parametrize("index", (0, 1), ids=("bank", "methods"))
def test_large_h_density_ratio_one_and_local_zero_are_conditional_limits(index):
    errors = []
    for h in (10.0, 1000.0, 1_000_000.0):
        ratio = oracle.j10_log_ratio_1d(0.25, (1.0,), (0.0,), h * h, h * h)
        direct = oracle.add_one_log_ratios(((0.0,),), ((1.0,),), ((0.25,),), (1,), h)[1][0]
        actual_ratio = GAUSSIANS[index](np.array([[0.25]]), np.array([[1.0]]), h)
        actual_ratio -= GAUSSIANS[index](np.array([[0.25]]), np.array([[0.0]]), h)
        actual_local = LOCALS[index](
            np.array([[0.0]]), np.array([[1.0]]), np.array([[0.25]]), (1,), h
        )[1]
        assert actual_ratio == pytest.approx([ratio], **TOL)
        assert actual_local == pytest.approx([direct], **TOL)
        errors.append((abs(math.exp(ratio) - 1), abs(direct)))
    assert all(errors[i + 1][j] < errors[i][j] for i in (0, 1) for j in (0, 1))
    assert max(errors[-1]) < 1e-12


def test_subnormal_configured_bandwidth_refuses_public_nonfinite_scores():
    request = {
        "id": "tiny",
        "method": "tabular.mia.gaussian_logratio",
        "parameters": {"columns": ["x"], "bandwidth": 5e-324},
    }
    release, background = pd.DataFrame({"x": (-1.0, 1.0)}), pd.DataFrame({"x": (-2.0, 2.0)})
    with np.errstate(all="ignore"), pytest.raises(ValueError, match="nonfinite scores"):
        configured.predict_mia_bank(
            release,
            background,
            pd.DataFrame({"x": (0.0,)}),
            SCHEMA,
            {"methods": [request], "static_audit": _audit(request)},
        )
    # Current raw helpers are not asserted finite here; J05 early-domain work is separate.
