"""J04 finite small-array paths; independent equations, not method fidelity approval.

No specific near-singular eta is required to trigger Cholesky failure. Observed
backend, eigenvalue, condition and path are JUnit properties, not performance.
"""

from __future__ import annotations

import json
import math
from decimal import Decimal, localcontext
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import gaussian_kde

from shadow_zoo import tabular
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.methods import configured
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS
from shadow_zoo.methods.mia.density_ratio import covariance

from .oracles import density_scalar as oracle

PROFILES = ("bank", "configured_half", "configured_two", "clinical")
CASES = (
    "low_release",
    "low_background",
    "simplex",
    "constant_release",
    "constant_background",
    "linear_release",
)
ETAS = (0.01, 1e-8, 1e-12, 2**-52, 0.0)
TOL = {"abs": 1e-12, "rel": 1e-10}
SQUARE = ((-1.0, -1.0), (-1.0, 1.0), (1.0, -1.0), (1.0, 1.0))
QUERIES = ((0.2, 0.3), (1.0, -0.5), (2.0, 2.0))


def literal_tables(profile, case):
    """Fully deterministic constructions also materialized in the private review."""
    d = 8 if profile == "clinical" else 2
    simplex = [tuple(float(i == j) for j in range(d)) for i in range(d)]
    simplex.insert(0, (0.0,) * d)
    if profile == "clinical":
        background = [
            tuple(float((-1) ** ((i & j).bit_count())) for j in range(1, 9)) for i in range(16)
        ]  # Orthogonal balanced sign columns.
        query = [(0.2,) * d, (1.0,) + (0.3,) * (d - 1), (2.0,) * d]
    else:
        # Side length2: sample covariance [[4/3,-2/3],[-2/3,4/3]].
        simplex = [(0.0, 0.0), (2.0, 0.0), (0.0, 2.0)]
        background, query = list(SQUARE), list(QUERIES)
    release = simplex
    if case == "low_release":
        release = simplex[:d]
    elif case == "low_background":
        background = background[:d]
    elif case == "constant_release":
        release = [(0.0,) * d] * (d + 1)
    elif case == "constant_background":
        background = [(0.0,) * d] * (d + 1)
        if profile == "clinical":
            release = [tuple(1e-8 * x for x in row) for row in release]
            query = [tuple(1e-8 * x for x in row) for row in query]
    elif case == "linear_release":
        release = [tuple(x for _ in range(d)) for x in (-1.0, 0.0, 1.0)]
        if d == 8:
            release += [(0.0,) * d] * 6
    return release, background, query


def _frame(rows, clinical):
    if not clinical:
        return pd.DataFrame(rows, columns=[f"x{i}" for i in range(len(rows[0]))])
    numeric = [c for c in COLUMNS if c not in CATEGORICAL]
    frame = pd.DataFrame(rows, columns=numeric)
    for c in CATEGORICAL:
        frame[c] = "a" if c == "prefecture" else 0
    return frame.loc[:, COLUMNS]


def _encoding(rows, background, clinical):
    # Expected-value side: scalar background population moments, no fitted()/transform().
    n, d = len(background), len(background[0])
    means = [math.fsum(row[j] for row in background) / n for j in range(d)]
    scales = [
        math.sqrt(math.fsum((row[j] - means[j]) ** 2 for row in background) / n) for j in range(d)
    ]
    scales = [max(s, 1e-8) if clinical else s if s > 0 else 1.0 for s in scales]
    return tuple(tuple((row[j] - means[j]) / scales[j] for j in range(d)) for row in rows)


def _request(profile, columns):
    return {
        "id": "j04-cov",
        "method": "tabular.mia.covariance_logratio",
        "parameters": {
            "columns": list(columns),
            "bandwidth": "scott",
            "denominator_floor": 1e-6,
            "fallback_bandwidth": 0.5 if profile == "configured_half" else 2.0,
        },
    }


