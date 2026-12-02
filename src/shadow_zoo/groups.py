"""Declared entity groups, whole-group allocation and equal-group evaluation."""

from __future__ import annotations

import copy
import hashlib
import json
import unicodedata
from dataclasses import dataclass

import numpy as np

from .contracts import DatasetBundle, HierarchicalDatasetBundle


def validate_groups(bundle: DatasetBundle, grouped: bool) -> None:
    if isinstance(bundle, HierarchicalDatasetBundle):
        raise ValueError("Hierarchical datasets require an explicit v2 group task")
    if not grouped:
        if bundle.group_ids is not None or bundle.group_unit is not None:
            raise ValueError(
                "Group-aware datasets require a group task; row split is not permitted"
            )
        return
    if (
        not isinstance(bundle.group_unit, str) or not bundle.group_unit
        or not isinstance(bundle.group_ids, dict)
        or set(bundle.group_ids) != set(bundle.partitions)
        or not isinstance(bundle.custody.get("group_identity_scope"), str)
        or not bundle.custody["group_identity_scope"]
    ):
        raise ValueError("Group task requires declared group IDs, unit and identity scope")
    if "identity_v2" in bundle.custody:
        custody = bundle.custody["identity_v2"]
        if not isinstance(custody, dict):
            raise ValueError("Invalid v2 identity custody")
        policy = IdentityPolicyV2(custody.get("policy"))
        if bundle.custody["group_identity_scope"] != policy.as_dict()["scope_id"]:
            raise IdentityV2Error("invalid_custody", "outer identity scope differs from policy")
        if bundle.custody.get("physical_people_identity_verified") is not False:
            raise IdentityV2Error(
                "invalid_custody", "v2 labels do not establish physical authenticity"
            )
        verify_identity_custody_v2(
            {p: {"group": ids} for p, ids in bundle.group_ids.items()},
            custody, policy,
            source_sha256=identity_source_hash_v2(bundle, custody.get("raw_ids")),
        )
    seen = set()
    for split, frame in bundle.partitions.items():
        ids = bundle.group_ids[split]
        if len(ids) != len(frame) or any(not isinstance(g, str) or not g for g in ids):
            raise ValueError("Group IDs must align with source rows")
        current = set(ids)
        if seen & current:
            raise ValueError("Group identity crosses source partitions")
        seen.update(current)


def positions(ids: list[str]) -> dict[str, list[int]]:
    result = {}
    for index, group in enumerate(ids):
        result.setdefault(group, []).append(index)
    return result


def membership_inputs(plan: dict, truth: dict, values: object) -> tuple:
    values, labels, rare = np.asarray(values), np.asarray(truth["labels"]), np.asarray(
        truth["rare"], bool
    )
    if "group" not in plan["config"]:
        return values, labels, rare
    if not (len(values) == len(labels) == len(rare) == len(truth["query_groups"])):
        raise ValueError("Group truth/score alignment differs")
    policy = plan["config"]["group"]
    aggregate = np.mean if policy["aggregation"] == "mean" else np.max
    rare_rule = np.any if policy["rare_aggregation"] == "any" else np.all
    scores, group_labels, group_rare = [], [], []
    for indices in positions(truth["query_groups"]).values():
        if len(set(labels[indices])) != 1:
            raise ValueError("A query group has mixed membership truth")
        scores.append(aggregate(values[indices]))
        group_labels.append(labels[indices[0]])
        group_rare.append(rare_rule(rare[indices]))
    return np.asarray(scores), np.asarray(group_labels), np.asarray(group_rare, bool)


def attribute_metrics(
    values: np.ndarray, target: np.ndarray, ids: list[str], numeric: bool
) -> dict:
    if values.shape != target.shape or len(values) != len(ids):
        raise ValueError("Attribute group alignment differs")
    indices = positions(ids)
    result = {"support": len(indices), "record_support": len(values)}
    if numeric:
        errors = values.astype(float) - target.astype(float)
        result.update(
            mae=float(np.mean([np.abs(errors[i]).mean() for i in indices.values()]))
            if indices else None,
            rmse=float(np.sqrt(np.mean([np.square(errors[i]).mean() for i in indices.values()])))
            if indices else None,
        )
    else:
        accuracy = (
            float(np.mean([(values[i] == target[i]).mean() for i in indices.values()]))
            if indices else None
        )
        result.update(
            correct_records=int(np.count_nonzero(values == target)),
            accuracy=accuracy if indices else None,
            error=1 - accuracy if indices else None,
        )
    return result


