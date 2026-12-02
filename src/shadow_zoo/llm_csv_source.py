"""Private artifact adapter for recorded LLM CSV responses, without API access.

Each call records one attempt in a fresh directory, including failed validation.
Callers own visible-input authorization and provider/source review. This adapter
does not connect an LLM backend to the registry or authorize model execution.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .methods.generators.llm_csv import core
from .methods.generators.llm_csv.core import CSVSpec, Validation, canonical, digest, validate_csv


def _text(value: object, name: str) -> None:
    if type(value) is not str or not value.strip() or "\x00" in value:
        raise ValueError(f"{name} requires explicit nonempty text")


@dataclass(frozen=True)
class VisibleInput:
    name: str
    role: str
    authority: str
    content: bytes

    def __post_init__(self) -> None:
        for name in ("name", "role", "authority"):
            _text(getattr(self, name), name)
        if type(self.content) is not bytes:
            raise TypeError("Visible input content must be immutable bytes")


def save_recorded_attempt(
    root: Path,
    *,
    attempt_id: str,
    spec: CSVSpec,
    prompt: bytes,
    visible_inputs: tuple[VisibleInput, ...],
    response: bytes,
    provider: str,
    model_revision: str,
    prompt_mode: str,
    call_id: str | None,
    generation_parameters: dict,
    usage: dict | None,
    wall_seconds: float | None,
    provider_payload: bytes | None = None,
) -> tuple[Path, Validation]:
    """Save raw input/output and validation once; no implicit API retry or repair.

    ``None`` usage/call ID/time/payload means unavailable, never zero. ``response``
    is the exact text response, which is also the candidate CSV. Optional original
    provider envelope bytes are stored separately. Metadata stays evaluator-private.
    """
    if (
        type(attempt_id) is not str
        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", attempt_id) is None
    ):
        raise ValueError("Invalid attempt_id")
    if type(spec) is not CSVSpec or type(prompt) is not bytes or type(response) is not bytes:
        raise TypeError("Expected CSVSpec and immutable prompt/response bytes")
    if type(visible_inputs) is not tuple or any(
        type(x) is not VisibleInput for x in visible_inputs
    ):
        raise TypeError("Visible inputs must be an explicit tuple")
    if len({x.name for x in visible_inputs}) != len(visible_inputs):
        raise ValueError("Duplicate visible input name")
    for name, value in [
        ("provider", provider),
        ("model_revision", model_revision),
        ("prompt_mode", prompt_mode),
    ]:
        _text(value, name)
    if call_id is not None:
        _text(call_id, "call_id")
    if wall_seconds is not None:
        try:
            valid_time = (
                type(wall_seconds) in (int, float)
                and math.isfinite(wall_seconds)
                and wall_seconds >= 0
            )
        except OverflowError:
            valid_time = False
        if not valid_time:
            raise ValueError("wall_seconds must be finite, nonnegative or unknown")
    if type(generation_parameters) is not dict or (usage is not None and type(usage) is not dict):
        raise TypeError("Parameters and available usage must be JSON objects")
    if provider_payload is not None and type(provider_payload) is not bytes:
        raise TypeError("Provider payload must be immutable bytes or unknown")
    # Snapshot mutable caller metadata before any filesystem operation.
    parameters = json.loads(canonical(generation_parameters))
    usage_snapshot = None if usage is None else json.loads(canonical(usage))
    request = {
        "schema_version": "shadow-zoo-recorded-llm-csv-attempt-v1",
        "attempt_id": attempt_id,
        "provider": provider,
        "model_revision": model_revision,
        "prompt_mode": prompt_mode,
        "generation_parameters": parameters,
        "spec": spec.as_dict(),
        "prompt": {"path": "prompt.bin", "sha256": digest(prompt), "bytes": len(prompt)},
        "visible_inputs": [
            {
                "name": x.name,
                "role": x.role,
                "authority": x.authority,
                "path": f"input-{i}.bin",
                "sha256": digest(x.content),
                "bytes": len(x.content),
            }
            for i, x in enumerate(visible_inputs)
        ],
        "input_authority_authenticated": False,
    }
    request_bytes = canonical(request)
    target = Path(root) / attempt_id
    target.mkdir(mode=0o700, parents=False, exist_ok=False)

    def put(name: str, raw: bytes) -> dict:
        path = target / name
        with path.open("xb") as stream:
            path.chmod(0o600)
            stream.write(raw)
        return {"path": name, "sha256": digest(raw), "bytes": len(raw)}

    put("request.json", request_bytes)
    put("prompt.bin", prompt)
    for index, item in enumerate(visible_inputs):
        put(f"input-{index}.bin", item.content)
    raw_ref = put("response.bin", response)
    csv_ref = put("candidate.csv", response)
    envelope_ref = (
        None if provider_payload is None else put("provider-payload.bin", provider_payload)
    )
    validation = validate_csv(response, spec)
    put(
        "receipt.json",
        canonical(
            {
                "schema_version": "shadow-zoo-recorded-llm-csv-receipt-v1",
                "request_sha256": digest(request_bytes),
            "spec_sha256": digest(canonical(spec.as_dict())),
            "implementation_sha256": {
                "shadow_zoo/llm_csv_source.py": digest(Path(__file__).read_bytes()),
                "shadow_zoo/methods/generators/llm_csv/core.py": digest(
                    Path(core.__file__).read_bytes()
                ),
            },
            "parser_environment": {
                "python_version": sys.version,
                "csv_field_size_limit": csv.field_size_limit(),
            },
                "call_id": call_id,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "usage": usage_snapshot,
                "wall_seconds": wall_seconds,
                "raw_response": raw_ref,
                "csv": csv_ref,
                "provider_payload": envelope_ref,
                "validation": validation.metadata(),
                "retry_or_repair_performed": False,
                "provider_called_by_adapter": False,
                "provider_provenance": "caller_supplied_unverified",
                "method_connection_approved": False,
                "performance_evaluated": False,
            }
        ),
    )
    return target, validation
