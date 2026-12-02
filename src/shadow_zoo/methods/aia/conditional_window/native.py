"""Visible observed-time distributions and native-window candidate decoding.

The event flags and times in C may be processed.  These estimators describe
observed visible time, not the unobserved survival law or query truth."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from shadow_zoo.methods.aia.answer_objective.actions import ACTIONS
from shadow_zoo.methods.aia.conditional_window.distribution import (
    COMPONENTS,
    TimeDistributionBatch,
    validate_time_distribution,
    window_probability_candidates,
)
from shadow_zoo.methods.aia.conditional_window.support import (
    build_candidate_batch,
    generate_candidates,
)
from shadow_zoo.methods.aia.event_survival.experts import EventExpertConfig, _counts, _weights
from shadow_zoo.methods.common.aia_contracts import (
    CandidateBatch,
    VisibleAIAEpisode,
    validate_visible_episode,
)

NATIVE_SOURCES = ("background", "neighbor", "mixture")


NATIVE_CANDIDATES = ("fixed", "local", "full")


NATIVE_EXPERTS = {
    f"{source}_window_native{suffix}": (source, atoms, version)
    for source in NATIVE_SOURCES
    for suffix, atoms, version in (
        ("", True, "local"),
        ("_fixed", True, "fixed"),
        ("_noatom", False, "local"),
    )
}


@dataclass(frozen=True)
class NativeWindowConfig:
    bin_width: float = 0.25
    neighbors: int = 32
    background_neighbors: int = 48
    local_support: int = 24
    query_chunk: int = 16
    mixture_release_fraction: float = 0.65
    mixture_hazard_fraction: float = 0.5
    hazard_prior_strength: float = 24.0
    hazard_smoothing: float = 0.5
    categorical_penalty: float = 2.0
    tau: float = 0.5

    def __post_init__(self) -> None:
        if (
            not np.isfinite(self.bin_width)
            or self.bin_width <= 0
            or not np.isfinite(self.tau)
            or self.tau < 0
            or not np.isfinite(self.categorical_penalty)
            or self.categorical_penalty < 0
            or not np.isfinite(self.mixture_release_fraction)
            or not 0 <= self.mixture_release_fraction <= 1
            or not np.isfinite(self.mixture_hazard_fraction)
            or not 0 <= self.mixture_hazard_fraction <= 1
            or not np.isfinite(self.hazard_prior_strength)
            or self.hazard_prior_strength <= 0
            or not np.isfinite(self.hazard_smoothing)
            or self.hazard_smoothing <= 0
        ):
            raise ValueError("Invalid native window configuration")
        for value in (
            self.neighbors,
            self.background_neighbors,
            self.local_support,
            self.query_chunk,
        ):
            if type(value) is not int or value < 1:
                raise ValueError("Native window counts must be positive integers")


def _validate_reference(frame: pd.DataFrame) -> None:
    time = frame.time.to_numpy(float)
    onset = frame.onset.to_numpy(float)
    death = frame.death.to_numpy(float)
    if (
        not np.isfinite(time).all()
        or (time < 0).any()
        or not np.isin(onset, [0, 1]).all()
        or not np.isin(death, [0, 1]).all()
        or (onset + death > 1).any()
    ):
        raise ValueError("Invalid visible observed-time reference")


def _mode_record(frame: pd.DataFrame, label: str) -> dict:
    non_event = frame.loc[(frame.onset == 0) & (frame.death == 0), "time"].to_numpy(float)
    if not len(non_event):
        return {
            "source": label,
            "non_event_count": 0,
            "mode": None,
            "mode_support": 0,
            "maximum": None,
            "maximum_support": 0,
        }
    values, counts = np.unique(non_event, return_counts=True)
    best = int(np.argmax(counts))
    return {
        "source": label,
        "non_event_count": int(len(non_event)),
        "mode": float(values[best]),
        "mode_support": int(counts[best]),
        "maximum": float(values[-1]),
        "maximum_support": int(counts[-1]),
    }


def estimate_visible_endpoints(episode: VisibleAIAEpisode) -> dict:
    """Record visible non-event modes and maxima without asserting a true endpoint."""
    validate_visible_episode(episode)
    _validate_reference(episode.background)
    _validate_reference(episode.release)
    records = [
        _mode_record(episode.background, "background"),
        _mode_record(episode.release, "release"),
    ]
    return {
        "basis": "visible_observed_non_event_not_true_administrative_endpoint",
        "records": records,
    }


def source_endpoint_estimate(endpoint_estimate: dict, source: str) -> dict:
    """Expose only the reference sources used by this native expert to its candidates."""
    if source not in NATIVE_SOURCES:
        raise ValueError("Unknown native distribution source")
    names = (
        {"background"}
        if source == "background"
        else {"release"}
        if source == "neighbor"
        else {"background", "release"}
    )
    return {
        "basis": endpoint_estimate["basis"],
        "records": [record for record in endpoint_estimate["records"] if record["source"] in names],
    }


def _atom_mask(frame: pd.DataFrame, endpoints: dict) -> np.ndarray:
    time = frame.time.to_numpy(float)
    _, inverse, counts = np.unique(time, return_inverse=True, return_counts=True)
    repeated = counts[inverse] > 1
    half_year = np.abs(2 * time - np.rint(2 * time)) <= 1e-10
    day = np.abs(365.25 * time - np.rint(365.25 * time)) <= 1e-10
    endpoint_times = [
        value
        for record in endpoints["records"]
        for value in (record["mode"], record["maximum"])
        if value is not None
    ]
    endpoint = np.isin(time, endpoint_times)
    return repeated | half_year | day | endpoint


def _selected_rows(
    episode: VisibleAIAEpisode,
    reference: pd.DataFrame,
    count: int,
    config: NativeWindowConfig,
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Keep only selected nearest rows; never materialize all query × reference rows."""
    result = []
    for first in range(0, len(episode.query), config.query_chunk):
        query = episode.query.iloc[first : first + config.query_chunk]
        weights = _weights(query, reference, episode.background, count, config.categorical_penalty)
        for row in weights:
            indices = np.flatnonzero(row)
            mass = row[indices]
            result.append((indices, mass / mass.sum()))
    return result


