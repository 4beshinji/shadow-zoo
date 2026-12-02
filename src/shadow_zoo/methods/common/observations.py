"""Observe fixed final targets without reading attack evaluation truth.

Byte formatting is a separate observation from value-based distances. Neighbor
ties use canonical visible row contents; query identifiers never enter distances.
The observations describe hypotheses, not known memberships or official scores."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import spearmanr

from shadow_zoo.methods.common.tabular import CATEGORICAL, COLUMNS, QI, validate_visible
from shadow_zoo.methods.common.time_grid import HORIZON, TIME_ATOMS, WINDOW

QUANTILES = (0.0, 0.1, 0.5, 0.9, 0.99, 1.0)


NUMERIC_TOKEN = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")


def byte_profile(content: bytes) -> dict:
    """Inventory original CSV tokens without conflating them with binary64 values."""
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
    if len(rows) < 2 or len(set(rows[0])) != len(rows[0]):
        raise ValueError("CSV needs unique columns and data rows")
    header, data = rows[0], rows[1:]
    if any(len(row) != len(header) for row in data):
        raise ValueError("CSV token width differs")
    columns = {}
    for index, column in enumerate(header):
        values = [row[index] for row in data]
        numeric = [value.strip() for value in values if NUMERIC_TOKEN.fullmatch(value.strip())]
        places = Counter()
        for value in numeric:
            mantissa = value.lower().split("e", 1)[0]
            places[str(len(mantissa.split(".", 1)[1]) if "." in mantissa else 0)] += 1
        columns[column] = {
            "decimal_place_counts": dict(sorted(places.items())),
            "scientific_notation_count": sum("e" in value.lower() for value in numeric),
            "nonnumeric_token_count": len(values) - len(numeric),
            "unique_tokens": len(set(values)),
            "last_row_decimal_places": len(values[-1].lower().split("e", 1)[0].split(".", 1)[1])
            if "." in values[-1]
            else 0,
        }
    return {
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "rows": len(data),
        "columns": columns,
        "crlf_count": content.count(b"\r\n"),
        "has_utf8_bom": content.startswith(b"\xef\xbb\xbf"),
    }


def value_profile(frame: pd.DataFrame) -> dict:
    """Measure numerical shape and explicit original-row-order correlations."""
    validate_visible(frame, COLUMNS)
    columns = {}
    for column in COLUMNS:
        if column in CATEGORICAL:
            values = frame[column].astype(str).to_numpy()
            counts = Counter(values)
            columns[column] = {
                "unique_values": len(counts),
                "value_counts": dict(sorted(counts.items())),
                "level_original_row_order_spearman": {
                    level: (
                        0.0
                        if count == len(values)
                        else float(spearmanr(np.arange(len(values)), values == level).statistic)
                    )
                    for level, count in sorted(counts.items())
                },
            }
            continue
        values = frame[column].to_numpy(float)
        ordered = (
            0.0
            if len(np.unique(values)) == 1
            else float(spearmanr(np.arange(len(values)), values).statistic)
        )
        columns[column] = {
            "unique_values": len(np.unique(values)),
            "quantiles": np.quantile(values, QUANTILES).tolist(),
            "standard_deviation": float(values.std()),
            "minimum_count": int((values == values.min()).sum()),
            "maximum_count": int((values == values.max()).sum()),
            "original_row_order_spearman": ordered,
        }
    numeric = [column for column in COLUMNS if column not in CATEGORICAL]
    return {
        "rows": len(frame),
        "duplicate_rows": int(frame.duplicated().sum()),
        "columns": columns,
        "numeric_correlation": frame[numeric].corr().fillna(0).to_numpy().tolist(),
        "numeric_correlation_columns": numeric,
        "time_atoms": {
            f"{t:g}": int(frame.time.eq(t).sum()) for t in (*TIME_ATOMS, HORIZON + WINDOW)
        },
    }


def feature_spaces(track: str) -> dict[str, tuple[str, ...]]:
    """Declare distance configurations, keeping MIA-only columns outside AIA."""
    if track not in {"mia", "aia"}:
        raise ValueError("Unknown query track")
    result = {"qi": QI, "qi_numeric": tuple(column for column in QI if column not in CATEGORICAL)}
    result.update({f"qi_without_{column}": tuple(c for c in QI if c != column) for column in QI})
    if track == "mia":
        result["clinical7"] = ("age", "BMI", "SBP", "TG", "HDL", "ALT", "FPG")
        result["full"] = COLUMNS
    return result


def canonical_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """Sort donors by complete public values, avoiding source-order tie bias."""
    return frame.sort_values(list(COLUMNS), kind="stable").reset_index(drop=True)


def nearest_observations(
    query: pd.DataFrame,
    reference: pd.DataFrame,
    background: pd.DataFrame,
    columns: tuple[str, ...],
    *,
    neighbors: int = 8,
    chunk_rows: int = 64,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact mixed distances in chunks with canonical deterministic ties."""
    if (
        neighbors < 2
        or neighbors > len(reference)
        or chunk_rows < 1
        or not columns
        or len(set(columns)) != len(columns)
        or not set(columns) <= set(query.columns) & set(reference.columns)
    ):
        raise ValueError("Invalid neighborhood configuration")
    numeric = [c for c in columns if c not in CATEGORICAL]
    categorical = [c for c in columns if c in CATEGORICAL]
    reference = canonical_rows(reference)
    scale = background[numeric].std(ddof=0).to_numpy(float)
    scale = np.where(scale > 0, scale, 1)
    rx = reference[numeric].to_numpy(float) / scale
    qx = query[numeric].to_numpy(float) / scale
    if not np.isfinite(rx).all() or not np.isfinite(qx).all():
        raise ValueError("Nonfinite neighborhood inputs")
    distances, indices = [], []
    for start in range(0, len(query), chunk_rows):
        end = start + chunk_rows
        distance = cdist(qx[start:end], rx, "sqeuclidean")
        for column in categorical:
            distance += (
                query[column].to_numpy()[start:end, None] != reference[column].to_numpy()[None, :]
            )
        order = np.argsort(distance, kind="stable", axis=1)[:, :neighbors]
        distances.append(np.sqrt(np.take_along_axis(distance, order, axis=1)))
        indices.append(order)
    return np.concatenate(distances), np.concatenate(indices)


