"""Opt-in ordered feature metadata; no learner or runner dispatch is installed.

Zoo-original AA02 contract. Declarations compare meaning, not fit authenticity.
The independently held expected contract belongs to the trusted caller.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass
from typing import Any, Mapping

import numpy as np
import pandas as pd

__all__ = [
    "ContractMismatch", "SourceDefinition", "ScoreSemantics", "FeatureDefinition",
    "FeatureContract", "FeatureBatch", "OutputContract", "validate_head_roster",
    "parameter_digest",
]


class ContractMismatch(ValueError):
    """A metadata/array contract failed; diagnostics contain field paths only."""


def _require(condition: bool, field: str) -> None:
    if not condition:
        raise ContractMismatch(field)


def _text(value: Any, field: str) -> None:
    _require(type(value) is str and bool(value.strip()), field)


def _digest(value: Any, field: str) -> None:
    _require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, field)


def _normalize(
    value: Any, active: set[int] | None = None, *, allow_tuple: bool = False,
) -> Any:
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        _require(-(2**53) < value < 2**53, "metadata.integer")
        return value
    if type(value) is float:
        _require(math.isfinite(value), "metadata.float")
        return 0.0 if value == 0.0 else value
    _require(type(value) in (dict, list) or (allow_tuple and type(value) is tuple),
             "metadata.type")
    active = set() if active is None else active
    _require(id(value) not in active, "metadata.cycle")
    active.add(id(value))
    try:
        if type(value) is dict:
            _require(all(type(k) is str for k in value), "metadata.key")
            return {k: _normalize(v, active, allow_tuple=allow_tuple) for k, v in value.items()}
        return [_normalize(v, active, allow_tuple=allow_tuple) for v in value]
    finally:
        active.remove(id(value))


def _canonical(value: Any) -> bytes:
    return json.dumps(_normalize(value, allow_tuple=True), sort_keys=True, allow_nan=False).encode()


def _hash(value: dict) -> str:
    # AA01 metadata convention: retain numeric types/order; normalize negative zero.
    return hashlib.sha256(_canonical(value)).hexdigest()


def parameter_digest(parameters: dict) -> str:
    """Digest an explicit setting snapshot, never infer it from a feature name."""
    _require(type(parameters) is dict, "parameters.mapping")
    _normalize(parameters)
    return _hash(parameters)


def _compare(observed: dict, expected: dict, prefix: str) -> None:
    for key in expected:
        _require(_canonical(observed[key]) == _canonical(expected[key]), f"{prefix}.{key}")


@dataclass(frozen=True)
class SourceDefinition:
    """Issuer-declared revision and independently reviewed source closure digest."""

    revision: str
    sha256: str

    def __post_init__(self) -> None:
        _text(self.revision, "source.revision")
        _digest(self.sha256, "source.sha256")


@dataclass(frozen=True)
class ScoreSemantics:
    target: str
    target_unit: str
    unit: str
    direction: str
    link: str
    scale: str

    def __post_init__(self) -> None:
        for name in ("target", "target_unit", "unit", "link", "scale", "direction"):
            _text(getattr(self, name), f"score.{name}")
        _require(self.direction in ("higher_is_positive", "lower_is_positive"), "score.direction")


@dataclass(frozen=True)
class FeatureDefinition:
    feature_id: str
    method_id: str
    source: SourceDefinition
    score: ScoreSemantics
    parameter_sha256: str

    def __post_init__(self) -> None:
        _text(self.feature_id, "feature.feature_id")
        _text(self.method_id, "feature.method_id")
        _require(type(self.source) is SourceDefinition, "feature.source")
        _require(type(self.score) is ScoreSemantics, "feature.score")
        _digest(self.parameter_sha256, "feature.parameter_sha256")


@dataclass(frozen=True)
class FeatureContract:
    """Ordered score columns and each method's (mean, population-std) descriptor.

    semantic_sha256 excludes only the world-specific preprocessing state digest.
    verify_binding requires a trusted expected contract for THIS world; it never
    requires a legitimate new world's fitted state to equal a training world's.
    """

    methods: tuple[FeatureDefinition, ...]
    descriptor_names: tuple[str, ...]
    source: SourceDefinition
    preprocessing_policy: str
    preprocessing_state_sha256: str
    dtype: str
    feature_dimension: int
    descriptor_dimension: int
    schema_version: str = "shadow-zoo-feature-contract-v2"

    def __post_init__(self) -> None:
        _require(self.schema_version == "shadow-zoo-feature-contract-v2", "feature.schema_version")
        _require(type(self.methods) is tuple and bool(self.methods), "feature.methods")
        _require(all(type(m) is FeatureDefinition for m in self.methods), "feature.methods")
        _require(len(set(self.feature_names)) == len(self.methods), "feature.feature_names")
        ids = tuple(m.method_id for m in self.methods)
        _require(len(set(ids)) == len(ids), "feature.method_ids")
        expected = tuple(f"{m}:{stat}" for m in ids for stat in ("mean", "std"))
        _require(type(self.descriptor_names) is tuple and self.descriptor_names == expected,
                 "feature.descriptor_names")
        _require(type(self.source) is SourceDefinition, "feature.source")
        _text(self.preprocessing_policy, "feature.preprocessing_policy")
        _digest(self.preprocessing_state_sha256, "feature.preprocessing_state_sha256")
        _require(type(self.dtype) is str and self.dtype in ("float32", "float64"), "feature.dtype")
        _require(type(self.feature_dimension) is int and
                 self.feature_dimension == len(self.methods), "feature.feature_dimension")
        _require(type(self.descriptor_dimension) is int and
                 self.descriptor_dimension == len(expected), "feature.descriptor_dimension")

    @property
    def feature_names(self) -> tuple[str, ...]:
        return tuple(m.feature_id for m in self.methods)

    @property
    def semantic_sha256(self) -> str:
        metadata = asdict(self)
        del metadata["preprocessing_state_sha256"]
        return _hash(metadata)

    @property
    def binding_sha256(self) -> str:
        return _hash(asdict(self))

    def verify_semantics(self, expected: FeatureContract) -> None:
        _require(type(expected) is FeatureContract, "feature.expected")
        observed, wanted = asdict(self), asdict(expected)
        del observed["preprocessing_state_sha256"], wanted["preprocessing_state_sha256"]
        _compare(observed, wanted, "feature")

    def verify_binding(self, expected: FeatureContract) -> None:
        _require(type(expected) is FeatureContract, "feature.expected")
        _compare(asdict(self), asdict(expected), "feature")


@dataclass(frozen=True, eq=False)
class FeatureBatch:
    """Owned finite arrays plus their observed contract, without labels or IDs.

    Only verify_binding returns arrays for consumption. Construction checks shape,
    dtype and finite values but cannot authenticate the producer's declarations.
    """

    contract: FeatureContract
    _features: np.ndarray
    _descriptor: np.ndarray

    def __post_init__(self) -> None:
        _require(type(self.contract) is FeatureContract, "batch.contract")
        for name, value, dimension in (
            ("features", self._features, 2), ("descriptor", self._descriptor, 1),
        ):
            _require(type(value) is np.ndarray, f"batch.{name}.array")
            _require(value.ndim == dimension, f"batch.{name}.ndim")
            _require(value.dtype == np.dtype(self.contract.dtype), f"batch.{name}.dtype")
            _require(bool(np.isfinite(value).all()), f"batch.{name}.finite")
            # Immutable bytes own storage, so caller aliases and setflags cannot mutate it.
            owned = np.frombuffer(value.tobytes(order="C"), dtype=value.dtype).reshape(value.shape)
            object.__setattr__(self, f"_{name}", owned)
        _require(self._features.shape[1] == self.contract.feature_dimension,
                 "batch.features.dimension")
        _require(self._descriptor.shape == (self.contract.descriptor_dimension,),
                 "batch.descriptor.dimension")

    def verify_binding(self, expected: FeatureContract) -> tuple[np.ndarray, np.ndarray]:
        self.contract.verify_binding(expected)
        return self._features, self._descriptor

    @classmethod
    def from_named_tables(
        cls, contract: FeatureContract, features: pd.DataFrame, descriptor: pd.Series,
        *, expected: FeatureContract,
    ) -> FeatureBatch:
        """Explicit conversion boundary: verify metadata, then intentionally reorder.

        This does not hash/recompute preprocessing, infer meaning from column names,
        cast dtype, repair missing/extra/duplicate names, or read table row IDs.
        """
        _require(type(contract) is FeatureContract, "batch.contract")
        contract.verify_binding(expected)
        _require(type(features) is pd.DataFrame, "batch.named_features")
        _require(type(descriptor) is pd.Series, "batch.named_descriptor")
        _require(features.columns.is_unique and
                 set(features.columns) == set(contract.feature_names), "batch.feature_names")
        _require(descriptor.index.is_unique and
                 set(descriptor.index) == set(contract.descriptor_names), "batch.descriptor_names")
        return cls(contract, features.loc[:, list(contract.feature_names)].to_numpy(copy=True),
                   descriptor.loc[list(contract.descriptor_names)].to_numpy(copy=True))


@dataclass(frozen=True)
class OutputContract:
    kind: str
    score: ScoreSemantics
    class_order: tuple[int, ...]
    positive_class: int | None
    value_range: tuple[float, float] | None
    tie_rule: str
    source_feature_id: str | None
    shape: str = "query_vector"
    schema_version: str = "shadow-zoo-output-contract-v2"

    def __post_init__(self) -> None:
        _require(self.schema_version == "shadow-zoo-output-contract-v2", "output.schema_version")
        _require(self.shape == "query_vector", "output.shape")
        _require(type(self.score) is ScoreSemantics, "output.score")
        _require(type(self.class_order) is tuple and
                 all(type(v) is int for v in self.class_order) and
                 len(set(self.class_order)) == len(self.class_order), "output.class_order")
        if self.kind == "membership_probability":
            _require(self.score == ScoreSemantics("membership", "membership_indicator", "1",
                     "higher_is_positive", "expit", "probability"), "output.score")
            _require(self.class_order == (0, 1) and type(self.positive_class) is int and
                     self.positive_class == 1, "output.positive_class")
            _require(type(self.value_range) is tuple and len(self.value_range) == 2 and
                     all(type(v) is float and math.isfinite(v) for v in self.value_range) and
                     self.value_range == (0.0, 1.0), "output.value_range")
            _require(self.tie_rule == "not_applicable" and self.source_feature_id is None,
                     "output.selection")
        elif self.kind == "selected_score":
            _require(self.class_order == () and self.positive_class is None,
                     "output.class_order")
            _require(self.value_range is None, "output.value_range")
            _require(self.tie_rule == "first_declared_feature", "output.tie_rule")
            _text(self.source_feature_id, "output.source_feature_id")
        else:
            raise ContractMismatch("output.kind")

    @classmethod
    def logistic(cls) -> OutputContract:
        return cls("membership_probability", ScoreSemantics(
            "membership", "membership_indicator", "1", "higher_is_positive", "expit",
            "probability"), (0, 1), 1, (0.0, 1.0), "not_applicable", None)

    @classmethod
    def selector(cls, contract: FeatureContract, selected_feature_id: str) -> OutputContract:
        """Declare a selected raw column; W01 does not select or predict anything."""
        _require(type(contract) is FeatureContract, "output.feature_contract")
        matches = [m for m in contract.methods if m.feature_id == selected_feature_id]
        _require(len(matches) == 1, "output.source_feature_id")
        return cls("selected_score", matches[0].score, (), None, None,
                   "first_declared_feature", selected_feature_id)

    @property
    def binding_sha256(self) -> str:
        return _hash(asdict(self))

    def verify_binding(self, expected: OutputContract) -> None:
        _require(type(expected) is OutputContract, "output.expected")
        _compare(asdict(self), asdict(expected), "output")


def _metadata(value: Any) -> bool:
    try:
        _normalize(value)
    except (ContractMismatch, RecursionError):
        return False
    return True


def validate_head_roster(heads: Mapping[str, Any], expected: tuple[str, ...]) -> None:
    """Check a separately held exact roster; native head validity stays local.

    Additional entries are permitted only inside data-only __metadata__. It cannot
    contain executable heads. This does not authenticate an issuer or fit receipt.
    """
    _require(type(expected) is tuple and all(type(k) is str and bool(k) for k in expected),
             "heads.expected")
    _require(len(set(expected)) == len(expected) and "__metadata__" not in expected,
             "heads.expected")
    _require(type(heads) is dict and all(type(k) is str for k in heads), "heads.mapping")
    _require(set(heads) - {"__metadata__"} == set(expected), "heads.roster")
    if "__metadata__" in heads:
        _require(type(heads["__metadata__"]) is dict and _metadata(heads["__metadata__"]),
                 "heads.__metadata__")