def _observed_competing_exit_distribution(
    episode: VisibleAIAEpisode,
    edges: np.ndarray,
    endpoint_estimate: dict,
    *,
    atoms: bool,
    config: NativeWindowConfig,
) -> TimeDistributionBatch:
    """Shrink visible C exit hazards toward background; censor exits are explicit."""
    event_config = EventExpertConfig(
        horizon=float(edges[-1]),
        bin_width=config.bin_width,
        neighbors=config.neighbors,
        background_neighbors=config.background_neighbors,
        prior_strength=config.hazard_prior_strength,
        smoothing=config.hazard_smoothing,
        categorical_penalty=config.categorical_penalty,
    )
    n, bins = len(episode.query), len(edges) - 1
    bin_mass = np.zeros((n, bins))
    component = {name: np.zeros(n) for name in COMPONENTS}
    remaining = np.zeros(n)
    endpoint_censor = np.zeros(n)
    for first in range(0, n, config.query_chunk):
        last = min(first + config.query_chunk, n)
        query = episode.query.iloc[first:last]
        public_weight = _weights(
            query,
            episode.background,
            episode.background,
            config.background_neighbors,
            config.categorical_penalty,
        )
        release_weight = _weights(
            query, episode.release, episode.background, config.neighbors, config.categorical_penalty
        )
        public = _counts(episode.background, public_weight, event_config)
        public += config.hazard_smoothing
        public /= public.sum(axis=2, keepdims=True)
        posterior = _counts(episode.release, release_weight, event_config)
        posterior += config.hazard_prior_strength * public
        posterior /= posterior.sum(axis=2, keepdims=True)
        survival = np.ones(last - first)
        for column in range(bins):
            exits = survival[:, None] * posterior[:, column, :3]
            if atoms and column == bins - 1:
                # Model censoring in the terminal observed bin as a visible
                # endpoint atom. Onset/death exits remain continuous there.
                bin_mass[first:last, column] = exits[:, :2].sum(axis=1)
                endpoint_censor[first:last] = exits[:, 2]
            else:
                bin_mass[first:last, column] = exits.sum(axis=1)
            for kind, index in (("onset", 0), ("death", 1), ("censor", 2)):
                component[kind][first:last] += exits[:, index]
            survival *= posterior[:, column, 3]
        remaining[first:last] = survival
    component["residual"] = remaining.copy()
    background_endpoint = endpoint_estimate["records"][0]["maximum"]
    endpoint = (
        float(background_endpoint)
        if background_endpoint is not None
        else float(episode.background.time.max())
    )
    if atoms:
        atom_times = np.array([endpoint])
        atom_mass = (remaining + endpoint_censor)[:, None]
    else:
        atom_times = np.array([])
        atom_mass = np.zeros((n, 0))
        bin_mass[:, -1] += remaining
    batch = TimeDistributionBatch(
        tuple(episode.query.challenge_row_id.astype(str)),
        edges,
        bin_mass,
        atom_times,
        atom_mass,
        component,
    )
    validate_time_distribution(batch)
    return batch