def query_observations(
    release: pd.DataFrame, background: pd.DataFrame, query: pd.DataFrame, track: str
) -> tuple[pd.DataFrame, dict]:
    """Produce query-local observations and candidate donors from allowed columns."""
    key = "record_id" if track == "mia" else "challenge_row_id"
    validate_visible(query, COLUMNS if track == "mia" else QI, key)
    validate_visible(release, COLUMNS)
    validate_visible(background, COLUMNS, "record_id")
    reference = canonical_rows(release)
    output = {key: query[key].to_numpy()}
    donor_indices, donor_distances = {}, {}
    for space, columns in feature_spaces(track).items():
        dc, ic = nearest_observations(query, release, background, columns)
        db, _ = nearest_observations(query, background, background, columns)
        output[f"{space}:c_d1"] = dc[:, 0]
        output[f"{space}:c_d2_gap"] = dc[:, 1] - dc[:, 0]
        output[f"{space}:c_d8"] = dc[:, -1]
        output[f"{space}:background_d1"] = db[:, 0]
        output[f"{space}:log_ratio1"] = np.log((db[:, 0] + 0.01) / (dc[:, 0] + 0.01))
        output[f"{space}:log_ratio8"] = np.log((db[:, -1] + 0.01) / (dc[:, -1] + 0.01))
        output[f"{space}:inner_outer_ratio"] = dc[:, 0] / np.maximum(dc[:, -1], 1e-12)
        output[f"{space}:nearest_time"] = reference.time.to_numpy()[ic[:, 0]]
        for category in ("sex", "region"):
            output[f"{space}:{category}_mismatch"] = np.mean(
                query[category].to_numpy()[:, None] != reference[category].to_numpy()[ic], axis=1
            )
        donor_indices[space], donor_distances[space] = ic, dc
    frame = pd.DataFrame(output)
    if not np.isfinite(frame.drop(columns=key).to_numpy(float)).all():
        raise ValueError("Nonfinite query observations")
    return frame, {
        "canonical_release": reference,
        "indices": donor_indices,
        "distances": donor_distances,
    }


def exact_background_matches(release: pd.DataFrame, background: pd.DataFrame) -> dict:
    """Count verified value matches; a background match is not membership truth."""
    result = {}
    blocks = {
        "full": COLUMNS,
        "qi": QI,
        "clinical": ("BMI", "SBP", "TG", "HDL", "ALT", "FPG"),
        "outcome": ("time", "onset", "death"),
    }
    for name, columns in blocks.items():
        observed = set(background.loc[:, columns].itertuples(index=False, name=None))
        result[name] = sum(
            row in observed for row in release.loc[:, columns].itertuples(index=False, name=None)
        )
    return result
