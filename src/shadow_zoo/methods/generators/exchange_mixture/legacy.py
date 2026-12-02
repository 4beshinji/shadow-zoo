"""SC adapters for retained defense mechanisms.

These adapters reproduce the mechanism structure on a caller-owned
population. They do not import frozen code or claim byte-identical
replay of its older schema and generator dependencies."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from shadow_zoo.methods.common.tabular import COLUMNS, validate_visible
from shadow_zoo.methods.generators.copula.lifecycle import (
    _finalize,
    _fit_empirical_copula,
    _sample_empirical_copula,
)
from shadow_zoo.methods.generators.forest.submission import (
    NUMERIC,
    ConditionalEvents,
    detected_rare,
)

REFERENCE_ROWS = 1000


NUMERIC_COLUMNS = tuple(NUMERIC)


def method_specs() -> dict[str, dict[str, Any]]:
    """Declare concrete configurations separately from release selection."""
    specs: dict[str, dict[str, Any]] = {
        f"legacy_partial_copy_time_noise_{label}": {
            "family": "legacy_partial_copy_time",
            "kind": "partial_copy_time",
            "time_noise": noise,
        }
        for label, noise in (("010", 0.10), ("035", 0.35))
    }
    for general, counts in (("survival", (42, 48, 55)), ("arf", (48,))):
        for count in counts:
            specs[f"legacy_two_layer_{general}_shrinkage_{count}"] = {
                "family": "legacy_independent_two_layer",
                "kind": "two_layer",
                "general": general,
                "rare_model": "shrinkage_gaussian",
                "target_count": count,
                "reference_rows": REFERENCE_ROWS,
            }
    specs["legacy_two_layer_survival_neighbor_residual_48"] = {
        "family": "legacy_independent_two_layer",
        "kind": "two_layer",
        "general": "survival",
        "rare_model": "neighbor_residual",
        "target_count": 48,
        "reference_rows": REFERENCE_ROWS,
    }
    for count in (42, 48):
        specs[f"legacy_rare_conditional_empirical_{count}"] = {
            "family": "legacy_rare_count",
            "kind": "rare_repair",
            "general": "jitter_003",
            "rare_model": "neighbor_residual",
            "target_count": count,
                "reference_rows": REFERENCE_ROWS,
            "selection": "random",
        }
    specs["legacy_joint_preserving_negative_selection"] = {
        "family": "legacy_joint_preserving_selection",
        "kind": "rare_repair",
        "general": "jitter_003",
        "rare_model": "neighbor_residual",
        "target_count": 55,
        "reference_rows": REFERENCE_ROWS,
        "selection": "joint_moments",
    }
    return specs


def _seed(seed: int, role: int) -> int:
    return int(np.random.SeedSequence([seed, role]).generate_state(1)[0])


def _count(target_count: int, reference_rows: int, rows: int) -> int:
    """Scale a count declared at reference_rows to the generated row count."""
    count = round(target_count * rows / reference_rows)
    if count < 4 or count >= rows:
        raise ValueError("SC population cannot support this rare-count configuration")
    return count


def _roots(covariance: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    values, vectors = np.linalg.eigh(np.asarray(covariance, dtype=float))
    floor = max(float(np.max(values)) * 1e-8, 1e-8)
    values = np.maximum(values, floor)
    return (
        vectors @ np.diag(np.sqrt(values)) @ vectors.T,
        vectors @ np.diag(1 / np.sqrt(values)) @ vectors.T,
    )


def _partial_copy(
    member: pd.DataFrame, schema: dict, config: dict, *, rows: int, seed: int, noise: float
) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)
    parents = rng.integers(len(member), size=rows)
    result = member.iloc[parents].reset_index(drop=True).copy()
    event = result.onset.to_numpy(bool) | result.death.to_numpy(bool)
    result["time"] = np.where(
        event,
        np.clip(
            result.time.to_numpy(float) + rng.normal(0, noise, rows),
            0.01,
            config.get("onset", {}).get("horizon_years", 10.0),
        ),
        config.get("onset", {}).get("horizon_years", 10.0),
    )
    result = _finalize(result, schema, config)
    return result, {
        "parent_unique_rows": int(len(np.unique(parents))),
        "time_noise": noise,
        "event_rows": int(event.sum()),
    }


def _jitter_pool(
    member: pd.DataFrame, rare_mask: np.ndarray, schema: dict, config: dict, rows: int, seed: int
) -> pd.DataFrame:
    """Current-schema version of the rare-stratified jitter_003 parent pool."""
    rng = np.random.default_rng(seed)
    rare_count = round(rows * float(rare_mask.mean()))
    selected = np.concatenate(
        [
            rng.choice(np.flatnonzero(~rare_mask), rows - rare_count, replace=True),
            rng.choice(np.flatnonzero(rare_mask), rare_count, replace=True),
        ]
    )
    rng.shuffle(selected)
    result = member.iloc[selected].reset_index(drop=True).copy()
    for column in NUMERIC_COLUMNS:
        source_scale = max(float(member[column].std(ddof=0)), 1e-6)
        strength = np.where(rare_mask[selected], 0.08, 0.03)
        result[column] = result[column].to_numpy(float) + rng.normal(
            0, source_scale * strength, rows
        )
    return _finalize(result, schema, config)


def _forest_pool(
    majority: pd.DataFrame, schema: dict, config: dict, rows: int, seed: int
) -> pd.DataFrame:
    """Native adversarial-forest leaf sampler for the clinical column set."""
    source = majority.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)
    encoded = source.loc[:, [*NUMERIC_COLUMNS, "sex", "smoking", "region"]].copy()
    levels = sorted(encoded.region.astype(str).unique())
    encoded["region"] = encoded.region.map({level: i for i, level in enumerate(levels)})
    real = encoded.to_numpy(float)
    rng = np.random.default_rng(seed)
    shuffled = np.column_stack([rng.permutation(real[:, j]) for j in range(real.shape[1])])
    classifier = RandomForestClassifier(
        n_estimators=48,
        max_depth=10,
        min_samples_leaf=5,
        n_jobs=1,
        random_state=seed,
    ).fit(np.vstack([real, shuffled]), np.r_[np.ones(len(real)), np.zeros(len(real))])
    leaves = classifier.apply(real)
    tree_index = rng.integers(leaves.shape[1], size=rows)
    anchors = rng.integers(len(real), size=rows)
    donors = np.empty(rows, dtype=int)
    for tree in np.unique(tree_index):
        positions = np.flatnonzero(tree_index == tree)
        for position in positions:
            pool = np.flatnonzero(leaves[:, tree] == leaves[anchors[position], tree])
            donors[position] = int(rng.choice(pool))
    result = source.iloc[donors].reset_index(drop=True).copy()
    for column in NUMERIC_COLUMNS:
        scale = max(float(source[column].std(ddof=0)), 1e-6)
        result[column] = result[column].to_numpy(float) + rng.normal(0, 0.01 * scale, rows)
    return _finalize(result, schema, config)


def _general_pool(
    member: pd.DataFrame,
    background: pd.DataFrame,
    rare_mask: np.ndarray,
    schema: dict,
    config: dict,
    *,
    general: str,
    rows: int,
    seed: int,
) -> pd.DataFrame:
    if general == "jitter_003":
        return _jitter_pool(member, rare_mask, schema, config, rows, seed)
    majority = member.loc[~rare_mask].reset_index(drop=True)
    if len(majority) < 8:
        raise ValueError("Independent two-layer generation needs eight majority rows")
    if general == "survival":
        rng = np.random.default_rng(seed)
        result = _sample_empirical_copula(
            _fit_empirical_copula(majority),
            rows,
            rng,
            np.random.default_rng(_seed(seed, 1)),
        )
        result = ConditionalEvents(majority, background).assign(result, _seed(seed, 2))
        return _finalize(result, schema, config)
    if general == "arf":
        return _forest_pool(majority, schema, config, rows, seed)
    raise ValueError(f"Unknown general layer: {general}")


def _rare_payload(
    member: pd.DataFrame,
    rare_mask: np.ndarray,
    detector: dict,
    schema: dict,
    config: dict,
    *,
    count: int,
    model: str,
    seed: int,
) -> tuple[pd.DataFrame, dict]:
    source = member.loc[rare_mask].reset_index(drop=True)
    if len(source) < 4:
        raise ValueError("Rare payload requires four own-member true-rare rows")
    rng = np.random.default_rng(seed)
    columns = detector["columns"]
    mean = np.asarray(detector["mu"], dtype=float)
    root, inverse = _roots(np.asarray(detector["sigma"], dtype=float))
    z = (source.loc[:, columns].to_numpy(float) - mean) @ inverse
    if model == "shrinkage_gaussian":
        covariance = np.atleast_2d(np.cov(z, rowvar=False))
        covariance = 0.5 * covariance + 0.5 * np.diag(np.diag(covariance))
        local_root, _ = _roots(covariance)
        latent = z.mean(axis=0) + rng.normal(size=(count, len(columns))) @ local_root
        parents = np.argmin(((latent[:, None] - z[None]) ** 2).sum(axis=2), axis=1)
    elif model == "neighbor_residual":
        parents = rng.integers(len(z), size=count)
        distance = ((z[:, None] - z[None]) ** 2).sum(axis=2)
        np.fill_diagonal(distance, np.inf)
        nearest = np.argsort(distance, axis=1, kind="stable")[:, : min(4, len(z) - 1)]
        neighbors = np.array([rng.choice(nearest[parent]) for parent in parents])
        covariance = np.atleast_2d(np.cov(z, rowvar=False))
        local_root, _ = _roots(0.35 * covariance + 0.65 * np.diag(np.diag(covariance)))
        weight = rng.uniform(0.18, 0.38, count)[:, None]
        latent = (
            (1 - weight) * z[parents]
            + weight * z[neighbors]
            + 0.06 * rng.normal(size=(count, len(columns))) @ local_root
        )
    else:
        raise ValueError(f"Unknown rare payload model: {model}")
    lo = float(detector["band"]["lo"])
    observed_radius = np.linalg.norm(z, axis=1)
    eligible = observed_radius[observed_radius >= lo]
    sampled_radius = (
        rng.choice(eligible, size=count) if len(eligible) else np.full(count, lo + 0.15)
    )
    target = lo + 0.5 * np.maximum(sampled_radius - lo, 0.05)
    hi = float(detector["band"].get("hi", detector["band"].get("cap", np.inf)))
    if np.isfinite(hi):
        target = np.minimum(target, hi - 0.02)
    payload = source.iloc[parents].reset_index(drop=True).copy()
    for _ in range(24):
        norm = np.linalg.norm(latent, axis=1)
        direction = np.divide(
            latent,
            norm[:, None],
            out=np.tile(np.eye(1, len(columns), len(columns) - 1).ravel(), (count, 1)),
            where=norm[:, None] > 1e-12,
        )
        values = mean + (direction * target[:, None]) @ root
        for column, column_values in zip(columns, values.T, strict=True):
            payload[column] = column_values
        payload = _finalize(payload, schema, config)
        if detected_rare(payload, detector).all():
            break
        target[~detected_rare(payload, detector)] += 0.05
        latent = (payload.loc[:, columns].to_numpy(float) - mean) @ inverse
    if not detected_rare(payload, detector).all():
        raise ValueError("Rare payload projection cannot satisfy the SC detector")
    return payload, {
        "rare_model": model,
        "true_rare_source_rows": len(source),
        "parent_max_share": float(np.bincount(parents, minlength=len(source)).max() / count),
    }


def _joint_basis(frame: pd.DataFrame) -> np.ndarray:
    x = frame.loc[:, [*NUMERIC_COLUMNS, "sex", "smoking"]].to_numpy(float)
    blocks = [
        x,
        np.column_stack(
            [
                x[:, left] * x[:, right]
                for left in range(x.shape[1])
                for right in range(left, x.shape[1])
            ]
        ),
    ]
    onset = frame.onset.to_numpy(float)
    time = frame.time.to_numpy(float)
    blocks.extend([onset[:, None], x * onset[:, None], time[:, None], x * time[:, None]])
    return np.column_stack(blocks)


def _joint_selection(
    negative: pd.DataFrame, payload: pd.DataFrame, member: pd.DataFrame, needed: int, seed: int
) -> tuple[np.ndarray, dict]:
    reference = _joint_basis(member)
    center, scale = reference.mean(axis=0), reference.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.0)
    available = (_joint_basis(negative) - center) / scale
    fixed = ((_joint_basis(payload) - center) / scale).sum(axis=0)
    if not 0 < needed < len(negative):
        raise ValueError("Joint selection requires both selected and spare negative rows")
    rng = np.random.default_rng(seed)
    selected = rng.choice(len(negative), needed, replace=False)
    unused = np.setdiff1d(np.arange(len(negative)), selected)
    current = available[selected].sum(axis=0) + fixed
    rows = needed + len(payload)

    def loss(value: np.ndarray) -> float:
        return float(np.mean((value / rows) ** 2))

    initial, swaps, stalled = loss(current), 0, 0
    for _ in range(400):
        left = rng.integers(len(selected), size=512)
        right = rng.integers(len(unused), size=512)
        candidates = current + available[unused[right]] - available[selected[left]]
        losses = np.mean((candidates / rows) ** 2, axis=1)
        best = int(np.argmin(losses))
        if float(losses[best]) + 1e-15 < loss(current):
            selected_position, unused_position = int(left[best]), int(right[best])
            old = int(selected[selected_position])
            new = int(unused[unused_position])
            selected[selected_position], unused[unused_position] = new, old
            current += available[new] - available[old]
            swaps += 1
            stalled = 0
        else:
            stalled += 1
            if stalled >= 30:
                break
    return np.sort(selected), {
        "initial_joint_loss": initial,
        "final_joint_loss": loss(current),
        "swaps": swaps,
    }


def generate(
    parent: pd.DataFrame,
    inputs: Mapping[str, Any],
    method_id: str,
    seed: int,
) -> tuple[pd.DataFrame, dict]:
    """Run a registered legacy mechanism on this SC population's own inputs."""
    specs = method_specs()
    if method_id not in specs:
        raise ValueError(f"Unregistered legacy SC defense method: {method_id}")
    spec = specs[method_id]
    member, background = inputs["member"], inputs["background"]
    rare_mask, schema, config = inputs["rare_mask"], inputs["schema"], inputs["config"]
    rows = len(parent)
    if spec["kind"] == "partial_copy_time":
        release, detail = _partial_copy(
            member, schema, config, rows=rows, seed=seed, noise=spec["time_noise"]
        )
    else:
        count = _count(spec["target_count"], spec["reference_rows"], rows)
        pool = _general_pool(
            member,
            background,
            rare_mask,
            schema,
            config,
            general=spec["general"],
            rows=2 * rows,
            seed=_seed(seed, 11),
        )
        detector = schema["rare_detector"]
        negative = pool.loc[~detected_rare(pool, detector)].reset_index(drop=True)
        needed = rows - count
        if len(negative) < needed:
            raise ValueError(f"General layer has {len(negative)} negative rows; {needed} needed")
        payload, payload_audit = _rare_payload(
            member,
            rare_mask,
            detector,
            schema,
            config,
            count=count,
            model=spec["rare_model"],
            seed=_seed(seed, 12),
        )
        if spec.get("selection") == "joint_moments":
            selected, selection_audit = _joint_selection(
                negative, payload, member, needed, _seed(seed, 13)
            )
        else:
            selected = np.random.default_rng(_seed(seed, 13)).choice(
                len(negative), needed, replace=False
            )
            selection_audit = {"selection": "uniform_negative_rows"}
        release = pd.concat([negative.iloc[selected], payload], ignore_index=True)
        order = np.random.default_rng(_seed(seed, 14)).permutation(rows)
        release = release.iloc[order].reset_index(drop=True).loc[:, COLUMNS]
        if int(detected_rare(release, detector).sum()) != count:
            raise ValueError("SC legacy release has the wrong detected rare count")
        detail = {
            "general": spec["general"],
            "pool_rows": len(pool),
            "eligible_negative_rows": len(negative),
            "target_detected_rare": count,
            "payload": payload_audit,
            "selection": selection_audit,
        }
    validate_visible(release, COLUMNS)
    return release, {
        "adapter": "current_schema_mechanism_reimplementation",
        "legacy_byte_replay": False,
        "spec": spec,
        **detail,
    }
