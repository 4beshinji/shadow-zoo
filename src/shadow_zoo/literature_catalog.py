"""Read-only game/catalog views over the sole U07 source-card/history reader.

This project-original documentation validator neither fits methods nor verifies
literature bytes. Permission declarations and original-method audits stay separate.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re

from .literature_registry import LiteratureRegistry

VERSION = "shadow-zoo-literature-catalog-v1"
PROFILE_FIELDS = {"profile_id", "game", "visible_inputs", "background_visibility",
                  "generator_capabilities", "shadow_label_permissions", "target_model_outputs",
                  "output_target", "source_card_ids", "note"}
ANNOTATION_FIELDS = {"schema_version", "family_id", "catalog_ids", "comparison_classification",
                     "reviewed_symbols", "profiles", "implementation_card_ids", "evidence_status",
                     "viewing_history", "next_condition", "limitations"}


class CatalogError(ValueError):
    """A declarative catalog/game view is inconsistent."""


def _require(condition: bool, field: str) -> None:
    if not condition:
        raise CatalogError("Invalid literature catalog: " + field)


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip()) and "\x00" not in value


def _texts(value: object, *, nonempty: bool = True) -> bool:
    return (type(value) is list and (bool(value) or not nonempty)
            and all(_text(x) for x in value) and len(set(value)) == len(value))


def _fields(value: object, fields: set[str], label: str) -> None:
    _require(type(value) is dict and set(value) == fields, label)


def _profile(value: dict, cards: dict) -> None:
    _fields(value, PROFILE_FIELDS, "profile fields")
    for field in ("profile_id", "game", "background_visibility", "output_target", "note"):
        _require(_text(value[field]), field)
    for field in ("visible_inputs", "generator_capabilities", "shadow_label_permissions"):
        _require(_texts(value[field], nonempty=field == "visible_inputs"), field)
    _require(type(value["target_model_outputs"]) is bool, "target_model_outputs")
    if value["game"] == "model_mia":
        _require(value["target_model_outputs"], "model_mia requires target model outputs")
    _require(_texts(value["source_card_ids"]), "source_card_ids")
    _require(all(x in cards for x in value["source_card_ids"]), "missing profile source card")


class LiteratureCatalog:
    """Validate only catalog annotations; delegate every source card to U07.

    Families and profile IDs are extensible. No source-card parser, history
    writer, URL fetcher, file verifier or trained-method dispatcher is added.
    """

    def __init__(self, registry: LiteratureRegistry):
        _require(type(registry) is LiteratureRegistry, "typed U07 registry required")
        self._registry = registry
        cards = registry.document["cards"]
        self._profiles, self._entries = {}, {}
        for identity, card in cards.items():
            value = card["annotations"].get("literature_catalog")
            if value is None:
                continue
            _fields(value, ANNOTATION_FIELDS, "catalog annotation fields")
            _require(value["schema_version"] == VERSION, "catalog version")
            for field in ("family_id", "next_condition"):
                _require(_text(value[field]), field)
            _require(_texts(value["catalog_ids"], nonempty=False), "catalog_ids")
            _require(value["comparison_classification"] in (
                "paper_pipeline_reproduction", "estimator_adaptation", "project_original", "unknown"
            ), "comparison classification")
            _require(value["evidence_status"] == "catalog_record_only", "evidence_status")
            _require(_texts(value["limitations"]), "limitations")
            implementations = value["implementation_card_ids"]
            _require(_texts(implementations, nonempty=False), "implementation_card_ids")
            _require(all(x in cards and cards[x]["source_type"] == "original_implementation"
                         for x in implementations), "implementation card type/identity")
            _require(type(value["reviewed_symbols"]) is list, "reviewed_symbols")
            for source in value["reviewed_symbols"]:
                _fields(source, {"path", "sha256", "symbols"}, "reviewed symbol")
                _require(_text(source["path"]), "symbol path")
                _require(type(source["sha256"]) is str
                         and re.fullmatch(r"[0-9a-f]{64}", source["sha256"]) is not None,
                         "symbol source hash")
                _require(_texts(source["symbols"]), "source symbols")
            _require(type(value["viewing_history"]) is list, "viewing_history")
            for item in value["viewing_history"]:
                _fields(item, {"viewed_on", "source_url", "status", "evidence_ref"}, "view history")
                _require(all(_text(x) for x in item.values()), "view history values")
                _require(
                    item["status"] in ("web_view_only", "historical_view_only", "fetch_failed"),
                    "view history status",
                )
            _require(type(value["profiles"]) is list, "profiles")
            for profile in value["profiles"]:
                _profile(profile, cards)
                _require(identity in profile["source_card_ids"], "profile owner source missing")
                identifier = profile["profile_id"]
                _require(identifier not in self._profiles, "duplicate profile_id")
                self._profiles[identifier] = (identity, copy.deepcopy(profile))
            self._entries[identity] = copy.deepcopy(value)

    @property
    def registry_digest(self) -> str:
        return self._registry.digest

    def families(self) -> tuple[str, ...]:
        return tuple(sorted({x["family_id"] for x in self._entries.values()}))

    def require_families(self, identifiers: list[str]) -> None:
        """An explicit document-coverage check, not a catalog retention limit."""
        _require(_texts(identifiers), "required families")
        _require(set(identifiers) <= set(self.families()), "missing required family")

    def entries(self) -> dict:
        return copy.deepcopy(self._entries)

    def profiles(self) -> dict:
        return {key: copy.deepcopy(value[1]) for key, value in self._profiles.items()}

    def assess(
        self, profile_id: str, available: dict, *, requested_claim: str | None = None,
    ) -> dict:
        """Report permission mismatch/pending evidence without approving execution."""
        _require(_text(profile_id) and profile_id in self._profiles, "unknown profile")
        _fields(available, {"game", "visible_inputs", "generator_capabilities",
                            "shadow_label_permissions", "target_model_outputs"}, "available fields")
        _require(_text(available["game"]), "available game")
        for field in ("visible_inputs", "generator_capabilities", "shadow_label_permissions"):
            _require(_texts(available[field], nonempty=False), "available " + field)
        _require(type(available["target_model_outputs"]) is bool, "available model outputs")
        _require(requested_claim is None or requested_claim in (
            "paper_pipeline_reproduction", "estimator_adaptation", "project_original"
        ), "requested claim")
        card_id, profile = self._profiles[profile_id]
        annotation = self._entries[card_id]
        reasons = []
        if profile["game"] != available["game"]:
            reasons.append("game_mismatch")
        for field in ("visible_inputs", "generator_capabilities", "shadow_label_permissions"):
            if not set(profile[field]) <= set(available[field]):
                reasons.append("missing_" + field)
        if profile["target_model_outputs"] and not available["target_model_outputs"]:
            reasons.append("target_model_outputs_required")
        if (requested_claim is not None
                and requested_claim != annotation["comparison_classification"]):
            reasons.append("comparison_scope_mismatch")
        if requested_claim == "paper_pipeline_reproduction":
            reasons.append("external_source_comparison_required")
        source_ids = list(dict.fromkeys(
            profile["source_card_ids"] + annotation["implementation_card_ids"]
        ))
        return {"profile_id": profile_id, "registry_sha256": self.registry_digest,
                "profile_sha256": hashlib.sha256(
                    json.dumps(profile, sort_keys=True).encode()
                ).hexdigest(),
                "status": "incomparable" if reasons else "permissions_match_metadata_only",
                "reasons": reasons, "profile": copy.deepcopy(profile),
                "comparison_classification": annotation["comparison_classification"],
                "source_statuses": {key: self._registry.status(key) for key in source_ids},
                "next_condition": annotation["next_condition"],
                "original_implementation_conformance_established": False,
                "pipeline_reproduction_claimed": False, "method_connection_approved": False,
                "performance_supported": False}
