"""ARF30 fitting, detector-based rare rows and conditional event times.

All random seeds are supplied by the caller; no default seed is stored here."""

from __future__ import annotations

import io
from importlib.metadata import version

import numpy as np
import pandas as pd

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible

NUMERIC = ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG")


PREDICTORS = ("age", "BMI", "SBP", "FPG", "TG", "HDL", "ALT")


BLOCKS = (("age", "sex", "region", "smoking"), ("BMI", "SBP", "FPG"), ("TG", "HDL", "ALT"))


CATEGORIES = ("sex", "region", "smoking")


OUTCOMES = ("time", "onset", "death")


def historical_csv(frame: pd.DataFrame) -> pd.DataFrame:
    """Round-trip values through the 15-digit CSV writer and default reader."""
    return pd.read_csv(io.StringIO(frame.to_csv(index=False, float_format="%.15g")))


def fit_arf(member: pd.DataFrame, schema: dict, seed: int) -> pd.DataFrame:
    """Fit ARF30 and draw rows, using the caller seed for both fit and forge."""
    from arfpy.arf import arf

    validate_visible(member, COLUMNS)
    if version("arfpy") != "0.1.1":
        raise ValueError("Expected arfpy 0.1.1")
    source = member.loc[:, COLUMNS].copy()
    levels = sorted(source.region.astype(str).unique())
    source["region"] = source.region.map(dict(zip(levels, range(len(levels))))).astype(
        float
    )
    state = np.random.get_state()
    compatibility = not hasattr(np, "in1d")
    if compatibility:
        np.in1d = np.isin
    try:
        np.random.seed(seed)
        model = arf(source, num_trees=30, random_state=seed, verbose=False, n_jobs=1)
        model.forde()
        np.random.seed(seed)
        result = model.forge(2 * len(member))
    finally:
        np.random.set_state(state)
        if compatibility:
            del np.in1d
    codes = result.region.to_numpy(float).round().astype(int).clip(0, len(levels) - 1)
    result["region"] = np.asarray(levels)[codes]
    for c in ("sex", "smoking", "onset", "death"):
        result[c] = result[c].round().clip(0, 1).astype(int)
    result["age"] = result.age.round().clip(*schema["age_range"]).astype(int)
    for c, limits in schema["ranges"].items():
        result[c] = result[c].clip(*limits)
    result["time"] = result.time.clip(0.01, 10)
    result.loc[result.onset.eq(1) & result.death.eq(1), "death"] = 0
    return historical_csv(result.iloc[: len(member)].loc[:, COLUMNS])


def detected_rare(frame: pd.DataFrame, detector: dict) -> np.ndarray:
    values = frame.loc[:, detector["columns"]].to_numpy(float) - np.asarray(detector["mu"])
    squared = np.einsum("ij,jk,ik->i", values, np.linalg.pinv(detector["sigma"]), values)
    return np.sqrt(np.clip(squared, 0, None)) >= detector["band"]["lo"]


