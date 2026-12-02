"""Exchange event times among synthetic rows with similar fitted onset risk.

The risk model is fitted only to the caller's parent release. Event indicators,
clinical profiles, and the multiset of event times remain intact."""

from __future__ import annotations

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import detected_rare

COX_COLUMNS = ("age", "sex", "BMI", "SBP", "log_TG", "HDL", "log_ALT", "FPG", "smoking")


def method_specs() -> dict[str, dict]:
    return {
        "golden_risk_time_exchange_b08_p05": {
            "kind": "risk_time_exchange",
            "risk_bins": 8,
            "fraction": 0.05,
        },
        "golden_risk_time_exchange_b08_p15": {
            "kind": "risk_time_exchange",
            "risk_bins": 8,
            "fraction": 0.15,
        },
        "golden_risk_time_exchange_b16_p15": {
            "kind": "risk_time_exchange",
            "risk_bins": 16,
            "fraction": 0.15,
        },
        "golden_risk_time_exchange_b08_p30": {
            "kind": "risk_time_exchange",
            "risk_bins": 8,
            "fraction": 0.30,
        },
    }


def _risk(release: pd.DataFrame) -> np.ndarray:
    frame = release.loc[
        :, ["age", "sex", "BMI", "SBP", "HDL", "FPG", "smoking", "time", "onset"]
    ].copy()
    frame["log_TG"] = np.log(np.clip(release.TG.to_numpy(float), 1e-8, None))
    frame["log_ALT"] = np.log(np.clip(release.ALT.to_numpy(float), 1e-8, None))
    frame = frame.loc[:, [*COX_COLUMNS, "time", "onset"]]
    from lifelines import CoxPHFitter

    model = CoxPHFitter(penalizer=0.01)
    model.fit(frame, duration_col="time", event_col="onset")
    risk = model.predict_log_partial_hazard(frame).to_numpy(float).ravel()
    if not np.isfinite(risk).all():
        raise ValueError("Fitted onset risk is not finite")
    return risk


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Swap only event times within risk quantile bins of the caller's release."""
    member, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Release/member row count mismatch")
    if recipe.get("kind") != "risk_time_exchange":
        raise ValueError("Unknown risk time exchange mechanism")
    bins, fraction, seed = int(recipe["risk_bins"]), float(recipe["fraction"]), int(recipe["seed"])
    if not 2 <= bins <= 64 or not np.isfinite(fraction) or not 0 < fraction <= 1:
        raise ValueError("Invalid risk time exchange configuration")
    if not 0 <= seed < 2**32:
        raise ValueError("seed must be uint32")
    original = release.loc[:, COLUMNS].reset_index(drop=True)
    rare = detected_rare(original, schema["rare_detector"])
    risk = _risk(original)
    quantiles = np.quantile(risk, np.linspace(0, 1, bins + 1)[1:-1])
    labels = np.searchsorted(quantiles, risk, side="right")
    donor = np.arange(len(original))
    rng = np.random.default_rng(seed)
    groups = pd.DataFrame(
        {"rare": rare, "onset": original.onset, "death": original.death, "risk_bin": labels}
    )
    pairs = 0
    for (is_rare, onset, death, _), positions in groups.groupby(
        ["rare", "onset", "death", "risk_bin"], sort=True
    ).indices.items():
        if is_rare or not (onset or death) or len(positions) < 2:
            continue
        count = min(len(positions) // 2, round(fraction * len(positions) / 2))
        if not count:
            continue
        chosen = rng.choice(positions, 2 * count, replace=False)
        for left, right in chosen.reshape(-1, 2):
            donor[left], donor[right] = right, left
        pairs += count
    out = original.copy()
    out["time"] = original.time.to_numpy()[donor]
    validate_visible(out, COLUMNS)
    if not np.array_equal(detected_rare(out, schema["rare_detector"]), rare):
        raise ValueError("Detected rare state changed during time exchange")
    return out, {
        "kind": recipe["kind"],
        "risk_bins": bins,
        "fraction": fraction,
        "seed": seed,
        "pairs": pairs,
        "changed_time_rows": int(np.count_nonzero(out.time.to_numpy() != original.time.to_numpy())),
        "risk_model": "parent_release_cox_penalizer_0.01",
        "detected_rare": int(rare.sum()),
    }