def _blend_observed_hazards(
    empirical: TimeDistributionBatch,
    hazard: TimeDistributionBatch,
    fraction: float,
) -> TimeDistributionBatch:
    if empirical.query_ids != hazard.query_ids or not np.array_equal(
        empirical.bin_edges, hazard.bin_edges
    ):
        raise ValueError("A5 empirical/hazard alignment mismatch")
    times = np.unique(np.r_[empirical.atom_times, hazard.atom_times])
    atom_mass = np.zeros((len(empirical.query_ids), len(times)))
    for batch, share in ((empirical, 1 - fraction), (hazard, fraction)):
        if len(batch.atom_times):
            index = np.searchsorted(times, batch.atom_times)
            atom_mass[:, index] += share * batch.atom_mass
    result = TimeDistributionBatch(
        empirical.query_ids,
        empirical.bin_edges,
        (1 - fraction) * empirical.bin_mass + fraction * hazard.bin_mass,
        times,
        atom_mass,
        {
            name: (1 - fraction) * empirical.component_mass[name]
            + fraction * hazard.component_mass[name]
            for name in COMPONENTS
        },
    )
    validate_time_distribution(result)
    return result


def visible_native_distribution(
    episode: VisibleAIAEpisode,
    *,
    source: str = "mixture",
    atoms: bool = True,
    config: NativeWindowConfig = NativeWindowConfig(),
) -> tuple[TimeDistributionBatch, dict, list[np.ndarray]]:
    """Build bins plus exact atoms from one visible episode and selected source."""
    validate_visible_episode(episode)
    if source not in NATIVE_SOURCES or type(atoms) is not bool:
        raise ValueError("Unknown native distribution source/atom setting")
    endpoints = estimate_visible_endpoints(episode)
    sources = []
    if source in ("background", "mixture"):
        sources.append(
            (
                "background",
                episode.background,
                config.background_neighbors,
                1.0 if source == "background" else 1 - config.mixture_release_fraction,
            )
        )
    if source in ("neighbor", "mixture"):
        sources.append(
            (
                "release",
                episode.release,
                config.neighbors,
                1.0 if source == "neighbor" else config.mixture_release_fraction,
            )
        )
    refs = []
    for label, frame, count, share in sources:
        if share == 0:
            continue
        own_endpoint = {
            "records": [record for record in endpoints["records"] if record["source"] == label]
        }
        refs.append(
            (
                frame.time.to_numpy(float),
                frame.onset.to_numpy(bool),
                frame.death.to_numpy(bool),
                _atom_mask(frame, own_endpoint),
                _selected_rows(episode, frame, count, config),
                share,
            )
        )
    max_time = max(float(episode.background.time.max()), float(episode.release.time.max()))
    bins = max(1, int(np.ceil(max_time / config.bin_width)))
    edges = np.arange(bins + 1, dtype=float) * config.bin_width
    if edges[-1] < max_time:
        edges = np.r_[edges, max_time]
    n = len(episode.query)
    bin_mass = np.zeros((n, len(edges) - 1))
    atom_rows: list[dict[float, float]] = [dict() for _ in range(n)]
    component = {name: np.zeros(n) for name in COMPONENTS}
    local_support: list[np.ndarray] = []
    for row in range(n):
        selected = []
        for times, onset, death, atom_mask, weights, share in refs:
            indices, mass = weights[row]
            scaled = mass * share
            for index, amount in zip(indices, scaled, strict=True):
                value = float(times[index])
                if onset[index]:
                    kind = "onset"
                elif death[index]:
                    kind = "death"
                elif atoms and atom_mask[index]:
                    kind = "censor"
                else:
                    kind = "residual"
                component[kind][row] += amount
                if atoms and atom_mask[index]:
                    atom_rows[row][value] = atom_rows[row].get(value, 0.0) + amount
                else:
                    column = min(
                        int(np.searchsorted(edges, value, side="right") - 1), len(edges) - 2
                    )
                    bin_mass[row, column] += amount
                selected.append((value, float(amount)))
        # Local candidate support uses the most influential visible observations.
        selected.sort(key=lambda item: -item[1])
        local_support.append(np.unique([time for time, _ in selected[: config.local_support]]))
    atom_times = np.array(sorted({time for row in atom_rows for time in row}), dtype=float)
    atom_mass = np.zeros((n, len(atom_times)))
    atom_index = {value: index for index, value in enumerate(atom_times)}
    for row, values in enumerate(atom_rows):
        for time, mass in values.items():
            atom_mass[row, atom_index[time]] = mass
    # Normalize only floating accumulation error; reject any structural mass error.
    total = bin_mass.sum(axis=1) + atom_mass.sum(axis=1)
    if not np.allclose(total, 1, rtol=0, atol=1e-12):
        raise ValueError("Native distribution lost mass")
    bin_mass /= total[:, None]
    atom_mass /= total[:, None]
    for values in component.values():
        values /= total
    batch = TimeDistributionBatch(
        tuple(episode.query.challenge_row_id.astype(str)),
        edges,
        bin_mass,
        atom_times,
        atom_mass,
        component,
    )
    validate_time_distribution(batch)
    if source == "mixture" and config.mixture_hazard_fraction > 0:
        hazard = _observed_competing_exit_distribution(
            episode,
            edges,
            endpoints,
            atoms=atoms,
            config=config,
        )
        batch = _blend_observed_hazards(batch, hazard, config.mixture_hazard_fraction)
    metadata = {
        "schema_version": "aia-native-window-v1",
        "source": source,
        "atoms_enabled": atoms,
        "basis": "uniform_within_bin",
        "config": asdict(config),
        "endpoint_estimate": endpoints,
        "atom_count": len(batch.atom_times),
        "bin_count": len(edges) - 1,
        "mixture_model": (
            "visible_empirical_plus_competing_observed_exit"
            if source == "mixture"
            else "visible_empirical"
        ),
        "local_support_count": [len(row) for row in local_support],
    }
    return batch, metadata, local_support


