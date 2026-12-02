"""AA07-W02 synthetic custody fixtures; no native-memory or rights certification.

All parameter settings are literal pytest tuples below. Approved public_spec
values are explicit caller declarations; private model state remains opaque.
"""

import copy
import hashlib
import json
import logging
import traceback
from types import SimpleNamespace

import pandas as pd
import pytest

from shadow_zoo import model_export
from shadow_zoo.contextual import ModelState, TrainingProvenance
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import SafeModelExportError
from shadow_zoo.methods.generators.empirical.lifecycle import fit_empirical, sample_empirical
from shadow_zoo.model_codec import decode_model, encode_model

SECRET = "PRIVATE_SENTINEL_AA07_NOT_PUBLIC_4817"


def request(*, custody="owner_private", content="public_static_spec", kind="empirical"):
    return {
        "schema_version": "model-export-request-v1",
        "source_custody": custody,
        "recipient": "public",
        "content": content,
        "public_spec_approved": True,
        "codec": {"id": "shadow-zoo.strict-json-model", "version": "1", "kind": kind},
    }


def public_spec():
    return {
        "method_id": "empirical_controls",
        "method_version": "2",
        "public_spec_revision": "published-spec-v1",
        "public_spec_sha256": "a" * 64,
    }


def assert_safe_error(call, *, code=None):
    """Inspect only the caught safe exception, never frame locals or private inputs."""
    with pytest.raises(SafeModelExportError) as captured:
        call()
    error = captured.value
    if code is not None:
        assert error.details["code"] == code
    visible = "\n".join(
        [str(error), repr(error), json.dumps(error.details), *traceback.format_exception(error)]
    )
    assert SECRET not in visible
    assert error.__context__ is None
    assert error.__cause__ is None
    return error


class HookBomb:
    """No reflection, conversion, cloning, or serialization is authorized."""

    def __getattribute__(self, name):
        raise AssertionError("opaque model attribute access: " + SECRET)

    def __repr__(self):
        raise AssertionError("opaque model repr: " + SECRET)

    def __str__(self):
        raise AssertionError("opaque model str: " + SECRET)

    def __iter__(self):
        raise AssertionError("opaque model iteration: " + SECRET)

    def __reduce_ex__(self, protocol):
        raise AssertionError("opaque model serialization: " + SECRET)

    def __deepcopy__(self, memo):
        raise AssertionError("opaque model deepcopy: " + SECRET)


class DictBomb(dict):
    def __iter__(self):
        raise AssertionError("dict subclass iteration: " + SECRET)

    def __repr__(self):
        raise AssertionError("dict subclass repr: " + SECRET)

    def keys(self):
        raise AssertionError("dict subclass keys: " + SECRET)

    def items(self):
        raise AssertionError("dict subclass items: " + SECRET)


class StringBomb(str):
    def __hash__(self):
        raise AssertionError("string subclass hashing: " + SECRET)

    def __eq__(self, other):
        raise AssertionError("string subclass equality: " + SECRET)

    def __str__(self):
        raise AssertionError("string subclass conversion: " + SECRET)

    def __repr__(self):
        raise AssertionError("string subclass repr: " + SECRET)


class PropertyHead:
    @property
    def head(self):
        raise AssertionError("head property: " + SECRET)

    @property
    def method_id(self):
        raise AssertionError("method property: " + SECRET)


@pytest.mark.parametrize("case", ["none", "properties", "opaque"])
def test_model_identity_and_properties_are_outside_metadata_contract(case):
    private = {"none": None, "properties": PropertyHead(), "opaque": HookBomb()}[case]
    result = model_export.export_model_metadata(
        private, request=request(), public_spec=public_spec()
    )
    assert result["status"] == "declared_unverified"


@pytest.mark.parametrize("serializer", ["encode_model", "decode_model", "model_digest"])
def test_no_codec_serialization_or_digest_called(serializer, monkeypatch):
    from shadow_zoo import model_codec

    def forbidden(*args, **kwargs):
        raise AssertionError("serialization hook: " + SECRET)

    monkeypatch.setattr(model_codec, serializer, forbidden)
    result = model_export.export_model_metadata(
        HookBomb(), request=request(), public_spec=public_spec()
    )
    assert result["formal_privacy_guarantee"] is None


