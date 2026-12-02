"""Opt-in declared public static specifications, never model payload serialization.

Custody and approval declarations are trusted caller inputs, not authenticated
permissions. No attribute of the opaque model argument is inspected. This is a
Zoo-original export boundary, not a privacy or model-identity verifier.
"""

from __future__ import annotations

from importlib import import_module

from .input_contracts import SafeModelExportError

REQUEST_VERSION = "model-export-request-v1"
PUBLIC_VERSION = "model-public-static-spec-v1"
_CODEC_ID = "shadow-zoo.strict-json-model"
_CODEC_VERSION = "1"
_KINDS = ("empirical", "logistic", "visible_selector")
_SPEC_FIELDS = {"method_id", "method_version", "public_spec_revision", "public_spec_sha256"}
_REQUEST_FIELDS = {
    "schema_version", "source_custody", "recipient", "content", "public_spec_approved", "codec",
}


def _exact_fields(value: object, fields: set[str]) -> bool:
    # Check exact key types before hashing/comparing any caller-supplied key.
    return (
        type(value) is dict
        and all(type(key) is str for key in value)
        and set(value) == fields
    )


def _choice(value: object, choices: tuple[str, ...]) -> bool:
    return type(value) is str and value in choices


def _codec_available() -> bool:
    # No encode/decode/digest, optional native import, or fallback serializer.
    available = False
    try:
        codec = import_module("shadow_zoo.model_codec")
        actual = (codec.CODEC_ID, codec.CODEC_VERSION, codec.KINDS)
        available = (
            type(actual[0]) is str and actual[0] == _CODEC_ID
            and type(actual[1]) is str and actual[1] == _CODEC_VERSION
            and type(actual[2]) is tuple
            and all(type(kind) is str for kind in actual[2])
            and actual[2] == _KINDS
        )
    except Exception:
        pass
    return available


def preflight_model_export(model: object, *, request: dict, public_spec: dict) -> dict:
    """Return a fresh static-spec projection, without inspecting ``model``.

    Only separately approved public text is copied. This cannot establish that
    the declared kind/codec/spec describes the opaque model, that the approving
    caller has authority, or that approved text is semantically safe to publish.
    """
    if not _exact_fields(request, _REQUEST_FIELDS):
        raise SafeModelExportError()
    if (
        not _choice(request["schema_version"], (REQUEST_VERSION,))
        or not _choice(request["source_custody"], ("owner_private", "attacker_model"))
        or not _choice(request["recipient"], ("public",))
        or not _choice(request["content"], ("public_static_spec", "model_payload"))
    ):
        raise SafeModelExportError()
    if type(request["public_spec_approved"]) is not bool or not request["public_spec_approved"]:
        raise SafeModelExportError("approval_required", "public_spec")
    codec = request["codec"]
    if not _exact_fields(codec, {"id", "version", "kind"}):
        raise SafeModelExportError("unsupported_codec", "codec")
    if (
        not _choice(codec["id"], (_CODEC_ID,))
        or not _choice(codec["version"], (_CODEC_VERSION,))
        or not _choice(codec["kind"], _KINDS)
    ):
        raise SafeModelExportError("unsupported_codec", "codec")
    # Capture plain immutable values before constructing output. No private
    # provenance/contract digest is used as a replacement for public approval.
    custody, content, kind = request["source_custody"], request["content"], codec["kind"]
    if content == "model_payload":
        code = (
            "owner_raw_payload_forbidden"
            if custody == "owner_private" and kind == "empirical"
            else "payload_export_unsupported"
        )
        raise SafeModelExportError(code)
    if not _exact_fields(public_spec, _SPEC_FIELDS):
        raise SafeModelExportError("invalid_public_spec", "public_spec")
    if any(type(value) is not str or not value for value in public_spec.values()):
        raise SafeModelExportError("invalid_public_spec", "public_spec")
    digest = public_spec["public_spec_sha256"]
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise SafeModelExportError("invalid_public_spec", "public_spec")
    approved = dict(public_spec)
    if not _codec_available():
        # Raise outside the import exception handler: __context__ contains no
        # potentially private backend exception, even when introspected.
        raise SafeModelExportError("dependency_unavailable", "codec")
    return {
        "schema_version": PUBLIC_VERSION,
        "status": "declared_unverified",
        "source_custody": custody,
        "codec": {"id": _CODEC_ID, "version": _CODEC_VERSION, "kind": kind},
        "public_spec": approved,
        "formal_privacy_guarantee": None,
    }


def export_model_metadata(model: object, *, request: dict, public_spec: dict) -> dict:
    """Export only the separately approved declared public static specification."""
    return preflight_model_export(model, request=request, public_spec=public_spec)


def validate_public_release(
    frame: object, schema: object, *, allowed_columns: tuple[str, ...]
) -> None:
    """Validate a separate release table against explicitly permitted columns.

    Existing table dtype/missing/finite rules apply. Values equal to private
    values are not prohibited by name or content heuristics. Allowed columns
    are an external declaration; this does not authenticate game permissions.
    """
    from pandas import DataFrame

    from .contracts import TableSchema
    from .input_contracts import validate_table

    valid = type(frame) is DataFrame and type(schema) is TableSchema
    if valid:
        sequences = (allowed_columns, schema.columns, schema.numeric, schema.categorical)
        valid = all(
            type(seq) is tuple and all(type(name) is str and name for name in seq)
            for seq in sequences
        )
    if valid:
        valid = (
            bool(allowed_columns) and len(set(allowed_columns)) == len(allowed_columns)
            and set(schema.columns) <= set(allowed_columns)
            and all(type(name) is str for name in frame.columns)
        )
    if not valid:
        raise SafeModelExportError("invalid_release", "release")
    failed = False
    try:
        validate_table(frame, schema, method="model_export", role="public_release")
    except Exception:
        failed = True
    if failed:
        raise SafeModelExportError("invalid_release", "release")
