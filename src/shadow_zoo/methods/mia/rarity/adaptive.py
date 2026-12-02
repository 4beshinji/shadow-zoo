"""B-only rarity-state-v1: radius and typed block-frequency channels.

This is a Zoo-original estimator, specified in docs/research/k08_rarity_spec.md.
It does not fit membership labels or combine the component score scales.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from shadow_zoo.methods.common.research_kernels import combination_surprisal


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _token(value: object) -> str:
    if any(type(value) is kind for kind in
           (np.str_, np.bool_, np.int64, np.int32, np.float64, np.float32)):
        value = value.item()
    if not any(type(value) is kind for kind in (str, bool, int, float)):
        raise ValueError("Categories require finite scalar strings, booleans or numbers")
    if type(value) is float and not np.isfinite(value):
        raise ValueError("Nonfinite category")
    return _json([type(value).__name__, value])


def _integer(value: object, name: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive native integer")
    return value


def _frame(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise ValueError("A nonempty visible DataFrame is required")
    if frame.columns.has_duplicates or set(frame.columns) != set(columns):
        raise ValueError("Visible column allowlist violation")
    if frame.isna().any().any():
        raise ValueError("Missing visible value")
    return frame.loc[:, list(columns)]


@dataclass(frozen=True, init=False)
class RarityState:
    """Owned immutable B state; reconfiguration requires a new fit.

    Tuples contain native immutable scalars only. No caller DataFrame, index,
    identity label or mutable ndarray is retained. ``digest`` binds every field.
    """

    schema: str
    background_hash: str
    columns: tuple[str, ...]
    numeric_columns: tuple[str, ...]
    category_blocks: tuple[tuple[str, ...], ...]
    k: int
    smoothing: float
    requested_bins: int
    metric: str
    bin_rule: str
    means: tuple[float, ...]
    scales: tuple[float, ...]
    numeric_reference: tuple[tuple[float, ...], ...]
    visible_rows: tuple[tuple[str, ...], ...]
    block_counts: tuple[tuple[tuple[tuple[str, ...], int], ...], ...]
    score_names: tuple[str, ...]
    bin_edges: tuple[tuple[float, ...], ...]
    bin_support: tuple[tuple[int, ...], ...]
    integrity_hash: str

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise ValueError(
            "RarityState is created only by fit_rarity; configuration requires a new fit"
        )

    def to_dict(self) -> dict:
        """Return a detached JSON-compatible description, separate from rare.equals."""
        return json.loads(_json(asdict(self)))

    @property
    def digest(self) -> str:
        return hashlib.sha256(_json(asdict(self)).encode()).hexdigest()

    @property
    def actual_bins(self) -> tuple[int, ...]:
        return tuple(len(edges) + 1 for edges in self.bin_edges)


def _make_state(*args: object, **kwargs: object) -> RarityState:
    names = [field.name for field in fields(RarityState) if field.name != "integrity_hash"]
    payload = dict(zip(names, args, strict=True)) if args else dict(kwargs)
    payload.pop("integrity_hash", None)
    state = object.__new__(RarityState)
    for name in names:
        object.__setattr__(state, name, payload[name])
    object.__setattr__(state, "integrity_hash", hashlib.sha256(_json(payload).encode()).hexdigest())
    return state


def _validate_state(state: RarityState) -> None:
    if type(state) is not RarityState:
        raise ValueError("Unknown rarity state")
    try:
        payload = asdict(state)
        seal = payload.pop("integrity_hash")
        valid = (
            state.schema == "rarity-state-v1"
            and state.metric == "B-population-SD-euclidean"
            and state.bin_rule == "inverted-cdf-left-closed-upper-ties-merged"
            and hashlib.sha256(_json(payload).encode()).hexdigest() == seal
            and state.background_hash == hashlib.sha256(
                _json([state.columns, state.visible_rows]).encode()
            ).hexdigest()
            and len(state.score_names) == len(state.bin_edges) == len(state.bin_support)
        )
    except (AttributeError, TypeError, ValueError, OverflowError) as error:
        raise ValueError("Malformed rarity state") from error
    if not valid:
        raise ValueError("Malformed or modified rarity state; a new fit is required")


def _values(
    frame: pd.DataFrame, numeric: tuple[str, ...]
) -> tuple[np.ndarray, tuple[tuple[str, ...], ...]]:
    try:
        matrix = frame.loc[:, list(numeric)].to_numpy(dtype=float)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Invalid numeric columns") from error
    if not np.isfinite(matrix).all():
        raise ValueError("Nonfinite numeric value")
    rows = tuple(tuple(_token(value) for value in row) for row in frame.itertuples(index=False))
    return matrix, rows


def _components(
    frame: pd.DataFrame, state: RarityState, positions: Sequence[int] | None
) -> dict[str, np.ndarray]:
    matrix, rows = _values(frame, state.numeric_columns)
    count = len(state.visible_rows)
    excluded = np.full(len(frame), -1, dtype=int)
    if positions is not None:
        if len(positions) != len(frame):
            raise ValueError("Background positions must align with query rows")
        for index, position in enumerate(positions):
            if type(position) is not int or not 0 <= position < count:
                raise ValueError("Invalid background position")
            if rows[index] != state.visible_rows[position]:
                raise ValueError("Background position does not match visible row")
            excluded[index] = position
    result = {}
    if state.numeric_columns:
        encoded = (matrix - np.asarray(state.means)) / np.asarray(state.scales)
        reference = np.asarray(state.numeric_reference)
        distances = cdist(encoded, reference, metric="euclidean")
        unequal = np.any(encoded[:, None, :] != reference[None, :, :], axis=2)
        if np.any((distances == 0) & unequal):
            raise ValueError("Numeric radius underflow")
        selected = np.flatnonzero(excluded >= 0)
        distances[selected, excluded[selected]] = np.inf
        radius = np.partition(distances, state.k - 1, axis=1)[:, state.k - 1]
        if not np.isfinite(radius).all():
            raise ValueError("Nonfinite numeric radius")
        result["numeric_radius"] = radius
    for index, block in enumerate(state.category_blocks):
        counts = dict(state.block_counts[index])
        keys = [tuple(_token(value) for value in row) for row in
                frame.loc[:, list(block)].itertuples(index=False, name=None)]
        observed = np.asarray([counts.get(key, 0) for key in keys], dtype=float)
        removed = (excluded >= 0).astype(int)
        # The unknown bucket and observed vocabulary stay fixed, including LOO probes.
        probability = (observed - removed + state.smoothing) / (
            count - removed + state.smoothing * (len(counts) + 1)
        )
        if not np.isfinite(probability).all() or np.any(probability <= 0):
            raise ValueError("Nonfinite smoothed probability")
        result[f"block_{index}_probability"] = probability
        result[f"block_{index}_surprisal"] = -np.log(probability)
    return result


def fit_rarity(
    background: pd.DataFrame,
    *,
    numeric_columns: tuple[str, ...] = (),
    category_blocks: tuple[tuple[str, ...], ...] = (),
    k: int = 1,
    smoothing: float = 1.0,
    bins: int = 4,
) -> RarityState:
    """Fit only B; use positional leave-one-out B probes for channel quantiles.

    Numeric coordinates use B population SD (constant scale becomes 1). Blocks
    use additive smoothing with one reserved unknown bucket. No C or truth is
    accepted. All-equal probe scores yield one actual bin.
    """
    _integer(k, "k")
    _integer(bins, "bins")
    if not any(type(smoothing) is kind for kind in (int, float)):
        raise ValueError("smoothing must be finite and positive")
    try:
        smoothing = float(smoothing)
    except (ValueError, OverflowError) as error:
        raise ValueError("smoothing must be representable as a finite positive float") from error
    if not np.isfinite(smoothing) or smoothing <= 0:
        raise ValueError("smoothing must be finite and positive")
    if type(numeric_columns) is not tuple or type(category_blocks) is not tuple:
        raise ValueError("Columns and blocks must be tuples")
    if any(type(block) is not tuple or not block for block in category_blocks):
        raise ValueError("Each category block must be a nonempty tuple")
    names = [*numeric_columns, *(column for block in category_blocks for column in block)]
    if not names or any(type(column) is not str or not column for column in names):
        raise ValueError("Declare visible columns")
    if len(set(numeric_columns)) != len(numeric_columns):
        raise ValueError("Duplicate numeric column")
    if any(len(set(block)) != len(block) for block in category_blocks):
        raise ValueError("Duplicate column within block")
    if len(set(category_blocks)) != len(category_blocks):
        raise ValueError("Duplicate category block")
    if set(numeric_columns) & {column for block in category_blocks for column in block}:
        raise ValueError("Numeric and categorical columns must be disjoint")
    columns = tuple(dict.fromkeys(names))
    background = _frame(background, columns)
    if k >= len(background):
        raise ValueError("k exceeds leave-one-out B support")
    numeric, rows = _values(background, numeric_columns)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        means = numeric.mean(axis=0)
        scales = numeric.std(axis=0, ddof=0)
        constant = np.all(numeric == numeric[0], axis=0)
        if np.any((scales == 0) & ~constant):
            raise ValueError("Nonrepresentable B numeric SD")
        scales = np.where(constant, 1.0, scales)
        encoded = (numeric - means) / scales
    if (not np.isfinite(means).all() or not np.isfinite(scales).all()
            or not np.isfinite(encoded).all()):
        raise ValueError("Nonfinite B numeric preprocessing")
    counts = []
    for block in category_blocks:
        typed = background.loc[:, list(block)].map(_token)
        # Reuse the schema-general common joint-count primitive, never clinical encoding.
        counted = combination_surprisal(typed, [block], smoothing=0.0)
        support = {}
        for key, value in zip(
            typed.itertuples(index=False, name=None), counted.iloc[:, 0], strict=True
        ):
            support[key] = int(value)
        counts.append(tuple(sorted(support.items())))
    score_names = (("numeric_radius",) if numeric_columns else ()) + tuple(
        f"block_{index}_surprisal" for index in range(len(category_blocks))
    )
    state = _make_state(
        "rarity-state-v1", hashlib.sha256(_json([columns, rows]).encode()).hexdigest(),
        columns, numeric_columns, category_blocks, k, float(smoothing), bins,
        "B-population-SD-euclidean", "inverted-cdf-left-closed-upper-ties-merged",
        tuple(means.tolist()), tuple(scales.tolist()), tuple(map(tuple, encoded.tolist())),
        rows, tuple(counts), score_names, (), (),
    )
    probes = _components(background, state, list(range(len(background))))
    edges, supports = [], []
    for name in score_names:
        values = probes[name]
        proposed = np.quantile(values, np.arange(1, bins) / bins, method="inverted_cdf")
        cuts = tuple(float(value) for value in np.unique(proposed) if value < values.max())
        assignments = np.searchsorted(cuts, values, side="left")
        edges.append(cuts)
        supports.append(tuple(
            int(value) for value in np.bincount(assignments, minlength=len(cuts)+1)
        ))
    return _make_state(**{
        **asdict(state), "bin_edges": tuple(edges), "bin_support": tuple(supports)
    })


def transform_rarity(
    query: pd.DataFrame,
    state: RarityState,
    *,
    background_positions: Sequence[int] | None = None,
) -> pd.DataFrame:
    """Score visible q using fixed B state; equality alone never removes a B row.

    Explicit positions assert provenance in this exact B row order, not person
    identity. Each asserted row must match its complete visible B values.
    """
    _validate_state(state)
    frame = _frame(query, state.columns)
    result = _components(frame, state, background_positions)
    for name, edges in zip(state.score_names, state.bin_edges, strict=True):
        result[f"{name}_bin"] = np.searchsorted(edges, result[name], side="left")
    return pd.DataFrame(result, index=query.index)