def _audit(request, schema):
    """V2 admission after the source-bound 2026-10-20 finite fixture review."""
    from .fixture_v2_review import document

    package = Path(configured.__file__).resolve().parents[1]
    contract = configured.setting_contract(request, schema, "mia")
    return document(
        {configured.review_key(contract): contract},
        package,
        specification=Path(__file__).read_bytes(),
        spec_id="J04-finite-covariance",
        locations=[{"path": "methods/configured.py", "symbol": "predict_mia_bank"}],
        finding="V2 admission replaces v1; the literal independent equations, arrays, "
        "floors, fallback bandwidths and refusal assertions are unchanged.",
    )


def _run(profile, release, background, query):
    clinical = profile == "clinical"
    c, b, q = [_frame(rows, clinical) for rows in (release, background, query)]
    if clinical:
        out, detail = covariance.density_attacks(c, b, q, methods=("mia_domias_continuous",))
        return out["mia_domias_continuous"], detail["domias_covariance_fallback"], detail
    schema = TableSchema(tuple(c), tuple(c), ())
    if profile == "bank":
        out, detail = tabular.predict_bank(
            c, b, q, schema, {"methods": ["domias_numeric_covariance"]}
        )
        return out["domias_numeric_covariance"], detail["DOMIAS_covariance_fallback"], detail
    request = _request(profile, tuple(c))
    out, detail = configured.predict_mia_bank(
        c, b, q, schema, {"methods": [request], "static_audit": _audit(request, schema)}
    )
    method = detail["methods"]["j04-cov"]
    return out["j04-cov"], method["covariance_fallback"], method


def _observe(monkeypatch, profile):
    events = []
    module = covariance if profile == "clinical" else tabular if profile == "bank" else configured

    def observed(data, *args, **kwargs):
        try:
            kde = gaussian_kde(data, *args, **kwargs)
        except np.linalg.LinAlgError:
            events.append({"path": "LinAlgError"})
            raise
        events.append({"path": "covariance", "covariance": kde.covariance.tolist()})
        return kde

    monkeypatch.setattr(module, "gaussian_kde", observed)
    if profile == "clinical":
        native_rankdata = covariance.rankdata

        def observed_rankdata(values):
            events[-1]["rank_input"] = values.tolist()
            return native_rankdata(values)

        monkeypatch.setattr(covariance, "rankdata", observed_rankdata)
    return events


def _fallback_h(profile, background):
    if profile == "bank":
        return 0.75
    if profile == "clinical":
        d = len(background[0])
        return (len(background) * (d + 2) / 4) ** (-1 / (d + 4))
    return 0.5 if profile == "configured_half" else 2.0


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("role", ("release", "background"))
@pytest.mark.parametrize("regime", ("equal", "below"))
def test_n_at_or_below_d_is_contract_refusal_before_kde(monkeypatch, profile, role, regime):
    tables = list(literal_tables(profile, "low_" + role))
    if regime == "below":
        tables[0 if role == "release" else 1] = tables[0 if role == "release" else 1][:1]
    events = _observe(monkeypatch, profile)
    with pytest.raises(InputContractError) as failure:
        _run(profile, *tables)
    assert failure.value.details["role"] == role
    assert failure.value.details["observed"]["rows"] == (
        1 if regime == "below" else 8 if profile == "clinical" else 2
    )
    assert events == []  # No substitute covariance or fallback estimator was invoked.


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("case", ("constant_release", "constant_background", "linear_release"))
def test_n_greater_d_singular_uses_existing_floorless_fallback(monkeypatch, profile, case):
    tables = literal_tables(profile, case)
    events = _observe(monkeypatch, profile)
    actual, fallback, detail = _run(profile, *tables)
    assert fallback is True and events[-1]["path"] == "LinAlgError"
    c, b, q = [_encoding(rows, tables[1], profile == "clinical") for rows in tables]
    h = _fallback_h(profile, tables[1])
    raw = [
        oracle.isotropic_log_density(x, c, h) - oracle.isotropic_log_density(x, b, h) for x in q
    ]  # Effective floor0 despite requested floor1e-10/1e-6.
    if profile == "clinical":
        assert events[-1]["rank_input"] == pytest.approx(raw, abs=1e-12, rel=0.0)
    expected = oracle.j10_midranks(tuple(raw)) if profile == "clinical" else raw
    assert actual == pytest.approx(expected, **TOL)
    if profile.startswith("configured"):
        assert detail["parameters"]["denominator_floor"] == 1e-6
        assert detail["effective_bandwidth"] == h