@pytest.mark.parametrize("failure", ["exception", "id", "version", "kinds", "native_constants"])
def test_dependency_failures_hide_original_exception_and_backend_values(
    failure, monkeypatch, caplog
):
    backend = SimpleNamespace(
        CODEC_ID="shadow-zoo.strict-json-model", CODEC_VERSION="1",
        KINDS=("empirical", "logistic", "visible_selector"),
    )
    if failure == "id":
        backend.CODEC_ID = SECRET
    elif failure == "version":
        backend.CODEC_VERSION = SECRET
    elif failure == "kinds":
        backend.KINDS = (SECRET,)
    elif failure == "native_constants":
        backend.CODEC_ID = HookBomb()

    def acquire(name):
        assert name == "shadow_zoo.model_codec"
        if failure == "exception":
            raise ValueError(SECRET)
        return backend

    monkeypatch.setattr(model_export, "import_module", acquire)
    with caplog.at_level(logging.DEBUG):
        assert_safe_error(
            lambda: model_export.export_model_metadata(
                HookBomb(), request=request(), public_spec=public_spec()
            ),
            code="dependency_unavailable",
        )
    assert SECRET not in caplog.text


@pytest.mark.parametrize("case", ["secret_labels", "string_subclasses", "opaque_labels"])
def test_safe_error_constructor_never_formats_untrusted_labels(case):
    if case == "secret_labels":
        code, field = SECRET, SECRET
    elif case == "string_subclasses":
        code, field = StringBomb(SECRET), StringBomb(SECRET)
    else:
        code, field = HookBomb(), HookBomb()

    def refuse():
        raise SafeModelExportError(code, field)

    error = assert_safe_error(refuse, code="invalid_request")
    assert error.details["field"] == "request"


@pytest.mark.parametrize("entry", ["preflight_model_export", "export_model_metadata"])
@pytest.mark.parametrize("custody", ["owner_private", "attacker_model"])
@pytest.mark.parametrize("kind", ["empirical", "logistic", "visible_selector"])
def test_explicit_public_projection_and_no_alias(entry, custody, kind):
    selected = request(custody=custody, kind=kind)
    declared = public_spec()
    result = getattr(model_export, entry)(HookBomb(), request=selected, public_spec=declared)
    assert result == {
        "schema_version": "model-public-static-spec-v1",
        "status": "declared_unverified",
        "source_custody": custody,
        "codec": selected["codec"],
        "public_spec": declared,
        "formal_privacy_guarantee": None,
    }
    assert result["codec"] is not selected["codec"]
    assert result["public_spec"] is not declared
    result["codec"]["kind"] = "changed"
    result["public_spec"]["method_id"] = "changed"
    assert selected["codec"]["kind"] == kind
    assert declared["method_id"] == "empirical_controls"


def test_private_fields_heads_and_provenance_are_never_inspected(caplog):
    schema = TableSchema(("category", "value"), ("value",), ("category",))
    provenance = TrainingProvenance(
        {SECRET: "b" * 64}, (SECRET,), (SECRET,), "fit", SECRET
    )
    private = ModelState(
        SECRET, {"records": [{SECRET: SECRET}], "head": HookBomb()}, provenance, schema
    )
    with caplog.at_level(logging.DEBUG):
        result = model_export.export_model_metadata(
            private, request=request(), public_spec=public_spec()
        )
    assert SECRET not in json.dumps(result)
    assert SECRET not in caplog.text
    assert private.method_id == SECRET
    assert private.payload["records"] == [{SECRET: SECRET}]
    assert private.provenance is provenance