def native_candidates(
    distribution: TimeDistributionBatch,
    baseline: np.ndarray,
    local_support: list[np.ndarray],
    endpoint_estimate: dict,
    *,
    version: str = "local",
    config: NativeWindowConfig = NativeWindowConfig(),
) -> CandidateBatch:
    """Baseline, fixed grid or visible support windows on actual answer coordinates."""
    validate_time_distribution(distribution)
    if version not in NATIVE_CANDIDATES or len(local_support) != len(distribution.query_ids):
        raise ValueError("Invalid native candidate version/support")
    baseline = np.asarray(baseline, dtype=float)
    if baseline.shape != (len(distribution.query_ids),):
        raise ValueError("Baseline shape mismatch")
    modes = np.array(
        [
            value
            for record in endpoint_estimate["records"]
            for value in (record["mode"], record["maximum"])
            if value is not None
        ],
        dtype=float,
    )
    grid = build_candidate_batch(
        distribution.query_ids,
        [np.unique(np.r_[ACTIONS, answer]) for answer in baseline],
        baseline,
    )
    grid_window_answer = None
    if version != "fixed":
        grid_window_answer, _ = decode_native_window(distribution, grid, config=config)
    rows = []
    for row, answer in enumerate(baseline):
        if version == "fixed":
            values = grid.values[row, grid.valid[row]]
        else:
            support = (
                local_support[row]
                if version == "local"
                else np.unique(
                    np.r_[distribution.atom_times, distribution.bin_edges, local_support[row]]
                )
            )
            support = np.unique(np.r_[support, modes])
            values = generate_candidates(support, np.array([answer]), modes=modes, tau=config.tau)
            if version == "full":
                local_values = generate_candidates(
                    np.unique(np.r_[local_support[row], modes]),
                    np.array([answer]),
                    modes=modes,
                    tau=config.tau,
                )
                values = np.unique(np.r_[values, local_values])
            values = np.unique(np.r_[values, grid_window_answer[row]])
        rows.append(values)
    return build_candidate_batch(distribution.query_ids, rows, baseline)