@pytest.mark.parametrize("profile", PROFILES)
def test_non_degenerate_simplex_n_equals_d_plus_one_is_covariance(monkeypatch, profile):
    tables = literal_tables(profile, "simplex")
    events = _observe(monkeypatch, profile)
    actual, fallback, _ = _run(profile, *tables)
    assert fallback is False and [e["path"] for e in events] == ["covariance", "covariance"]
    c, b, queries = [_encoding(rows, tables[1], profile == "clinical") for rows in tables]
    d = len(c[0])
    if d == 2:
        fs, fb = 3 ** (-1 / 3), 4 ** (-1 / 3)
        hs = ((4 * fs / 3, -2 * fs / 3), (-2 * fs / 3, 4 * fs / 3))
        hb = ((4 * fb / 3, 0.0), (0.0, 4 * fb / 3))
        densities = [
            (oracle.covariance_density_2d(q, c, hs), oracle.covariance_density_2d(q, b, hb))
            for q in queries
        ]
        assert events[0]["covariance"] == pytest.approx(np.array(hs), **TOL)
    else:
        factor2 = 9 ** (-2 / 12)
        hs = [[factor2 * ((1 if i == j else 0) / 8 - 1 / 72) for j in range(8)] for i in range(8)]
        hb_variance = 16 / 15 * 16 ** (-2 / 12)
        # Direct Gaussian sums at 80 digits also retain q=(2,)*8 below float range.
        raw_precisions = []
        for precision in (60, 80):
            with localcontext() as ctx:
                ctx.prec = precision
                f = Decimal(repr(factor2))
                v = Decimal(repr(hb_variance))
                pi = Decimal(str(oracle._PI))
                current = []
                for q in queries:
                    terms = []
                    for row in c:
                        delta = [
                            Decimal(repr(a)) - Decimal(repr(x)) for a, x in zip(q, row, strict=True)
                        ]
                        quadratic = 8 * (sum(x * x for x in delta) + sum(delta) ** 2) / f
                        terms.append((-quadratic / 2).exp())
                    determinant = f**8 / (8**8 * 9)
                    ds = sum(terms) / (9 * (2 * pi) ** 4 * determinant.sqrt())
                    db = sum(
                        (
                            -(
                                sum(
                                    (Decimal(repr(a)) - Decimal(repr(x))) ** 2
                                    for a, x in zip(q, row, strict=True)
                                )
                            )
                            / (2 * v)
                        ).exp()
                        for row in b
                    ) / (len(b) * (2 * pi * v) ** 4)
                    current.append(ds.ln() - (db + Decimal("1e-10")).ln())
            raw_precisions.append(current)
        assert all(abs(a - b) < Decimal("1e-45") for a, b in zip(*raw_precisions, strict=True))
        raw = [float(value) for value in raw_precisions[-1]]
        assert events[0]["covariance"] == pytest.approx(np.array(hs), **TOL)
    floor = 1e-6 if profile.startswith("configured") else 1e-10
    if d == 2:
        raw = [math.log(ds) - math.log(db + floor) for ds, db in densities]
    if profile == "clinical":
        assert events[-1]["rank_input"] == pytest.approx(raw, abs=5e-10, rel=0.0)
    expected = oracle.j10_midranks(tuple(raw)) if profile == "clinical" else raw
    assert actual == pytest.approx(expected, **TOL)


