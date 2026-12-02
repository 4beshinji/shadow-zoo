"""Data-only identities for declared audited services, not arbitrary closure proofs."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass

SERVICES = ("nearest_time", "pool", "activate", "generate_release", "synthesis")


def canonical_data(value: object) -> str:
    """Strict finite JSON, preserving integer precision and numeric type identity."""
    def check(item):
        if type(item) is dict:
            if any(type(key) is not str for key in item):
                raise ValueError("Contract objects require string keys")
            for child in item.values():
                check(child)
        elif type(item) is list:
            for child in item:
                check(child)
        elif type(item) is float:
            if not math.isfinite(item):
                raise ValueError("Contract numbers must be finite")
        elif (item is not None and type(item) is not str
              and type(item) is not bool and type(item) is not int):
            raise ValueError("Contract values must be explicit JSON data")
    check(value)
    return json.dumps(value, sort_keys=True, allow_nan=False)


def data_digest(value: object) -> str:
    return hashlib.sha256(canonical_data(value).encode()).hexdigest()


def _text(value, label):
    if type(value) is not str or not value or value != value.strip():
        raise ValueError(f"Explicit canonical {label} required")
    return value


def _digest(value, label):
    if type(value) is not str or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ValueError(f"Explicit SHA-256 {label} required")
    return value


@dataclass(frozen=True, init=False)
class BackendBinding:
    """One immutable structural service declaration.

    declared_state_digest identifies the state schema/provenance/change policy,
    not fitted state values. Actual run-state hashes belong to runtime custody.
    JSON properties return copies. No callable, source path or payload is stored.
    """

    _canonical: str

    def __init__(
        self, service: str, module: str, qualname: str, source_artifact_digest: str,
        dependency_manifest: dict, config: dict, declared_state_digest: str, *,
        backend_id: str, version: str, abi: str, allowed_roles: tuple[str, ...],
        allowed_columns: tuple[str, ...], output_scale: str, ties: str, fallback: str,
        state_policy: dict, loaded_code_digest: str, availability: str = "available",
    ):
        service = _text(service, "service")
        availability = _text(availability, "availability")
        declared_state_digest = _digest(declared_state_digest, "declared state")
        if service not in SERVICES:
            raise ValueError("Unknown backend service")
        if availability not in {"available", "missing"}:
            raise ValueError("Unknown backend availability")
        for name, values in (("roles", allowed_roles), ("columns", allowed_columns)):
            if type(values) is not tuple:
                raise ValueError(f"Explicit ordered backend {name} required")
            for value in values:
                _text(value, name)
            if len(set(values)) != len(values):
                raise ValueError(f"Explicit ordered backend {name} required")
        for name, value in (("dependencies", dependency_manifest), ("config", config),
                            ("state policy", state_policy)):
            if type(value) is not dict:
                raise ValueError(f"Explicit backend {name} object required")
        if not dependency_manifest or not state_policy:
            raise ValueError("Backend dependency and state policy declarations are required")
        if data_digest(state_policy) != declared_state_digest:
            raise ValueError("Declared state policy digest differs")
        document = {
            "schema_version": "backend-binding-v2", "service": service,
            "module": _text(module, "module"), "qualname": _text(qualname, "qualname"),
            "source_artifact_digest": _digest(source_artifact_digest, "source artifact"),
            "dependency_manifest": dependency_manifest, "config": config,
            "declared_state_digest": declared_state_digest, "state_policy": state_policy,
            "backend_id": _text(backend_id, "backend ID"), "version": _text(version, "version"),
            "abi": _text(abi, "ABI"), "allowed_roles": list(allowed_roles),
            "allowed_columns": list(allowed_columns), "output_scale": _text(output_scale, "scale"),
            "ties": _text(ties, "ties"), "fallback": _text(fallback, "fallback"),
            "loaded_code_digest": _digest(loaded_code_digest, "loaded code"),
            "availability": availability,
        }
        object.__setattr__(self, "_canonical", canonical_data(document))

    def as_dict(self) -> dict:
        return json.loads(self._canonical)

    @property
    def service(self) -> str:
        return self.as_dict()["service"]

    @property
    def digest(self) -> str:
        return hashlib.sha256(self._canonical.encode()).hexdigest()

    @property
    def module(self) -> str:
        return self.as_dict()["module"]

    @property
    def qualname(self) -> str:
        return self.as_dict()["qualname"]

    @property
    def source_artifact_digest(self) -> str:
        return self.as_dict()["source_artifact_digest"]

    @property
    def dependency_manifest(self) -> dict:
        return self.as_dict()["dependency_manifest"]

    @property
    def config(self) -> dict:
        return self.as_dict()["config"]

    @property
    def declared_state_digest(self) -> str:
        return self.as_dict()["declared_state_digest"]

    @property
    def state_policy(self) -> dict:
        return self.as_dict()["state_policy"]

    @property
    def backend_id(self) -> str:
        return self.as_dict()["backend_id"]

    @property
    def version(self) -> str:
        return self.as_dict()["version"]

    @property
    def abi(self) -> str:
        return self.as_dict()["abi"]

    @property
    def output_scale(self) -> str:
        return self.as_dict()["output_scale"]

    @property
    def ties(self) -> str:
        return self.as_dict()["ties"]

    @property
    def fallback(self) -> str:
        return self.as_dict()["fallback"]

    @property
    def loaded_code_digest(self) -> str:
        return self.as_dict()["loaded_code_digest"]

    @property
    def availability(self) -> str:
        return self.as_dict()["availability"]

    @property
    def allowed_roles(self) -> tuple[str, ...]:
        return tuple(self.as_dict()["allowed_roles"])

    @property
    def allowed_columns(self) -> tuple[str, ...]:
        return tuple(self.as_dict()["allowed_columns"])