def rare_mask(ids: list[str], rare: np.ndarray, rule: str) -> np.ndarray:
    result = rare.copy()
    aggregate = np.any if rule == "any" else np.all
    for indices in positions(ids).values():
        result[indices] = aggregate(rare[indices])
    return result


IDENTITY_VERSION = "shadow-zoo-identity-policy-v2"
_IDENTITY_TRANSFORMS = {"strip", "casefold", "NFC", "NFD", "NFKC", "NFKD"}


class IdentityV2Error(ValueError):
    """Typed failure with private collision diagnostics; never publish raw IDs."""

    def __init__(self, code: str, message: str, collisions: list | None = None):
        self.code = code
        self.collisions = copy.deepcopy(collisions or [])
        super().__init__(f"{code}: {message}")


def _identity_hash(value: object) -> str:
    from .artifacts import fingerprint

    return fingerprint(value)


@dataclass(frozen=True, init=False)
class IdentityPolicyV2:
    """Explicit ordered transformations of owner-declared IDs, not entity proof."""

    _encoded: bytes

    def __init__(self, value: dict):
        fields = {"schema_version", "namespace", "scope_id", "transforms"}
        if not isinstance(value, dict) or set(value) != fields:
            raise IdentityV2Error("invalid_policy", "identity policy fields differ")
        if value["schema_version"] != IDENTITY_VERSION:
            raise IdentityV2Error("invalid_policy", "identity policy version differs")
        for field in ("namespace", "scope_id"):
            if not isinstance(value[field], str) or not value[field].strip():
                raise IdentityV2Error("invalid_policy", f"{field} must be nonblank")
        transforms = value["transforms"]
        if (
            not isinstance(transforms, list)
            or any(
                not isinstance(t, str) or t not in _IDENTITY_TRANSFORMS
                for t in transforms
            )
            or len(set(transforms)) != len(transforms)
            or sum(t in {"NFC", "NFD", "NFKC", "NFKD"} for t in transforms) > 1
        ):
            raise IdentityV2Error(
                "invalid_policy", "unsupported/repeated transformations"
            )
        object.__setattr__(self, "_encoded", json.dumps(value, sort_keys=True).encode())

    def as_dict(self) -> dict:
        return json.loads(self._encoded)

    @property
    def sha256(self) -> str:
        return _identity_hash(self.as_dict())

    def canonical(self, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise IdentityV2Error("invalid_identity", "ID must be a nonblank string")
        result = value
        for transform in self.as_dict()["transforms"]:
            if transform == "strip":
                result = result.strip()
            elif transform == "casefold":
                result = result.casefold()
            else:
                result = unicodedata.normalize(transform, result)
        if not result.strip():
            raise IdentityV2Error("invalid_identity", "canonical ID must be nonblank")
        return result


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise IdentityV2Error("invalid_crosswalk", "duplicate JSON object key")
        result[key] = value
    return result


def canonicalize_identity_maps_v2(
    raw_maps: dict,
    policy: IdentityPolicyV2,
    *,
    crosswalk: bytes | None = None,
    source_sha256: str | None = None,
) -> tuple[dict, dict]:
    """Transform partition/level maps, retaining exact raw bytes and approval hash.

    Collision approval is an actual JSON byte artifact tied to this complete raw
    roster and policy. Approval authorizes merging declared labels only; issuer
    identity and real-world entity identity remain unverified.
    """
    if (
        not isinstance(policy, IdentityPolicyV2)
        or not isinstance(raw_maps, dict)
        or not raw_maps
    ):
        raise IdentityV2Error(
            "invalid_identity", "policy and nonempty raw maps required"
        )
    canonical, aliases = {}, {}
    for partition, levels in raw_maps.items():
        if (
            not isinstance(partition, str)
            or not partition.strip()
            or not isinstance(levels, dict)
            or not levels
        ):
            raise IdentityV2Error("invalid_identity", "partition/level maps differ")
        canonical[partition] = {}
        for level, values in levels.items():
            if (
                not isinstance(level, str)
                or not level.strip()
                or not isinstance(values, (list, tuple))
            ):
                raise IdentityV2Error("invalid_identity", "level/ID list differs")
            canonical[partition][level] = [policy.canonical(v) for v in values]
            for raw, transformed in zip(
                values, canonical[partition][level], strict=True
            ):
                aliases.setdefault((level, transformed), set()).add(raw)
    raw = {
        p: {level: list(v) for level, v in levels.items()}
        for p, levels in raw_maps.items()
    }
    if source_sha256 is None:
        source_sha256 = _identity_hash(raw)
    if (
        not isinstance(source_sha256, str)
        or len(source_sha256) != 64
        or any(c not in "0123456789abcdef" for c in source_sha256)
    ):
        raise IdentityV2Error(
            "invalid_identity", "source_sha256 must be lowercase SHA-256"
        )
    collisions = [
        {"level": level, "canonical": target, "raw_ids": sorted(values)}
        for (level, target), values in sorted(aliases.items())
        if len(values) > 1
    ]
    crosswalk_sha = None
    if crosswalk is not None:
        if not isinstance(crosswalk, bytes):
            raise IdentityV2Error(
                "invalid_crosswalk", "crosswalk must be actual JSON bytes"
            )
        try:
            approval = json.loads(
                crosswalk.decode("utf-8"), object_pairs_hook=_unique_object
            )
        except (ValueError, UnicodeDecodeError) as error:
            raise IdentityV2Error(
                "invalid_crosswalk", "invalid crosswalk JSON bytes"
            ) from error
        fields = {
            "schema_version",
            "raw_sha256",
            "source_sha256",
            "policy_sha256",
            "namespace",
            "scope_id",
            "approved_collisions",
            "approver",
            "reason",
        }
        if not isinstance(approval, dict) or set(approval) != fields:
            raise IdentityV2Error(
                "invalid_crosswalk", "crosswalk fields differ", collisions
            )
        expected = {
            "schema_version": "shadow-zoo-identity-crosswalk-v2",
            "raw_sha256": _identity_hash(raw),
            "source_sha256": source_sha256,
            "policy_sha256": policy.sha256,
            "namespace": policy.as_dict()["namespace"],
            "scope_id": policy.as_dict()["scope_id"],
            "approved_collisions": collisions,
        }
        if any(approval.get(k) != v for k, v in expected.items()) or any(
            not isinstance(approval[k], str) or not approval[k].strip()
            for k in ("approver", "reason")
        ):
            raise IdentityV2Error(
                "invalid_crosswalk",
                "approval does not bind this roster/policy/collision set",
                collisions,
            )
        crosswalk_sha = hashlib.sha256(crosswalk).hexdigest()
    elif collisions:
        raise IdentityV2Error(
            "unapproved_collision",
            "explicit source-bound approval required",
            collisions,
        )
    custody = {
        "schema_version": "shadow-zoo-identity-custody-v2",
        "policy": policy.as_dict(),
        "policy_sha256": policy.sha256,
        "raw_ids": raw,
        "raw_sha256": _identity_hash(raw),
        "source_sha256": source_sha256,
        "canonical_sha256": _identity_hash(canonical),
        "crosswalk_sha256": crosswalk_sha,
        "crosswalk_bytes": crosswalk.decode("utf-8") if crosswalk is not None else None,
        "collisions": collisions,
        "collision_count": len(collisions),
        "unicode_database_version": unicodedata.unidata_version,
        "independence_scope": "declared_labels_within_namespace_and_scope_only",
        "physical_people_identity_verified": False,
    }
    return canonical, custody


def verify_identity_custody_v2(
    canonical: dict,
    custody: dict,
    policy: IdentityPolicyV2,
    *,
    source_sha256: str | None = None,
) -> None:
    """Recompute private raw/canonical/crosswalk bindings before canonical reuse."""
    if not isinstance(custody, dict) or not isinstance(custody.get("raw_ids"), dict):
        raise IdentityV2Error("invalid_custody", "raw identity custody required")
    raw_crosswalk = custody.get("crosswalk_bytes")
    if raw_crosswalk is not None and not isinstance(raw_crosswalk, str):
        raise IdentityV2Error("invalid_custody", "crosswalk byte encoding differs")
    expected, receipt = canonicalize_identity_maps_v2(
        custody["raw_ids"],
        policy,
        crosswalk=raw_crosswalk.encode("utf-8") if raw_crosswalk is not None else None,
        source_sha256=source_sha256,
    )
    if canonical != expected or custody != receipt:
        raise IdentityV2Error(
            "invalid_custody", "canonical/raw/crosswalk custody binding differs"
        )


def canonicalize_group_bundle_v2(
    bundle: DatasetBundle, policy: IdentityPolicyV2, *, crosswalk: bytes | None = None
) -> DatasetBundle:
    """Copy a custom flat bundle into explicit v2 identity semantics; never mutate v1."""
    if isinstance(bundle, HierarchicalDatasetBundle) or not isinstance(
        bundle.group_ids, dict
    ):
        raise IdentityV2Error("invalid_identity", "flat declared-group bundle required")
    if bundle.custody.get("group_identity_scope") != policy.as_dict()["scope_id"]:
        raise IdentityV2Error("invalid_identity", "identity scope differs")
    raw = {p: {"group": ids} for p, ids in bundle.group_ids.items()}
    canonical, custody = canonicalize_identity_maps_v2(
        raw,
        policy,
        crosswalk=crosswalk,
        source_sha256=identity_source_hash_v2(bundle, raw),
    )
    result = copy.deepcopy(bundle)
    result.group_ids = {p: levels["group"] for p, levels in canonical.items()}
    result.custody["identity_v2"] = custody
    result.custody["physical_people_identity_verified"] = False
    # Existing flat semantics require group nonintersection across source partitions.
    validate_groups(result, True)
    return result


def identity_source_hash_v2(
    bundle: DatasetBundle | HierarchicalDatasetBundle,
    raw_maps: dict,
    *,
    context: dict | None = None,
) -> str:
    """Bind approval to actual retained tables, raw identities and loaded source bytes.

    Custom inputs declare their origin; hashing their table does not verify an
    external issuer. CSV loaded_source_hashes originate from the existing loader.
    """
    if not isinstance(raw_maps, dict):
        raise IdentityV2Error(
            "invalid_custody", "raw roster required for source binding"
        )
    for levels in raw_maps.values():
        if not isinstance(levels, dict):
            raise IdentityV2Error("invalid_identity", "raw levels must be a map")
        for values in levels.values():
            if not isinstance(values, (list, tuple)) or any(
                not isinstance(value, str) or not value.strip() for value in values
            ):
                raise IdentityV2Error(
                    "invalid_identity", "ID must be a nonblank string"
                )
    sources = bundle.source_ids
    if isinstance(bundle, HierarchicalDatasetBundle):
        if any(not isinstance(v, dict) or "record" not in v for v in raw_maps.values()):
            raise IdentityV2Error("invalid_custody", "raw record roster required")
        sources = {p: v["record"] for p, v in raw_maps.items()}
    return _identity_hash(
        {
            "schema_version": "shadow-zoo-identity-source-binding-v2",
            "context": context,
            "flat_group_unit": bundle.group_unit if isinstance(bundle, DatasetBundle) else None,
            "flat_group_identity_scope": (
                bundle.custody.get("group_identity_scope")
                if isinstance(bundle, DatasetBundle) else None
            ),
            "schema": bundle.schema.as_dict(),
            "source_ids": sources,
            "raw_identity_maps": raw_maps,
            "tables": {
                p: table.to_dict("records") for p, table in bundle.partitions.items()
            },
            "loaded_source_hashes": bundle.custody.get("loaded_source_hashes", {}),
        }
    )


def describe_membership_support_v2(
    metrics: dict, *, identity: dict, record_count: int | None,
    query_ids: list[str] | None, query_scope: str, source_ref: dict | None,
) -> dict:
    """Describe group-score role counts separately from constituent row counts."""
    from .metric_support import describe_membership_leaf

    return describe_membership_leaf(
        metrics, identity=identity, unit="group", record_count=record_count,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
    )


def describe_attribute_support_v2(
    metrics: dict, *, identity: dict, numeric: bool, query_ids: list[str] | None,
    query_scope: str, source_ref: dict | None,
) -> dict:
    """Annotate equal-group point results; correct_records remains row metadata."""
    from .metric_support import describe_attribute_leaf

    return describe_attribute_leaf(
        metrics, identity=identity, numeric=numeric, grouped=True,
        query_ids=query_ids, query_scope=query_scope, source_ref=source_ref,
    )
