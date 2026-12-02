"""Independent, audited clinical-profile banks with explicit dataset column roles.

The normal Zoo tabular bank remains schema-general. These mechanisms require the
clinical/survival roles listed by ClinicalColumns; mapping a dataset declares
those assumptions. No competition catalog, kit, artifacts or model files enter.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from shadow_zoo.contextual import GenerationContext, ModelState, VisibleEpisode
from shadow_zoo.contracts import TableSchema
from shadow_zoo.input_contracts import MethodInputContract, check_contracts
from shadow_zoo.method_audit import MethodAudits

from .backends import (
    audited_backends,
    backend_contract,
    merge_backend_contracts,
    require_audit,
    runtime_binding,
)
from .common.tabular import CATEGORICAL, COLUMNS, QI


@dataclass(frozen=True)
class ClinicalColumns:
    """Bijection from the declared clinical roles to actual dataset columns."""

    roles: dict[str, str]

    def __post_init__(self) -> None:
        if (
            set(self.roles) != set(COLUMNS)
            or len(set(self.roles.values())) != len(COLUMNS)
            or any(not isinstance(v, str) or not v for v in self.roles.values())
        ):
            raise ValueError("Declare every clinical role exactly once")

    def check(self, schema: TableSchema) -> None:
        expected = TableSchema(
            tuple(self.roles[c] for c in COLUMNS),
            tuple(self.roles[c] for c in COLUMNS if c not in CATEGORICAL),
            tuple(self.roles[c] for c in COLUMNS if c in CATEGORICAL),
        )
        if schema != expected:
            raise ValueError("Clinical role mapping differs from declared schema")

    def normalize(self, frame: pd.DataFrame) -> pd.DataFrame:
        reverse = {v: k for k, v in self.roles.items()}
        if set(frame) - set(reverse):
            raise ValueError("Undeclared clinical column")
        return frame.rename(columns=reverse).copy(deep=True).reset_index(drop=True)

    def restore(self, frame: pd.DataFrame) -> pd.DataFrame:
        return frame.loc[:, COLUMNS].rename(columns=self.roles)

    def configuration(self, value: dict) -> dict:
        result = copy.deepcopy(value)
        reverse = {v: k for k, v in self.roles.items()}
        for ranges in (result.get("ranges"), result.get("schema", {}).get("ranges")):
            if ranges is not None:
                converted = {reverse[k]: v for k, v in ranges.items()}
                ranges.clear()
                ranges.update(converted)
        if "rare_detector" in result:
            result["rare_detector"]["columns"] = [
                reverse[c] for c in result["rare_detector"]["columns"]
            ]
        return result


def task_contract(schema: TableSchema, track: str, attribute=None) -> dict | None:
    if track == "generator":
        if attribute is not None:
            raise ValueError("Generator contract has no hidden query task")
        return None
    if track == "mia":
        if attribute is not None:
            raise ValueError("MIA contract requires full attributes")
        return {"kind": "full_attributes", "columns": list(schema.columns),
                "output": "one_membership_score_per_query_in_input_order"}
    if track != "aia" or attribute is None:
        raise ValueError("Explicit AIA task required")
    attribute.query_schema(schema)
    return {"kind": "attribute_inference", "target": attribute.target,
            "known_columns": list(attribute.known_columns),
            "output": "one_native_target_value_per_query_in_input_order"}


def clinical_profile(columns: ClinicalColumns, schema: TableSchema, track: str,
                     config: dict | None, owner_schema: dict | None = None) -> dict:
    columns.check(schema)
    config = {} if config is None else config
    owner_schema = {} if owner_schema is None else owner_schema
    if type(config) is not dict or type(owner_schema) is not dict:
        raise ValueError("Explicit clinical configuration objects required")
    from .backend_contracts import canonical_data

    canonical_data(config)
    canonical_data(owner_schema)
    try:
        native = columns.configuration(config)
        columns.configuration(owner_schema)
    except (KeyError, TypeError, AttributeError):
        raise ValueError("Clinical configuration columns differ from declared roles") from None
    if track == "generator":
        if (
            type(native.get("schema")) is not dict
            or type(native["schema"].get("ranges")) is not dict
            or type(native.get("population")) is not dict
            or "age_range" not in native["population"]
        ):
            raise ValueError("Clinical generation requires ranges and population age_range")
        for bounds in [*native["schema"]["ranges"].values(), native["population"]["age_range"]]:
            if (
                type(bounds) is not list or len(bounds) != 2
                or any(type(v) not in (int, float) or not np.isfinite(v) for v in bounds)
                or bounds[0] > bounds[1]
            ):
                raise ValueError("Clinical ranges require finite ordered bounds")
    return {"columns": dict(columns.roles), "config": copy.deepcopy(config),
            "owner_schema": copy.deepcopy(owner_schema)}


def recipe_services(recipe: dict) -> tuple[str, ...]:
    """Conservative reachable services for the explicit native recipe tree."""
    found = set()
    if recipe.get("mechanism") in {"reference_copula", "outcome_copula"}:
        found.update(("activate", "generate_release"))
    for step in recipe.get("steps", []):
        if isinstance(step, dict):
            found.update(recipe_services(step))
    if isinstance(recipe.get("base"), dict):
        found.update(recipe_services(recipe["base"]))
    return tuple(sorted(found))


def request_services(request: dict, track: str) -> tuple[str, ...]:
    if track == "generator" and request["mechanism"] == "recipe":
        return recipe_services(request["parameters"])
    # The baseline dispatch includes native and learned heads with nearest-time
    # components. A conservative branch declaration is not a head approval.
    if track == "aia" and request["mechanism"] == "baseline":
        return ("nearest_time",)
    return ()


def roster_backends(requests: list[dict], track: str) -> dict:
    names = tuple(sorted({name for r in requests for name in request_services(r, track)}))
    return backend_contract(services=names, audited=True)


def request_contract(
    request: dict, track: str, columns: ClinicalColumns, *, schema: TableSchema,
    attribute=None, config: dict | None = None, owner_schema: dict | None = None,
    runtime_closure: dict | None = None,
) -> dict:
    """Explicit v2 setting identity; labels and actual run seeds are excluded."""
    from .backend_contracts import canonical_data
    from .configured import _no_seeds

    if (
        type(request) is not dict or set(request) != {"id", "mechanism", "parameters"}
        or type(request["id"]) is not str or not request["id"]
        or type(request["mechanism"]) is not str or not request["mechanism"]
        or type(request["parameters"]) is not dict
    ):
        raise ValueError("Explicit clinical method request required")
    _no_seeds(request["parameters"])
    task = task_contract(schema, track, attribute)
    profile = clinical_profile(columns, schema, track, config, owner_schema)
    if track == "aia" and (
        attribute.target != columns.roles["time"]
        or attribute.known_columns != tuple(columns.roles[c] for c in QI)
    ):
        raise ValueError("Clinical AIA requires time hidden and exactly the declared QI")
    value = {
        "schema_version": "setting-contract-v2",
        "method": f"clinical.{track}.{request['mechanism']}",
        "version": {"generator": "2", "mia": "3", "aia": "2"}[track],
        "track": track, "parameters": copy.deepcopy(request["parameters"]),
        "schema": schema.as_dict(), "task": task, "clinical_profile": profile,
        "preprocessing_policy": {"kind": "declared_clinical_native_profile",
                                 "policy_source": "shadow_zoo.methods.common.tabular",
                                 "fit_roles": ["background"],
                                 "column_order": list(schema.columns)},
        "backend_requirements": backend_contract(
            services=request_services(request, track), audited=True),
        "seed_policy": {"source": "runner_generation_seed" if track == "generator"
                        else "native_declared_attack_policy", "actual_seed_values": "run_only"},
    }
    active_closure = runtime_binding()
    if active_closure is not None:
        if runtime_closure is not None and runtime_closure != active_closure:
            raise ValueError("Requested runtime closure differs from active verified closure")
        runtime_closure = active_closure
    if runtime_closure is not None:
        value["runtime_closure"] = copy.deepcopy(runtime_closure)
    canonical_data(value)
    return value


def review_key(contract: dict) -> str:
    from shadow_zoo.method_audit import contract_hash

    return "setting:" + contract_hash(contract)


def authorize(
    params: dict, schema: TableSchema, track: str, attribute=None,
) -> tuple[list[dict], ClinicalColumns, dict]:
    params = copy.deepcopy(params)
    allowed = {"methods", "columns", "static_audit", "config", "owner_schema", "runtime_closure"}
    if type(params) is not dict or set(params) - allowed:
        raise ValueError("Unknown clinical method parameter")
    if not {"methods", "columns", "static_audit"} <= set(params):
        raise ValueError("Explicit v2 static audit and clinical profile required")
    if type(params["static_audit"]) is not dict:
        raise ValueError("Explicit v2 static audit required")
    columns = ClinicalColumns(copy.deepcopy(params["columns"]))
    columns.check(schema)
    requests = copy.deepcopy(params["methods"])
    if (
        not isinstance(requests, list) or not requests
        or any(type(r) is not dict or set(r) != {"id", "mechanism", "parameters"} for r in requests)
        or len({r["id"] for r in requests}) != len(requests)
    ):
        raise ValueError("Explicit unique clinical method requests are required")
    contracts = {}
    for request in requests:
        contract = request_contract(
            request, track, columns, schema=schema, attribute=attribute,
            config=params.get("config"), owner_schema=params.get("owner_schema"),
            runtime_closure=params.get("runtime_closure"),
        )
        contracts[review_key(contract)] = contract
    root = Path(__file__).resolve().parents[1]
    backends = merge_backend_contracts([c["backend_requirements"] for c in contracts.values()])
    receipt = require_audit(MethodAudits(params["static_audit"], root), contracts)
    return requests, columns, {**receipt, "backend_requirements": backends}


def profile_contracts(
    requests: list[dict], tables: dict[str, pd.DataFrame], schema: TableSchema
) -> list[dict]:
    contracts = []
    for request in requests:
        mechanism, p = request["mechanism"], request["parameters"]
        minimum, covariance = 1, ()
        if mechanism == "distance":
            minimum = 5
        elif mechanism == "density":
            setting = p["setting"]
            minimum = 10 if setting.endswith("k10") else 1
            if setting == "mia_domias_continuous":
                covariance = ("release", "background")
        elif mechanism in {"local_influence", "subspace_linkage"}:
            minimum = p["neighbors"]
        contracts.append(MethodInputContract(
            request["id"], minimum_rows=(("release", minimum), ("background", 1)),
            covariance_roles=covariance,
            rank_deficiency="existing_isotropic_fallback_for_singular_covariance"
            if covariance else "not_applicable",
        ))
    return check_contracts(contracts, tables, schema)


def prepare_mia_inputs(
    tables: dict[str, pd.DataFrame], schema: TableSchema, params: dict, attribute=None
) -> dict:
    requests, columns, receipt = authorize(params, schema, "mia", attribute)
    return {"contracts": profile_contracts(requests, tables, schema), "static_audit": receipt}


def prepare_generator_inputs(tables, schema, params, attribute=None):
    # Generation receives full owner tables even when the attack hides a target.
    _, _, receipt = authorize(params, schema, "generator")
    return {"static_audit": receipt}


def prepare_aia_inputs(tables, schema, params, attribute=None):
    requests, _, receipt = authorize(params, schema, "aia", attribute)
    return {"contracts": profile_contracts(requests, tables, schema), "static_audit": receipt}


def _generate_profile(requests: list[dict], context: GenerationContext, columns: ClinicalColumns):
    from .composition.generator_dispatch import generate_recipe

    context.validate(method="/".join(r["id"] for r in requests))
    columns.check(context.schema)
    member, background = [columns.normalize(f) for f in (context.member, context.background)]
    config = columns.configuration(context.config)
    results, audits = {}, {}
    for request in requests:
        spec = copy.deepcopy(request["parameters"])
        if request["mechanism"] == "recipe":
            recipe = {**spec, "seed": spec.get("seed", context.seed)}
            frame, detail = generate_recipe(member, background, copy.deepcopy(config), recipe)
        elif request["mechanism"] == "parent_transform":
            from .composition.shadow_generators import generate as shadow_generate

            if context.parent is None or set(context.owner_labels) != {"rare_mask"}:
                raise ValueError("Parent transform needs explicit parent and owner rare labels")
            frame, detail = shadow_generate(
                columns.normalize(context.parent),
                {
                    "member": member,
                    "background": background,
                    "rare_mask": context.owner_labels["rare_mask"],
                    "config": config,
                    "schema": columns.configuration(context.owner_schema),
                },
                spec["method"],
                context.seed,
            )
        else:
            raise ValueError("Unknown clinical generator mechanism")
        results[request["id"]] = columns.restore(frame)
        audits[request["id"]] = detail
    return results, audits


def _predict_profile(
    requests: list[dict],
    episode: VisibleEpisode,
    columns: ClinicalColumns,
    *,
    models: dict[str, ModelState] | None = None,
    auxiliary_releases: dict | None = None,
    metadata: dict | None = None,
):
    from .common.aia_contracts import VisibleAIAEpisode
    from .composition import divergent_registry, research_attacks
    from .composition.aia_baselines import predict_baseline

    episode.validate(method="/".join(r["id"] for r in requests))
    columns.check(episode.schema)
    declarations = profile_contracts(
        requests, {"release": episode.release, "background": episode.background}, episode.schema
    )
    if metadata is not None:
        metadata["input_contracts"] = declarations
    c, b, q = [columns.normalize(f) for f in (episode.release, episode.background, episode.query)]
    aia = episode.attribute is not None
    if aia and (
        episode.attribute.target != columns.roles["time"]
        or episode.attribute.known_columns != tuple(columns.roles[k] for k in QI)
    ):
        raise ValueError("Clinical AIA requires time hidden and exactly the declared QI")
    b.insert(0, "record_id", [f"background-{i}" for i in range(len(b))])
    q.insert(0, "challenge_row_id" if aia else "record_id", episode.query_ids)
    mq = q if not aia else c.assign(record_id=[f"public-{i}" for i in range(len(c))])
    aq = q if aia else c.loc[:, QI].assign(challenge_row_id=[f"public-{i}" for i in range(len(c))])
    visible = VisibleAIAEpisode(c, b, aq)
    output = {}
    cache = {}
    models = models or {}
    for request in requests:
        mechanism, p = request["mechanism"], request["parameters"]
        setting = p.get("setting")
        key = (mechanism, aia, p.get("seed", 0))
        if mechanism == "baseline" and aia:
            state = models.get(setting)
            if state is not None:
                state.validate(setting, episode.schema)
            answer = predict_baseline(setting, visible, None if state is None else state.payload)
        elif mechanism in {
            "distance",
            "traces",
            "residual",
            "density",
            "divergent",
            "research",
            "candidate",
        }:
            if key not in cache:
                if mechanism == "distance":
                    from .mia.distance_matching.panel import predict_panel

                    values = predict_panel(c, b, mq)
                elif mechanism == "traces":
                    from .mia.processing_residual.traces import predict_panel

                    values = predict_panel(c, b, mq)
                elif mechanism == "residual":
                    from .mia.processing_residual.panel import predict_panel

                    values = predict_panel(c, b, mq)
                elif mechanism == "density":
                    from .mia.density_ratio.covariance import density_attacks

                    selected = tuple(
                        r["parameters"]["setting"] for r in requests
                        if r["mechanism"] == "density" and r["parameters"].get("seed", 0) == key[2]
                    )
                    # Multiple output IDs may intentionally bind the same setting.
                    values, detail = density_attacks(
                        c, b, mq, methods=tuple(dict.fromkeys(selected))
                    )
                    if metadata is not None:
                        for r in requests:
                            if (
                                r["mechanism"] == "density"
                                and r["parameters"].get("seed", 0) == key[2]
                            ):
                                metadata.setdefault("methods", {})[r["id"]] = dict(detail)
                elif mechanism == "divergent":
                    values = divergent_registry.divergent_predictions(c, b, mq, aq)[
                        "aia" if aia else "mia"
                    ]
                elif mechanism == "research":
                    values = research_attacks.predict_attacks(c, b, mq, aq, seed=p.get("seed", 0))[
                        "aia" if aia else "mia"
                    ]
                else:
                    from .aia.conditional_window.candidates import predict_aia
                    from .common.observations import query_observations
                    from .mia.density_ratio.candidates import predict_mia

                    obs, donors = query_observations(c, b, q, "aia" if aia else "mia")
                    values = (
                        predict_aia(
                            obs,
                            {
                                "canonical_release": donors["canonical_release"].to_numpy(),
                                **{f"indices__{k}": v for k, v in donors["indices"].items()},
                            },
                        )
                        if aia
                        else predict_mia(obs)
                    )
                cache[key] = values
            answer = cache[key][setting]
        elif mechanism == "local_influence" and not aia:
            from .common.tabular import encode_reference
            from .mia.local_influence.kde import local_influence

            features = tuple(p["features"])
            ref, syn, query = encode_reference(b, [b, c, q], features)
            bandwidth = p.get(
                "bandwidth", (len(ref) * (ref.shape[1] + 2) / 4) ** (-1 / (ref.shape[1] + 4))
            )
            raw = local_influence(ref, syn, query, (p["neighbors"],), bandwidth)[p["neighbors"]]
            answer = rankdata(raw) / len(raw)
        elif mechanism == "subspace_linkage" and not aia:
            from .mia.distance_matching.subspace import subspace_linkage

            raw = subspace_linkage(c, b, q, (p["neighbors"],))[p["neighbors"]]
            answer = rankdata(raw) / len(raw)
        elif mechanism == "cross_release" and aia:
            from .mia.multirelease.release_graph import predict_cross_release, release_inventory

            extra = auxiliary_releases or {}
            if 0 in extra:
                raise ValueError("Auxiliary source cannot replace source0")
            pool, masks, flags, graph = release_inventory(
                {0: c, **{k: columns.normalize(v) for k, v in extra.items()}}, b
            )
            answer = predict_cross_release(aq, 0, pool, masks, flags, graph["source_order"], b)[0][
                setting
            ]
        else:
            raise ValueError("Mechanism/track needs a different declared native contract")
        value = np.asarray(answer, float)
        if value.shape != (len(q),) or not np.isfinite(value).all():
            raise ValueError("Invalid clinical prediction")
        output[request["id"]] = value.copy()
    return output


def generate_profile(requests, context, columns, *, static_audit=None):
    """Audited public profile entry; pure calculation kernels remain separately callable."""
    context = replace(context, config=copy.deepcopy(context.config),
                      owner_schema=copy.deepcopy(context.owner_schema))
    params = {"methods": requests, "columns": columns.roles, "config": context.config,
              "owner_schema": context.owner_schema, "static_audit": static_audit}
    requests, columns, audit = authorize(params, context.schema, "generator")
    with audited_backends(audit["backend_requirements"]):
        return _generate_profile(requests, context, columns)


def predict_profile(requests, episode, columns, *, models=None, auxiliary_releases=None,
                    metadata=None, static_audit=None, config=None, owner_schema=None):
    """Require schema/task/profile review before any direct profile body executes."""
    track = "aia" if episode.attribute is not None else "mia"
    params = {"methods": requests, "columns": columns.roles, "config": config or {},
              "owner_schema": owner_schema or {}, "static_audit": static_audit}
    requests, columns, audit = authorize(params, episode.schema, track, episode.attribute)
    with audited_backends(audit["backend_requirements"]):
        return _predict_profile(requests, episode, columns, models=models,
                                auxiliary_releases=auxiliary_releases, metadata=metadata)


def generate_bank(member, background, schema, seed, params):
    params = copy.deepcopy(params)
    requests, columns, audit = authorize(params, schema, "generator")
    context = GenerationContext(schema, member, background, seed, params.get("config", {}),
                                owner_schema=params.get("owner_schema", {}))
    with audited_backends(audit["backend_requirements"]):
        values, details = _generate_profile(requests, context, columns)
    return values, {"static_audit": audit, "methods": details, "formal_privacy_guarantee": None}


def predict_mia_bank(release, background, query, schema, params):
    params = copy.deepcopy(params)
    requests, columns, audit = authorize(params, schema, "mia")
    episode = VisibleEpisode(
        schema, release, background, query, tuple(f"query-{i}" for i in range(len(query)))
    )
    details = {}
    with audited_backends(audit["backend_requirements"]):
        values = _predict_profile(requests, episode, columns, metadata=details)
    return values, {"static_audit": audit, **details}


def predict_aia_bank(release, background, query, schema, attribute, params):
    params = copy.deepcopy(params)
    requests, columns, audit = authorize(params, schema, "aia", attribute)
    episode = VisibleEpisode(
        schema, release, background, query, tuple(f"query-{i}" for i in range(len(query))),
        attribute,
    )
    with audited_backends(audit["backend_requirements"]):
        values = _predict_profile(requests, episode, columns)
    return values, {"static_audit": audit}
