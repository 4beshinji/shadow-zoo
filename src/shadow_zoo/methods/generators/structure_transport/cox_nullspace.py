"""Move synthetic clinical profiles away from member neighbors at fixed Cox risk.

The fitted model and nearest-member search use caller-owned generation inputs.
The projection preserves the parent's fitted linear risk before boundary checks;
all official utility and attack effects remain empirical questions."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import _inputs
from shadow_zoo.methods.generators.forest.submission import detected_rare

FEATURES = ("BMI", "SBP", "log_TG", "HDL", "log_ALT", "FPG")


COX_COLUMNS = ("age", "sex", *FEATURES, "smoking")


def method_specs() -> dict[str, dict]:
    return {
        "golden_cox_nullspace_a02_f25": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.02,
            "fraction": 0.25,
        },
        "golden_cox_nullspace_a02_f50": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.02,
            "fraction": 0.50,
        },
        "golden_cox_nullspace_a05_f10": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.05,
            "fraction": 0.10,
        },
        "golden_cox_nullspace_a05_f25": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.05,
            "fraction": 0.25,
        },
        "golden_cox_nullspace_a05_f50": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.05,
            "fraction": 0.50,
        },
        "golden_cox_nullspace_a10_f25": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.10,
            "fraction": 0.25,
        },
        "golden_cox_nullspace_a10_f10": {
            "kind": "cox_nullspace_repulsion",
            "strength": 0.10,
            "fraction": 0.10,
        },
    }


def _frame(data: pd.DataFrame) -> pd.DataFrame:
    frame = data.loc[:, ["age", "sex", "BMI", "SBP", "HDL", "FPG", "smoking"]].copy()
    frame["log_TG"] = np.log(np.clip(data.TG.to_numpy(float), 1e-8, None))
    frame["log_ALT"] = np.log(np.clip(data.ALT.to_numpy(float), 1e-8, None))
    return frame.loc[:, COX_COLUMNS]


def transform(release: pd.DataFrame, inputs: dict, recipe: dict) -> tuple[pd.DataFrame, dict]:
    """Select clinical moves that increase six-feature distance to own members."""
    member, _, _, _, schema = _inputs(inputs)
    validate_visible(release, COLUMNS)
    if len(release) != len(member):
        raise ValueError("Release/member row count mismatch")
    if recipe.get("kind") != "cox_nullspace_repulsion":
        raise ValueError("Unknown Cox nullspace mechanism")
    strength, fraction, seed = (
        float(recipe["strength"]),
        float(recipe["fraction"]),
        int(recipe["seed"]),
    )
    if not np.isfinite(strength) or not 0 < strength < 1:
        raise ValueError("Invalid nullspace strength")
    if not np.isfinite(fraction) or not 0 < fraction <= 1:
        raise ValueError("Invalid nullspace fraction")
    if not 0 <= seed < 2**32:
        raise ValueError("seed must be uint32")
    original = release.loc[:, COLUMNS].reset_index(drop=True)
    rare = detected_rare(original, schema["rare_detector"])
    reference = _frame(member)
    source = _frame(original)
    center = reference.loc[:, FEATURES].median().to_numpy(float)
    scale = np.maximum(
        (
            reference.loc[:, FEATURES].quantile(0.75) - reference.loc[:, FEATURES].quantile(0.25)
        ).to_numpy(float),
        1e-6,
    )
    values = source.loc[:, FEATURES].to_numpy(float)
    scaled = (values - center) / scale
    member_scaled = (reference.loc[:, FEATURES].to_numpy(float) - center) / scale
    member_nn = NearestNeighbors(n_neighbors=1).fit(member_scaled)
    before = member_nn.kneighbors(scaled, return_distance=True)[0][:, 0]
    fit = source.copy()
    fit["time"], fit["onset"] = original.time.to_numpy(), original.onset.to_numpy()
    from lifelines import CoxPHFitter

    model = CoxPHFitter(penalizer=0.01)
    model.fit(fit, duration_col="time", event_col="onset")
    gradient = model.params_.loc[list(FEATURES)].to_numpy(float) * scale
    norm = float(gradient @ gradient)
    if not np.isfinite(norm) or norm <= 1e-12:
        raise ValueError("Degenerate fitted Cox risk gradient")
    ordinary = np.flatnonzero(~rare)
    count = max(1, round(fraction * len(ordinary)))
    selected = ordinary[np.argsort(before[ordinary], kind="stable")[:count]]
    rng = np.random.default_rng(seed)
    proposals = []
    recipients = []
    time = original.time.to_numpy(float)
    time_scale = max(float(np.subtract(*np.percentile(time, [75, 25]))), 1e-6)
    keys = original.loc[:, ["onset", "death", "sex", "smoking"]].copy()
    keys["rare"] = rare
    for key, positions in keys.groupby(list(keys), sort=True).indices.items():
        if key[-1] or len(positions) < 3:
            continue
        local = positions[np.isin(positions, selected)]
        if not len(local):
            continue
        vector = np.column_stack((scaled[positions], 0.25 * time[positions] / time_scale))
        neighbors = min(12, len(positions) - 1)
        near = NearestNeighbors(n_neighbors=neighbors + 1).fit(vector).kneighbors(vector)[1]
        lookup = {int(position): index for index, position in enumerate(positions)}
        for position in local:
            lower = max(1, neighbors // 2)
            ranks = rng.integers(lower, neighbors + 1, size=4)
            donors = positions[near[lookup[int(position)], ranks]]
            delta = scaled[donors] - scaled[position]
            orthogonal = delta - ((delta @ gradient) / norm)[:, None] * gradient
            proposals.extend(scaled[position] + strength * orthogonal)
            recipients.extend([int(position)] * len(orthogonal))
    out = original.copy()
    accepted = 0
    if proposals:
        candidates = np.asarray(proposals)
        distances = member_nn.kneighbors(candidates, return_distance=True)[0][:, 0]
        recipients_array = np.asarray(recipients)
        for position in np.unique(recipients_array):
            options = np.flatnonzero(recipients_array == position)
            best = options[np.argmax(distances[options])]
            if distances[best] <= before[position] + 1e-6:
                continue
            changed = center + scale * candidates[best]
            beta = model.params_.loc[list(FEATURES)].to_numpy(float)
            if abs(float((changed - values[position]) @ beta)) > 1e-6:
                raise ValueError("Cox risk projection failed")
            row = out.iloc[position].copy()
            for column, value in zip(FEATURES, changed, strict=True):
                if column == "log_TG":
                    row["TG"] = np.exp(value)
                elif column == "log_ALT":
                    row["ALT"] = np.exp(value)
                else:
                    row[column] = value
            numeric = ("BMI", "SBP", "TG", "HDL", "ALT", "FPG")
            if any(
                not schema["ranges"][name][0] <= row[name] <= schema["ranges"][name][1]
                for name in numeric
            ):
                continue
            if bool(detected_rare(pd.DataFrame([row]), schema["rare_detector"])[0]):
                continue
            out.iloc[position] = row
            accepted += 1
    validate_visible(out, COLUMNS)
    if not np.array_equal(detected_rare(out, schema["rare_detector"]), rare):
        raise ValueError("Detected rare state changed during Cox nullspace move")
    return out, {
        "kind": recipe["kind"],
        "strength": strength,
        "fraction": fraction,
        "seed": seed,
        "selected_rows": len(selected),
        "accepted_rows": accepted,
        "proposals": len(proposals),
        "detected_rare": int(rare.sum()),
        "risk_model": "parent_release_cox_penalizer_0.01",
        "member_distance": "own_B_six_feature_IQR_euclidean",
    }
