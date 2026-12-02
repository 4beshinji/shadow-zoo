"""Visible-input mechanisms for the capability-gap follow-through experiment.

These are Zoo adapters. Paper identities and solver parity are audited separately."""

from __future__ import annotations

import numpy as np
from scipy.stats import gaussian_kde, rankdata

from shadow_zoo.input_contracts import InputContractError
from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, encode_reference
from shadow_zoo.methods.mia.local_influence.kde import local_influence


def ordinal_reference(background, frames, columns=COLUMNS):
    """Background-fitted ordinal encoding; unknown levels use a separate code."""
    outputs = [[] for _ in frames]
    for col in columns:
        if col in CATEGORICAL:
            mapping = {v: i for i, v in enumerate(sorted(background[col].unique()))}
            base = background[col].map(mapping).to_numpy(float)
            values = [f[col].map(mapping).fillna(len(mapping)).to_numpy(float) for f in frames]
        else:
            base = background[col].to_numpy(float)
            values = [f[col].to_numpy(float) for f in frames]
        mean, scale = base.mean(), max(base.std(), 1e-8)
        for output, value in zip(outputs, values, strict=True):
            output.append((value - mean) / scale)
    return [np.column_stack(x) for x in outputs]


METHODS = ("mia_domias_continuous", *(
    f"mia_gen_lra_{encoding}_k{k}" for encoding in ("ordinal", "onehot") for k in (1, 10)
))


def density_attacks(release, background, query, *, methods=None):
    """DOMIAS covariance KDE on continuous columns; Gen-LRA fixed-bandwidth adapters.

    DOMIAS's author denominator adds 1e-10 in density space. The stable log
    version retains it. Mixed one-hot KDE is a different estimator, not a clone.
    """
    methods = METHODS if methods is None else tuple(methods)
    if not methods or len(set(methods)) != len(methods) or set(methods) - set(METHODS):
        raise ValueError("Unknown or duplicate density setting")
    numeric = tuple(c for c in COLUMNS if c not in CATEGORICAL)
    # A release can be rank deficient (e.g. constant time): explicit regularized
    # fallback is separately named and recorded by the caller.
    outputs, fallback = {}, None
    if "mia_domias_continuous" in methods:
        for role, frame in (("release", release), ("background", background)):
            if len(frame) <= len(numeric):
                raise InputContractError(
                    "mia_domias_continuous", role,
                    "covariance KDE requires rows > numeric dimensions",
                    rows=len(frame), numeric_dimensions=len(numeric),
                )
        c, b, q = ordinal_reference(background, [release, background, query], numeric)
        try:
            gc, gb = gaussian_kde(c.T), gaussian_kde(b.T)
            domias = gc.logpdf(q.T) - np.logaddexp(gb.logpdf(q.T), np.log(1e-10))
            fallback = False
        except np.linalg.LinAlgError:
            from shadow_zoo.methods.mia.density_ratio.gaussian import gaussian_log_density

            h = (len(b) * (b.shape[1] + 2) / 4) ** (-1 / (b.shape[1] + 4))
            domias = gaussian_log_density(q, c, h) - gaussian_log_density(q, b, h)
            fallback = True
        # Midranks preserve ordering without sigmoid saturation adding ties.
        outputs["mia_domias_continuous"] = rankdata(domias) / (len(domias) + 1)
    for encoding, encoder in (("ordinal", ordinal_reference), ("onehot", encode_reference)):
        neighbors = tuple(k for k in (1, 10) if f"mia_gen_lra_{encoding}_k{k}" in methods)
        if not neighbors:
            continue
        if max(neighbors) > len(release):
            raise InputContractError(
                f"mia_gen_lra_{encoding}_k{max(neighbors)}", "release",
                "neighbor count exceeds reference rows",
                rows=len(release), neighbors=max(neighbors),
            )
        c, b, q = encoder(background, [release, background, query], COLUMNS)
        h = (len(b) * (b.shape[1] + 2) / 4) ** (-1 / (b.shape[1] + 4))
        values = local_influence(b, c, q, neighbors, h)
        for k, value in values.items():
            outputs[f"mia_gen_lra_{encoding}_k{k}"] = rankdata(value) / (len(value) + 1)
    return {m: outputs[m] for m in methods}, {"domias_covariance_fallback": fallback}
