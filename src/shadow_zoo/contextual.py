"""Native table/model lifecycle contracts alongside feature-only attack learning.

Prediction receives a visible episode and a caller-bound model state. Training
examples and their outcomes enter fit explicitly. Contextual generators declare
whether parent tables or owner-provided labels are required. There is no model
file discovery or executable deserialization in this public API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd

from .contracts import AttributeTask, TableSchema
from .input_contracts import validate_table


@dataclass(frozen=True)
class VisibleEpisode:
    schema: TableSchema
    release: pd.DataFrame
    background: pd.DataFrame
    query: pd.DataFrame
    query_ids: tuple[str, ...]
    attribute: AttributeTask | None = None

    def validate(self, *, method: str = "visible_episode") -> None:
        validate_table(self.release, self.schema, method=method, role="release")
        validate_table(self.background, self.schema, method=method, role="background")
        query_schema = self.attribute.query_schema(self.schema) if self.attribute else self.schema
        validate_table(self.query, query_schema, method=method, role="query")
        if (
            len(self.query_ids) != len(self.query)
            or len(set(self.query_ids)) != len(self.query_ids)
            or any(not isinstance(key, str) or not key for key in self.query_ids)
        ):
            raise ValueError("Opaque query identities must be unique, ordered strings")


@dataclass(frozen=True)
class GenerationContext:
    schema: TableSchema
    member: pd.DataFrame
    background: pd.DataFrame
    seed: int
    config: dict
    parent: pd.DataFrame | None = None
    owner_labels: dict[str, np.ndarray] = field(default_factory=dict)
    owner_schema: dict = field(default_factory=dict)

    def validate(self, *, method: str = "generation_context") -> None:
        validate_table(self.member, self.schema, method=method, role="member")
        validate_table(self.background, self.schema, method=method, role="background")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("Generation seed must be uint32")
        if self.parent is not None:
            validate_table(self.parent, self.schema, method=method, role="parent")
            if len(self.parent) != len(self.member):
                raise ValueError("Parent and member row coverage differs")
        for values in self.owner_labels.values():
            if np.asarray(values).shape != (len(self.member),):
                raise ValueError("Owner labels must align with member rows")


@dataclass(frozen=True)
class TrainingProvenance:
    input_hashes: dict[str, str]
    population_ids: tuple[str, ...]
    lineage_ids: tuple[str, ...]
    role: str
    source_contract: str

    def validate(self) -> None:
        if self.role not in {"fit", "calibration", "authorized_historical_checkpoint"}:
            raise ValueError("Training provenance role is not permitted")
        if (
            not self.input_hashes
            or not self.population_ids
            or not self.lineage_ids
            or len(set(self.population_ids)) != len(self.population_ids)
            or len(set(self.lineage_ids)) != len(self.lineage_ids)
            or any(not isinstance(key, str) or not key for key in self.input_hashes)
            or any(
                not isinstance(key, str) or not key
                for key in (*self.population_ids, *self.lineage_ids)
            )
            or not isinstance(self.source_contract, str)
            or not self.source_contract
            or any(
                not isinstance(value, str)
                or len(value) != 64
                or any(c not in "0123456789abcdef" for c in value)
                for value in self.input_hashes.values()
            )
        ):
            raise ValueError(
                "Explicit source/input hashes and independent identity declarations required"
            )


@dataclass(frozen=True)
class ModelState:
    method_id: str
    payload: Any
    provenance: TrainingProvenance
    schema: TableSchema

    def validate(self, method_id: str, schema: TableSchema) -> None:
        self.provenance.validate()
        if self.method_id != method_id or self.schema != schema:
            raise ValueError("Model method/schema binding differs")


@dataclass(frozen=True)
class TableAttackLifecycle:
    name: str
    version: str
    fit: Callable
    predict: Callable
    input_contract: str


@dataclass(frozen=True)
class ContextGeneratorLifecycle:
    name: str
    version: str
    fit: Callable
    sample: Callable
    input_contract: str


class ContextualRegistry:
    """Additional native lifecycles; the original feature API remains unchanged."""

    def __init__(self) -> None:
        self.attacks: dict[str, TableAttackLifecycle] = {}
        self.generators: dict[str, ContextGeneratorLifecycle] = {}

    def register_attack(self, adapter: TableAttackLifecycle) -> None:
        if (
            not adapter.name
            or not adapter.version
            or not adapter.input_contract
            or not callable(adapter.fit)
            or not callable(adapter.predict)
            or adapter.name in self.attacks
        ):
            raise ValueError("Invalid or duplicate native attack lifecycle")
        self.attacks[adapter.name] = adapter

    def register_generator(self, adapter: ContextGeneratorLifecycle) -> None:
        if (
            not adapter.name
            or not adapter.version
            or not adapter.input_contract
            or not callable(adapter.fit)
            or not callable(adapter.sample)
            or adapter.name in self.generators
        ):
            raise ValueError("Invalid or duplicate contextual generator lifecycle")
        self.generators[adapter.name] = adapter