@pytest.mark.parametrize("custody", ["owner_private", "attacker_model"])
@pytest.mark.parametrize("kind", ["empirical", "logistic", "visible_selector"])
def test_payload_export_always_refuses_without_touching_model(custody, kind, caplog):
    expected = (
        "owner_raw_payload_forbidden"
        if custody == "owner_private" and kind == "empirical"
        else "payload_export_unsupported"
    )
    with caplog.at_level(logging.DEBUG):
        assert_safe_error(
            lambda: model_export.export_model_metadata(
                HookBomb(),
                request=request(custody=custody, content="model_payload", kind=kind),
                public_spec=public_spec(),
            ),
            code=expected,
        )
    assert SECRET not in caplog.text


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", SECRET),
        ("source_custody", SECRET),
        ("source_custody", "public_release"),
        ("recipient", SECRET),
        ("content", SECRET),
        ("public_spec_approved", False),
        ("public_spec_approved", 1),
        ("public_spec_approved", SECRET),
    ],
)
def test_invalid_request_markers_do_not_echo_values(field, value):
    selected = request()
    selected[field] = value
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=public_spec()
        )
    )


@pytest.mark.parametrize(
    "field",
    ["schema_version", "source_custody", "recipient", "content", "public_spec_approved", "codec"],
)
def test_missing_request_fields_use_safe_diagnostics(field):
    selected = request()
    del selected[field]
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=public_spec()
        )
    )


@pytest.mark.parametrize("location", ["request", "codec", "public_spec"])
def test_unknown_private_field_names_do_not_appear_in_diagnostics(location):
    selected, declared = request(), public_spec()
    target = {"request": selected, "codec": selected["codec"], "public_spec": declared}[location]
    target[SECRET] = HookBomb()
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=declared
        )
    )


@pytest.mark.parametrize(
    "location,field",
    [
        ("codec", "id"), ("codec", "version"), ("codec", "kind"),
        ("public_spec", "method_id"), ("public_spec", "method_version"),
        ("public_spec", "public_spec_revision"), ("public_spec", "public_spec_sha256"),
    ],
)
def test_missing_codec_and_spec_fields_do_not_trigger_inference(location, field):
    selected, declared = request(), public_spec()
    target = selected["codec"] if location == "codec" else declared
    del target[field]
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=declared
        )
    )


@pytest.mark.parametrize("field,value", [("id", SECRET), ("version", SECRET), ("kind", SECRET)])
def test_unknown_codec_stops_without_native_fallback(field, value):
    selected = request()
    selected["codec"][field] = value
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=public_spec()
        ),
        code="unsupported_codec",
    )


@pytest.mark.parametrize("location", ["request", "codec", "public_spec"])
def test_dict_subclasses_do_not_invoke_hooks(location):
    selected, declared = request(), public_spec()
    if location == "request":
        selected = DictBomb(selected)
    elif location == "codec":
        selected["codec"] = DictBomb(selected["codec"])
    else:
        declared = DictBomb(declared)
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=declared
        )
    )


@pytest.mark.parametrize(
    "location,field",
    [
        ("request", "schema_version"),
        ("request", "source_custody"),
        ("request", "recipient"),
        ("request", "content"),
        ("codec", "id"),
        ("codec", "version"),
        ("codec", "kind"),
        ("public_spec", "method_id"),
        ("public_spec", "method_version"),
        ("public_spec", "public_spec_revision"),
        ("public_spec", "public_spec_sha256"),
    ],
)
def test_string_subclasses_rejected_without_hash_equality_or_repr(location, field):
    selected, declared = request(), public_spec()
    target = {"request": selected, "codec": selected["codec"], "public_spec": declared}[location]
    target[field] = StringBomb(SECRET)
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=declared
        )
    )


@pytest.mark.parametrize("location", ["request", "codec", "public_spec"])
def test_non_string_unknown_keys_are_not_rendered(location):
    selected, declared = request(), public_spec()
    target = {"request": selected, "codec": selected["codec"], "public_spec": declared}[location]
    target[17] = SECRET
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=selected, public_spec=declared
        )
    )


@pytest.mark.parametrize(
    "field", ["method_id", "method_version", "public_spec_revision", "public_spec_sha256"]
)
@pytest.mark.parametrize("value", [None, 1, True, ""])
def test_public_spec_requires_exact_nonempty_string_fields(field, value):
    declared = public_spec()
    declared[field] = value
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=request(), public_spec=declared
        )
    )