class ConditionalEvents:
    """Weighted rare/background logistic events and empirical log-time residuals."""

    def __init__(self, member: pd.DataFrame, background: pd.DataFrame):
        frame = pd.concat([member, background], ignore_index=True)
        self.mean = frame.loc[:, PREDICTORS].mean().to_numpy()
        self.scale = frame.loc[:, PREDICTORS].std(ddof=0).replace(0, 1).to_numpy()
        x = self.design(frame)
        weights = np.r_[
            np.full(len(member), 0.8 / len(member)), np.full(len(background), 0.2 / len(background))
        ] * len(frame)
        penalty = np.eye(x.shape[1])
        penalty[0, 0] = 0
        self.rates = [float(member[c].mean()) for c in ("onset", "death")]
        self.beta, self.time_beta, self.residuals = {}, {}, {}
        days = np.rint(frame.time.to_numpy() * 365.25).astype(int)
        # Visible administrative endpoint; events fall at least one day earlier.
        self.horizon_days = max(int(days.max()), 2)
        for cause in ("onset", "death"):
            y = frame[cause].to_numpy(float)
            beta = np.zeros(x.shape[1])
            for _ in range(60):
                probability = 1 / (1 + np.exp(-np.clip(x @ beta, -30, 30)))
                w = np.maximum(probability * (1 - probability), 1e-6) * weights
                hessian = x.T @ (x * w[:, None]) + penalty
                gradient = x.T @ ((y - probability) * weights) - penalty @ beta
                step = self.solve(hessian, gradient)
                beta += step
                if np.max(np.abs(step)) < 1e-7:
                    break
            self.beta[cause] = beta
            selected = y == 1
            if selected.sum() < 2:
                time_beta = np.zeros(x.shape[1])
                time_beta[0] = np.log(
                    max(np.median(days[selected]) if selected.any() else 365.0, 1)
                )
                residuals = np.array([0.0])
            else:
                design, w = x[selected], weights[selected]
                target = np.log(days[selected].astype(float).clip(1, self.horizon_days - 1))
                time_beta = self.solve(
                    design.T @ (design * w[:, None]) + penalty, design.T @ (target * w)
                )
                residuals = target - design @ time_beta
            self.time_beta[cause], self.residuals[cause] = time_beta, residuals

    @staticmethod
    def solve(matrix: np.ndarray, target: np.ndarray) -> np.ndarray:
        try:
            return np.linalg.solve(matrix, target)
        except np.linalg.LinAlgError:
            return np.linalg.pinv(matrix) @ target

    def design(self, frame: pd.DataFrame) -> np.ndarray:
        z = (frame.loc[:, PREDICTORS].to_numpy(float) - self.mean) / self.scale
        sex = frame.sex.to_numpy(float)
        sex = (sex == np.unique(sex)[-1]).astype(float)
        return np.column_stack([np.ones(len(frame)), z, z[:, 0] ** 2, sex, frame.smoking])

    def assign(self, frame: pd.DataFrame, seed: int) -> pd.DataFrame:
        """Keep covariates fixed and assign exclusive event counts on the day grid."""
        out = frame.copy()
        x = self.design(out)
        rng = np.random.default_rng(seed + 1)
        available = np.ones(len(out), dtype=bool)
        chosen = {}
        for cause, rate in (("death", self.rates[1]), ("onset", self.rates[0])):
            candidates = np.flatnonzero(available)
            count = min(round(rate * len(out)), len(candidates))
            probability = 1 / (1 + np.exp(-np.clip(x @ self.beta[cause], -30, 30)))
            if count:
                scores = np.log(probability[candidates].clip(1e-12, 1))
                scores += rng.gumbel(size=len(candidates))
                rows = candidates[np.argpartition(scores, -count)[-count:]]
            else:
                rows = np.array([], dtype=int)
            chosen[cause] = rows
            available[rows] = False
            out[cause] = np.isin(np.arange(len(out)), rows).astype(int)
        last = self.horizon_days - 1
        years = np.arange(max(self.horizon_days // 365, 1))
        days = np.full(len(out), self.horizon_days, dtype=int)
        onset = chosen["onset"]
        residuals = self.residuals["onset"]
        sampled = residuals[rng.integers(0, len(residuals), len(onset))]
        days[onset] = np.exp(x[onset] @ self.time_beta["onset"] + sampled).round().clip(1, last)
        for row in chosen["death"]:
            age = float(out.iloc[row].age)
            z0 = (age - self.mean[0]) / max(self.scale[0], 1e-6)
            z = (age + years - self.mean[0]) / max(self.scale[0], 1e-6)
            logw = self.beta["death"][1] * (z - z0) + self.beta["death"][8] * (z * z - z0 * z0)
            w = np.exp(logw.clip(-8, 8))
            year = int(rng.choice(years, p=w / w.sum()))
            days[row] = min(year * 365 + int(rng.integers(1, 366)), last)
        out["time"] = days / 365.25
        return out
