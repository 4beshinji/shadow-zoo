"""Schema and adapter contracts, independent of any competition kit."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class TableSchema:
    """Ordered visible columns; identifiers and scoring labels are kept elsewhere."""

    columns: tuple[str, ...]
    numeric: tuple[str, ...]
    categorical: tuple[str, ...]

    def __post_init__(self) -> None:
        for name in ("columns", "numeric", "categorical"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        all_columns = (*self.numeric, *self.categorical)
        if (
            not self.columns
            or any(not isinstance(c, str) or not c for c in self.columns)
            or len(set(self.columns)) != len(self.columns)
            or len(set(all_columns)) != len(all_columns)
            or set(all_columns) != set(self.columns)
        ):
            raise ValueError("Schema must classify each visible column exactly once")

    @classmethod
    def from_dict(cls, value: dict) -> TableSchema:
        if set(value) != {"columns", "numeric", "categorical"}:
            raise ValueError("Schema fields differ")
        return cls(*(tuple(value[k]) for k in ("columns", "numeric", "categorical")))

    def as_dict(self) -> dict:
        return {k: list(getattr(self, k)) for k in ("columns", "numeric", "categorical")}


@dataclass
class DatasetBundle:
    """Adapter-owned source partitions and custody, before experiment subdivision."""

    schema: TableSchema
    partitions: dict[str, Any]
    source_ids: dict[str, list[str]]
    custody: dict
    source_files: tuple[Path, ...] = ()
    group_ids: dict[str, list[str]] | None = None
    group_unit: str | None = None


@dataclass
class HierarchicalDatasetBundle:
    """Explicit v2 owner-side hierarchy, never added to a legacy DatasetBundle.

    level_ids[partition][level] is aligned with the visible table's row order.
    Identity columns name private source columns that must not enter schema.
    The hierarchy and source identities remain outside method table inputs.
    """

    schema: TableSchema
    partitions: dict[str, Any]
    source_ids: dict[str, list[str]]
    custody: dict
    level_ids: dict[str, dict[str, list[str]]]
    source_files: tuple[Path, ...] = ()
    identity_columns: tuple[str, ...] = ()


@dataclass(frozen=True)
class AttributeTask:
    """A single hidden target with an explicit query-column information budget."""

    target: str
    known_columns: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "known_columns", tuple(self.known_columns))
        if (
            not isinstance(self.target, str)
            or not self.target
            or not self.known_columns
            or any(not isinstance(c, str) or not c for c in self.known_columns)
            or len(set(self.known_columns)) != len(self.known_columns)
            or self.target in self.known_columns
        ):
            raise ValueError("Attribute task requires a hidden target and unique known columns")

    @classmethod
    def from_dict(cls, value: dict) -> AttributeTask:
        if not isinstance(value, dict) or set(value) != {"target", "known_columns"}:
            raise ValueError("Attribute task fields differ")
        if not isinstance(value["known_columns"], list):
            raise ValueError("Known columns must be a list")
        return cls(value["target"], tuple(value["known_columns"]))

    def query_schema(self, schema: TableSchema) -> TableSchema:
        if self.target not in schema.columns or set(self.known_columns) - set(schema.columns):
            raise ValueError("Attribute columns differ from dataset schema")
        return TableSchema(
            self.known_columns,
            tuple(c for c in self.known_columns if c in schema.numeric),
            tuple(c for c in self.known_columns if c in schema.categorical),
        )


@dataclass(frozen=True)
class Adapter:
    """Versioned dataset loader or visible-input method bank.

    source_files must include local helper dependencies outside the zoo package.
    Third-party dependencies are recorded by the runner's environment contract.
    """

    name: str
    version: str
    function: Callable
    source_files: tuple[Path, ...] = field(default_factory=tuple)
    prepare_inputs: Callable | None = None


class Registry:
    """Open catalogs of dataset, generator-bank and attack-bank adapters."""

    def __init__(self) -> None:
        self.catalogs: dict[str, dict[str, Adapter]] = {
            "dataset": {},
            "generator": {},
            "attack": {},
        }

    def register(self, kind: str, adapter: Adapter) -> None:
        if kind not in self.catalogs or not adapter.name or not adapter.version:
            raise ValueError("Invalid adapter identity")
        if adapter.prepare_inputs is not None and not callable(adapter.prepare_inputs):
            raise ValueError("Input preparation must be callable")
        if adapter.name in self.catalogs[kind]:
            raise ValueError("Adapter already registered")
        self.catalogs[kind][adapter.name] = adapter

    def get(self, kind: str, name: str) -> Adapter:
        try:
            return self.catalogs[kind][name]
        except KeyError as error:
            raise ValueError(f"Unregistered {kind} adapter: {name}") from error


@dataclass(frozen=True)
class ArtifactRef:
    """T08 common exact-byte reference; a value contract, never read authority."""

    path: str
    sha256: str
    bytes: int

    def __post_init__(self) -> None:
        from .artifacts import checked_reference

        checked_reference(self.as_dict())

    @classmethod
    def from_dict(cls, value: dict) -> ArtifactRef:
        from .artifacts import checked_reference

        return cls(**checked_reference(value))

    def as_dict(self) -> dict:
        return {"path": self.path, "sha256": self.sha256, "bytes": self.bytes}
