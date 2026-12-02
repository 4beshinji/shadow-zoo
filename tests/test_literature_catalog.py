"""V01 documentation/game fixtures; no original method execution or approval."""

import ast
import copy
import hashlib
from pathlib import Path

import pytest

from shadow_zoo.literature_catalog import CatalogError, LiteratureCatalog
from shadow_zoo.literature_registry import LiteratureRegistry

PROJECT = Path(__file__).parents[1]


def registry():
    return LiteratureRegistry.from_bytes((PROJECT / "docs/literature_registry.json").read_bytes())


def catalog():
    return LiteratureCatalog(registry())


def available(profile):
    return {key: copy.deepcopy(profile[key]) for key in (
        "game", "visible_inputs", "generator_capabilities", "shadow_label_permissions",
        "target_model_outputs",
    )}


def test_all_required_families_and_profile_axes_are_present():
    view = catalog()
    view.require_families(["domias", "gen_lra", "anonymeter", "tapas", "lira"])
    assert set(view.families()) >= {"domias", "gen_lra", "anonymeter", "tapas", "lira"}
    assert set(view.profiles()) >= {"domias-release-density", "gen-lra-v1-surrogate",
        "gen-lra-v2-surrogate", "anonymeter-singling_out", "anonymeter-linkability",
        "anonymeter-attribute_inference", "tapas-no_box", "tapas-black_box",
        "tapas-uncertain_box", "tapas-white_box", "lira-online", "lira-offline"}
    for profile in view.profiles().values():
        assert profile["visible_inputs"] and profile["background_visibility"]
        assert type(profile["generator_capabilities"]) is list
        assert type(profile["shadow_label_permissions"]) is list
        assert profile["output_target"] and profile["game"]


@pytest.mark.parametrize("profile_id", ["domias-release-density", "gen-lra-v1-surrogate",
    "gen-lra-v2-surrogate", "anonymeter-singling_out", "anonymeter-linkability",
    "anonymeter-attribute_inference", "tapas-no_box", "tapas-black_box",
    "tapas-uncertain_box", "tapas-white_box", "lira-online", "lira-offline"])
def test_every_declared_profile_is_metadata_only_even_matching_permissions(profile_id):
    view = catalog()
    result = view.assess(profile_id, available(view.profiles()[profile_id]))
    assert result["status"] == "permissions_match_metadata_only"
    assert result["reasons"] == []
    assert not result["method_connection_approved"] and not result["performance_supported"]
    assert not result["pipeline_reproduction_claimed"]
    assert not result["original_implementation_conformance_established"]
    assert all(not s["primary_verified"] for s in result["source_statuses"].values())


@pytest.mark.parametrize("profile_id", ["lira-online", "lira-offline"])
def test_lira_without_classifier_outputs_is_incomparable(profile_id):
    value = available(catalog().profiles()[profile_id])
    value.update(game="release_mia", visible_inputs=["synthetic_release", "query_record"],
                 target_model_outputs=False)
    result = catalog().assess(profile_id, value)
    assert result["status"] == "incomparable"
    assert "game_mismatch" in result["reasons"]
    assert "target_model_outputs_required" in result["reasons"]
    assert not result["pipeline_reproduction_claimed"]


def test_domias_kde_adaptation_never_becomes_full_pipeline_reproduction():
    view = catalog()
    result = view.assess(
        "domias-release-density", available(view.profiles()["domias-release-density"]),
        requested_claim="paper_pipeline_reproduction",
    )
    assert result["comparison_classification"] == "estimator_adaptation"
    assert result["status"] == "incomparable"
    assert result["reasons"] == ["comparison_scope_mismatch", "external_source_comparison_required"]
    assert not result["pipeline_reproduction_claimed"]


def test_tapas_no_box_and_black_box_permissions_are_distinct():
    view = catalog()
    value = available(view.profiles()["tapas-no_box"])
    assert view.assess("tapas-no_box", value)["status"] == "permissions_match_metadata_only"
    result = view.assess("tapas-black_box", value)
    assert result["status"] == "incomparable"
    assert "missing_generator_capabilities" in result["reasons"]
    assert "missing_shadow_label_permissions" in result["reasons"]
    assert "generator_parameters" not in view.profiles()["tapas-black_box"]["visible_inputs"]
    assert "trained_generator_parameters" in view.profiles()["tapas-white_box"]["visible_inputs"]


@pytest.mark.parametrize("identity", ["anonymeter-singling_out", "anonymeter-linkability",
                                    "anonymeter-attribute_inference"])
def test_anonymeter_risks_are_not_reassigned_to_membership_game(identity):
    view = catalog()
    value = available(view.profiles()[identity])
    value["game"] = "release_mia"
    assert view.assess(identity, value)["reasons"] == ["game_mismatch"]


