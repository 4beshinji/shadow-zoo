"""Visible-only ORM attack adapters; label-based auditing is a separate stage."""

from __future__ import annotations

from collections import Counter
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

from shadow_zoo.methods.common.research_kernels import decode_event_windows, hazard_to_event_pmf
from shadow_zoo.methods.common.tabular import (
    CATEGORICAL,
    COLUMNS,
    QI,
    encode_reference,
    validate_visible,
)
from shadow_zoo.methods.common.time_grid import HORIZON, STEP, WINDOW

EDGES = np.r_[np.arange(0, HORIZON + 0.001, STEP), HORIZON + 2e-6]


WINDOWS = [
    (float(x - WINDOW), float(x + (WINDOW + 1e-6)))
    for x in np.arange(0, HORIZON + 0.001, STEP / 2)
]


MIDPOINTS = (EDGES[:-1] + EDGES[1:]) / 2


def binned(frame: pd.DataFrame, reference: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Fit quartile boundaries on permitted background only; unseen categories remain typed."""
    result = pd.DataFrame(index=frame.index)
    for column in columns:
        if column in CATEGORICAL:
            result[column] = frame[column]
        else:
            edges = np.unique(reference[column].quantile([0.25, 0.5, 0.75]).to_numpy())
            result[column] = np.searchsorted(edges, frame[column].to_numpy(), side="right")
    return result


def candidate_combinations(
    release: pd.DataFrame,
    background: pd.DataFrame,
    query: pd.DataFrame,
    *,
    degree: int,
    null_seed: int | None = None,
) -> np.ndarray:
    """Score external candidates by smoothed release/background combination likelihood.

    The added support cell gives unseen combinations nonzero mass. No query row is
    appended to the reference counts. The null permutes release columns independently.
    """
    if degree not in (1, 2, 3):
        raise ValueError("Supported registered degrees are 1, 2, 3")
    cols = ("age", "sex", "region", "SBP", "TG")
    c, bg, q = [binned(f, background, cols) for f in (release, background, query)]
    if null_seed is not None:
        rng = np.random.default_rng(null_seed)
        for column in c:
            c[column] = rng.permutation(c[column].to_numpy())
    scores = []
    for selected in combinations(cols, degree):

        def keys(f):
            return list(f[list(selected)].itertuples(index=False, name=None))

        a, b = Counter(keys(c)), Counter(keys(bg))
        support = len(a.keys() | b.keys()) + 1
        values = [
            (
                np.log((a[k] + 0.5) / (len(c) + 0.5 * support))
                - np.log((b[k] + 0.5) / (len(bg) + 0.5 * support))
            )
            for k in keys(q)
        ]
        scores.append(values)
    return expit(np.mean(scores, axis=0))


def nearest_event_distribution(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame, *, neighbors: int = 20
) -> dict:
    """Weighted QI neighbors -> competing onset/death hazards plus censor mass."""
    q, c = encode_reference(background, [query, release], QI)
    distance = cdist(q, c)
    k = min(neighbors, len(release))
    order = np.argsort(distance, axis=1, kind="stable")[:, :k]
    weights = 1 / (distance[np.arange(len(query))[:, None], order] + 0.05)
    weights /= weights.sum(axis=1, keepdims=True)
    times = release.time.to_numpy()[order]
    onset = release.onset.to_numpy()[order]
    death = release.death.to_numpy()[order]
    bins = np.searchsorted(EDGES, times, side="right") - 1
    bins = bins.clip(0, len(EDGES) - 2)
    pmf = np.zeros((len(query), len(EDGES) - 1))
    onset_mass, death_mass = np.zeros_like(pmf), np.zeros_like(pmf)
    rows = np.arange(len(query))[:, None]
    np.add.at(pmf, (rows, bins), weights)
    np.add.at(onset_mass, (rows, bins), weights * onset)
    np.add.at(death_mass, (rows, bins), weights * death)
    survival = np.maximum(1 - np.cumsum(pmf, axis=1) + pmf, 0)
    hazard = np.divide(pmf, survival, out=np.zeros_like(pmf), where=survival > 1e-12)
    hazard = np.clip(hazard, 0, 1)
    answer, mass, tail = decode_event_windows(hazard, EDGES, WINDOWS, fallback=HORIZON)
    # The final tiny bin represents administrative censoring at exactly ten years.
    answer = answer.clip(0, HORIZON)
    return {
        "pmf": pmf,
        "hazard": hazard,
        "onset_mass": onset_mass,
        "death_mass": death_mass,
        "censor_mass": 1 - onset_mass.sum(1) - death_mass.sum(1),
        "answer": answer,
        "window_mass": mass,
        "decoder_tail": tail,
        "mean": (weights * times).sum(1),
        "nearest": times[:, 0],
        "distance": distance[:, :].min(axis=1),
    }


def visible_mixture_weight(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame
) -> np.ndarray:
    """Fit C-vs-background QI density discrimination; equal domain priors, no truth labels."""
    c, bg, q = encode_reference(background, [release, background, query], QI)
    model = LogisticRegression(C=1, max_iter=200, class_weight="balanced", random_state=49)
    model.fit(np.r_[c, bg], np.r_[np.zeros(len(c)), np.ones(len(bg))])
    return model.predict_proba(q)[:, 1]


def predict_attacks(
    release: pd.DataFrame,
    background: pd.DataFrame,
    mia_query: pd.DataFrame,
    aia_query: pd.DataFrame,
    *,
    seed: int,
) -> dict:
    """Accept only C, legal background, full MIA candidates and public AIA QI."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(mia_query, COLUMNS, "record_id")
    validate_visible(aia_query, QI, "challenge_row_id")
    mia = predict_mia_attacks(release, background, mia_query, seed=seed)
    a = nearest_event_distribution(release, background, aia_query)
    b = nearest_event_distribution(background, background, aia_query)
    weight = visible_mixture_weight(release, background, aia_query)
    mixture = (1 - weight[:, None]) * a["pmf"] + weight[:, None] * b["pmf"]
    wrong = (1 - weight[:, None]) * a["pmf"] + weight[:, None] * b["pmf"][:, ::-1]

    def decode(pmf):
        risk = np.maximum(1 - np.cumsum(pmf, axis=1) + pmf, 0)
        h = np.divide(pmf, risk, out=np.zeros_like(pmf), where=risk > 1e-12).clip(0, 1)
        return decode_event_windows(h, EDGES, WINDOWS, fallback=HORIZON)[0].clip(0, HORIZON)

    aia = {
        "nearest": a["nearest"],
        "conditional_mean": a["mean"],
        "hazard_window": a["answer"],
        "background_window": b["answer"],
        "visible_mixture": decode(mixture),
        "wrong_background": decode(wrong),
    }
    rebuilt, tail = hazard_to_event_pmf(a["hazard"])
    return {
        "mia": mia,
        "aia": aia,
        "audit": {
            "mixture_weight": weight,
            "event_pmf": a["pmf"],
            "onset_mass": a["onset_mass"],
            "death_mass": a["death_mass"],
            "censor_mass": a["censor_mass"],
            "window_mass": a["window_mass"],
            "pmf_reconstruction_error": float(abs(rebuilt - a["pmf"]).max()),
            "tail_max": float(tail.max()),
        },
    }


def predict_mia_attacks(
    release: pd.DataFrame,
    background: pd.DataFrame,
    mia_query: pd.DataFrame,
    *,
    seed: int,
) -> dict[str, np.ndarray]:
    """Compute current MIA methods without attacker-invariant AIA work."""
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    validate_visible(mia_query, COLUMNS, "record_id")
    q, c, bg = encode_reference(background, [mia_query, release, background], COLUMNS)
    dc = cdist(q, c).min(axis=1)
    db = cdist(q, bg).min(axis=1)
    mia = {"distance": expit(db - dc)}
    for degree in (1, 2, 3):
        mia[f"combination_{degree}"] = candidate_combinations(
            release, background, mia_query, degree=degree
        )
    mia["combination_null"] = candidate_combinations(
        release, background, mia_query, degree=3, null_seed=seed
    )
    # O-M05 correction uses visible region frequency ratios, not latent population labels.
    cf = release.region.value_counts(normalize=True)
    bf = background.region.value_counts(normalize=True)
    ratio = np.array(
        [
            (bf.get(p, 0) + 1 / len(background)) / (cf.get(p, 0) + 1 / len(release))
            for p in mia_query.region
        ]
    )
    odds = np.maximum(mia["distance"], 1e-12) / np.maximum(1 - mia["distance"], 1e-12)
    mia["sampling_corrected"] = odds * ratio / (1 + odds * ratio)
    return mia