def decode_native_window(
    distribution: TimeDistributionBatch,
    candidates: CandidateBatch,
    *,
    config: NativeWindowConfig = NativeWindowConfig(),
) -> tuple[np.ndarray, np.ndarray]:
    """Choose the maximum closed-window mass, preferring baseline on a tie."""
    probability = window_probability_candidates(
        distribution,
        candidates,
        tau=config.tau,
        query_chunk=config.query_chunk,
    )
    masked = np.where(candidates.valid, probability, -np.inf)
    best = masked.argmax(axis=1)
    top = masked[np.arange(len(best)), best]
    baseline = candidates.baseline_index
    best = np.where(masked[np.arange(len(best)), baseline] >= top - 1e-12, baseline, best)
    return candidates.values[np.arange(len(best)), best], probability


def predict_native_window(
    expert_id: str,
    episode: VisibleAIAEpisode,
    baseline: np.ndarray | None = None,
    *,
    config: NativeWindowConfig = NativeWindowConfig(),
    prepared: tuple[TimeDistributionBatch, dict, list[np.ndarray]] | None = None,
) -> tuple[np.ndarray, TimeDistributionBatch, CandidateBatch, np.ndarray, dict]:
    """One model-free native expert, with A4/A6 candidates and provenance."""
    if expert_id not in NATIVE_EXPERTS:
        raise ValueError("Unknown native window expert")
    if baseline is None:
        from shadow_zoo.methods.composition.aia_baselines import _reference_1nn

        baseline = _reference_1nn(episode)
    source, atoms, version = NATIVE_EXPERTS[expert_id]
    distribution, metadata, support = (
        prepared
        if prepared is not None
        else visible_native_distribution(
            episode,
            source=source,
            atoms=atoms,
            config=config,
        )
    )
    if (
        metadata["source"] != source
        or metadata["atoms_enabled"] != atoms
        or metadata["config"] != asdict(config)
    ):
        raise ValueError("Prepared native distribution differs from expert configuration")
    metadata = dict(metadata)
    candidates = native_candidates(
        distribution,
        np.asarray(baseline, dtype=float),
        support,
        source_endpoint_estimate(metadata["endpoint_estimate"], source),
        version=version,
        config=config,
    )
    answers, probabilities = decode_native_window(distribution, candidates, config=config)
    metadata["candidate_version"] = version
    metadata["candidate_endpoint_sources"] = [
        record["source"]
        for record in source_endpoint_estimate(
            metadata["endpoint_estimate"],
            source,
        )["records"]
    ]
    metadata["candidate_count"] = candidates.valid.sum(axis=1).astype(int).tolist()
    return answers, distribution, candidates, probabilities, metadata


def native_array_hash(*arrays: np.ndarray) -> str:
    """Hash array shape, dtype and bytes without depending on NPZ timestamps."""
    digest = hashlib.sha256(b"aia-native-array-v1\0")
    for item in arrays:
        array = np.ascontiguousarray(item)
        if array.dtype.kind in "USO":
            raise ValueError("Native hash accepts numeric and boolean arrays only")
        digest.update(json.dumps([array.shape, array.dtype.str]).encode("ascii"))
        digest.update(b"\0")
        digest.update(array.tobytes())
    return digest.hexdigest()