@pytest.mark.parametrize("value", ["A" * 64, "a" * 63, "a" * 65, "z" * 64, SECRET])
def test_public_spec_hash_format_rejects_without_echo(value):
    declared = public_spec()
    declared["public_spec_sha256"] = value
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            HookBomb(), request=request(), public_spec=declared
        )
    )


def test_approved_public_spec_is_an_explicit_declaration_not_secret_detection():
    declared = public_spec()
    declared["method_id"] = SECRET
    result = model_export.export_model_metadata(HookBomb(), request=request(), public_spec=declared)
    assert result["public_spec"]["method_id"] == SECRET
    assert result["status"] == "declared_unverified"


def test_allowed_public_release_may_legitimately_contain_same_value():
    schema = TableSchema(("category", "value"), ("value",), ("category",))
    frame = pd.DataFrame({"category": [SECRET], "value": [1.0]})
    before = frame.copy(deep=True)
    assert model_export.validate_public_release(
        frame, schema, allowed_columns=("category", "value")
    ) is None
    pd.testing.assert_frame_equal(frame, before)


@pytest.mark.parametrize(
    "case",
    [
        "extra_column", "forbidden_schema", "invalid_value", "wrong_frame",
        "wrong_schema", "wrong_allowlist",
    ],
)
def test_release_errors_hide_forbidden_columns_and_values(case):
    schema = TableSchema(("category", "value"), ("value",), ("category",))
    frame = pd.DataFrame({"category": ["a"], "value": [1.0]})
    allowed = ("category", "value")
    if case == "extra_column":
        frame[SECRET] = SECRET
    elif case == "forbidden_schema":
        schema = TableSchema((SECRET, "value"), ("value",), (SECRET,))
        frame = pd.DataFrame({SECRET: [SECRET], "value": [1.0]})
    elif case == "invalid_value":
        frame = pd.DataFrame({"category": ["a"], "value": [SECRET]})
    elif case == "wrong_frame":
        frame = HookBomb()
    elif case == "wrong_schema":
        schema = HookBomb()
    else:
        allowed = HookBomb()
    assert_safe_error(
        lambda: model_export.validate_public_release(frame, schema, allowed_columns=allowed)
    )


@pytest.mark.parametrize("mechanism", ["bootstrap", "marginals", "copula", "rounded_bootstrap"])
def test_actual_empirical_owner_storage_roundtrip_and_same_seed_sample(mechanism, tmp_path):
    schema = TableSchema(("category", "value"), ("value",), ("category",))
    member = pd.DataFrame({"category": [SECRET, "a", "b", "a"], "value": [0.0, 1.25, 2.5, 4.0]})
    params = {
        "mechanism": mechanism,
        "rounding": {"value": 0.5} if mechanism == "rounded_bootstrap" else {},
    }
    state = fit_empirical(member, schema, 7, params)
    before = copy.deepcopy(state)
    baseline = sample_empirical(state, 12, 11)
    path = tmp_path / "owner-model.json"
    path.write_bytes(encode_model(state, kind="empirical"))
    owner_bytes = path.read_bytes()
    owner_hash = hashlib.sha256(owner_bytes).hexdigest()
    assert SECRET in owner_bytes.decode()
    result = model_export.export_model_metadata(state, request=request(), public_spec=public_spec())
    assert SECRET not in json.dumps(result)
    assert_safe_error(
        lambda: model_export.export_model_metadata(
            state, request=request(content="model_payload"), public_spec=public_spec()
        ),
        code="owner_raw_payload_forbidden",
    )
    assert state == before
    assert path.read_bytes() == owner_bytes
    restored = decode_model(owner_bytes, expected_kind="empirical", expected_sha256=owner_hash)
    assert restored["records"][0]["category"] == SECRET
    assert restored["formal_privacy_guarantee"] is None
    assert encode_model(restored, kind="empirical") == owner_bytes
    pd.testing.assert_frame_equal(sample_empirical(state, 12, 11), baseline)
    pd.testing.assert_frame_equal(sample_empirical(restored, 12, 11), baseline)