def test_web_views_are_not_original_artifact_hashes_or_fixed_code_commits():
    value = registry()
    cards = value.document["cards"]
    for identity, card in cards.items():
        assert card["content_sha256"] is None and card["retrieved_at"] is None
        assert card["acquisition_status"] == "not_acquired"
        assert card["unknown_reasons"]["content_sha256"] and card["next_condition"]
        assert not value.status(identity)["primary_verified"]
    main = cards["domias-code-main-view"]
    pin = cards["domias-code-requested-pin"]
    assert main["revision_status"] == "mutable" and main["commit"] is None
    assert pin["commit"] is None and pin["content_sha256"] is None
    assert pin["annotations"]["desired_commit"] == "9527dab320f9d41372e1f67e0d5c2b80becfdd61"
    assert cards["gen-lra-paper-v2"]["supersedes"] == ["gen-lra-paper-v1"]
    assert cards["anonymeter-paper-unversioned-history"]["revision"] is None
    assert cards["anonymeter-paper-v1"]["supersedes"] == ["anonymeter-paper-unversioned-history"]


def test_existing_u07_immutable_history_is_the_only_source_authority():
    old = registry()
    view = LiteratureCatalog(old)
    assert view.registry_digest == old.digest
    view.entries()["domias-paper-pmlr206"]["family_id"] = "changed"
    view.profiles()["lira-online"]["game"] = "release_mia"
    assert view.families() == catalog().families()
    assert view.profiles()["lira-online"]["game"] == "model_mia"
    with pytest.raises(CatalogError, match="typed U07 registry"):
        LiteratureCatalog(old.document)


def test_catalog_can_add_future_family_without_replacing_any_old_card():
    old = registry()
    document = old.document
    future = copy.deepcopy(document["cards"]["domias-paper-pmlr206"])
    future.update(card_id="synthetic-future-card", work_id="synthetic-future-work", title="Fixture")
    annotation = future["annotations"]["literature_catalog"]
    annotation.update(family_id="synthetic_future", implementation_card_ids=[], catalog_ids=[],
                      reviewed_symbols=[], profiles=[])
    document["cards"][future["card_id"]] = future
    following = LiteratureRegistry(document, previous=old)
    view = LiteratureCatalog(following)
    assert set(view.families()) == set(catalog().families()) | {"synthetic_future"}
    assert following.card("domias-paper-pmlr206") == old.card("domias-paper-pmlr206")


def test_local_symbol_hashes_are_exact_and_are_not_primary_source_hashes():
    root = PROJECT / "src/shadow_zoo"
    for annotation in catalog().entries().values():
        for source in annotation["reviewed_symbols"]:
            payload = (root / source["path"]).read_bytes()
            assert hashlib.sha256(payload).hexdigest() == source["sha256"]
            symbols = {n.name for n in ast.walk(ast.parse(payload))
                       if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
            assert set(source["symbols"]) <= symbols
    assert all(c["content_sha256"] is None for c in registry().document["cards"].values())


@pytest.mark.parametrize("mutation", [
    lambda p: p.update(extra=True), lambda p: p.update(target_model_outputs=False),
    lambda p: p.update(source_card_ids=["missing-card"]), lambda p: p.update(visible_inputs=[]),
])
def test_inconsistent_model_or_source_profile_is_rejected(mutation):
    value = registry().document
    profile = value["cards"]["lira-paper-v2"]["annotations"]["literature_catalog"]["profiles"][0]
    mutation(profile)
    with pytest.raises(CatalogError):
        LiteratureCatalog(LiteratureRegistry(value))


@pytest.mark.parametrize(
    "fault", ["duplicate_profile", "fake_approval", "missing_code", "bad_hash"],
)
def test_invalid_catalog_annotation_is_rejected(fault):
    value = registry().document
    annotation = value["cards"]["domias-paper-pmlr206"]["annotations"]["literature_catalog"]
    if fault == "duplicate_profile":
        annotation["profiles"].append(copy.deepcopy(annotation["profiles"][0]))
    elif fault == "fake_approval":
        annotation["evidence_status"] = "method_approved"
    elif fault == "missing_code":
        annotation["implementation_card_ids"] = ["missing"]
    else:
        annotation["reviewed_symbols"][0]["sha256"] = "g" * 64
    with pytest.raises(CatalogError):
        LiteratureCatalog(LiteratureRegistry(value))


def test_missing_profile_family_and_wrong_permission_types_rejected():
    view = catalog()
    with pytest.raises(CatalogError):
        view.require_families(["unregistered"])
    with pytest.raises(CatalogError):
        view.assess("missing", {})
    value = available(view.profiles()["lira-online"])
    value["target_model_outputs"] = 1
    with pytest.raises(CatalogError):
        view.assess("lira-online", value)