@pytest.mark.parametrize("profile", PROFILES[:3])
@pytest.mark.parametrize("point", (0.0, 0.5, 2.0, 40.0))
def test_hand_scott_variance_and_requested_floor_including_decimal_tail(profile, point):
    # R={-1,1}: unbiased variance2 and Scott factor2^(-1/5).
    variance = 2 * 2 ** (-2 / 5)
    floor = "0.000001" if profile.startswith("configured") else "0.0000000001"
    actual, fallback, _ = _run(profile, [(-1.0,), (1.0,)], [(-1.0,), (1.0,)], [(point,)])
    assert fallback is False
    args = (str(point), ("-1", "1"), ("-1", "1"), repr(variance), repr(variance), floor)
    expected60 = oracle.j10_decimal_log_ratio_1d(*args, precision=60)
    expected80 = oracle.j10_decimal_log_ratio_1d(*args, precision=80)
    assert abs(expected60 - expected80) < 1e-50  # Independent precision convergence.
    assert actual == pytest.approx(
        [float(expected80)], abs=5e-10 if point == 40 else 1e-12, rel=0.0
    )
    if point != 40:
        direct = -math.log1p(float(floor) / oracle.j10_density_1d(point, (-1.0, 1.0), variance))
        assert direct == pytest.approx(float(expected80), **TOL)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("eta", ETAS)
def test_near_singular_records_backend_condition_and_observed_path(
    monkeypatch, record_property, profile, eta
):
    rho = 1 - eta
    _, background, queries = literal_tables(profile, "simplex")
    release = [
        tuple([row[0], rho * row[0] + math.sqrt(1 - rho * rho) * row[1], *row[2:]])
        for row in background
    ]
    events = _observe(monkeypatch, profile)
    covariance_matrix = np.cov(np.array(release).T)
    eigenvalues = np.linalg.eigvalsh(covariance_matrix)
    condition = float(np.linalg.cond(covariance_matrix))
    try:
        values, fallback, _ = _run(profile, release, background, queries)
    except ValueError as failure:
        assert (
            profile.startswith("configured")
            and str(failure) == "Configured MIA returned nonfinite scores"
        )
        path = "declared_nonfinite_output_refusal"
    else:
        assert np.isfinite(values).all()
        path = "recorded_isotropic_fallback" if fallback else "finite_covariance"
        if fallback:
            c, b, q = [
                _encoding(rows, background, profile == "clinical")
                for rows in (release, background, queries)
            ]
            h = _fallback_h(profile, background)
            raw = [
                oracle.isotropic_log_density(point, c, h)
                - oracle.isotropic_log_density(point, b, h)
                for point in q
            ]
            if profile == "clinical":
                assert events[-1]["rank_input"] == pytest.approx(raw, abs=1e-12, rel=0.0)
            expected = oracle.j10_midranks(tuple(raw)) if profile == "clinical" else raw
            assert values == pytest.approx(expected, **TOL)
    import scipy

    record_property(
        "j04_near_singular",
        json.dumps(
            {
                "eta": eta,
                "rho": rho,
                "min_eigenvalue": float(eigenvalues[0]),
                "condition": condition if math.isfinite(condition) else "infinite",
                "path": path,
                "kde_events": events,
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            },
            allow_nan=False,
        ),
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_non_linalg_failure_is_not_converted_to_fallback(monkeypatch, profile):
    module = covariance if profile == "clinical" else tabular if profile == "bank" else configured

    def diagnostic(*args, **kwargs):
        raise ValueError("j04-diagnostic-sentinel")

    monkeypatch.setattr(module, "gaussian_kde", diagnostic)
    with pytest.raises(ValueError, match="j04-diagnostic-sentinel"):
        _run(profile, *literal_tables(profile, "simplex"))
