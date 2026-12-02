"""Synthetic saved-scalar input fixtures; no expected-oracle calculation.

Portability copy of the frozen metadata-only serializer/template. All45 output
fixtures must match the accepted captured JSON bytes exactly; source/settings
hash constants retain that historical synthetic evidence identity.
"""

import copy
import hashlib
import json

TEMPLATE = {
    "schema_version": "study-comparisons-v1",
    "study_contract_schema_version": "study-contract-v1",
    "study_report_schema_version": "study-report-v1",
    "contract_id": "fixture.selected-contract",
    "batch_id": "fixture.batch-0",
    "phase": "registered",
    "registered_contract_sha256": (
        "a422735a1357fd19b934e88f56b6c1"
        "50858cb0471d3a1093f76c01a47891"
        "2efe"
    ),
    "opening_ref": None,
    "derived_exploratory_from": None,
    "comparisons": [
        {
            "comparison_id": "selected-minus-baseline",
            "question_id": "within-corpus-selection",
            "analysis_role": "primary",
            "question_signature": {
                "kind": "selected_baseline",
                "comparison_type": "fixed_release",
                "corpus_scope": "within_corpus",
                "game_signature": {
                    "schema_version": "zoo-game-signature-v2",
                    "game_id": "fixture-game",
                    "split_unit": "record",
                    "split_scope": "all_roles",
                    "membership_unit": "record",
                    "membership_inclusion": "single_record",
                    "score_aggregation_unit": "record",
                    "independent_cluster_unit": "population",
                    "privacy_unit": "record",
                    "intervention": "observational_membership",
                    "intervention_unit": "record",
                    "cardinality_policy": "fixed_records",
                    "count_visibility": "public",
                    "donor_law": "not_applicable",
                    "query_unit": "record",
                    "query_columns": ["x"],
                    "aggregation": "equal_record",
                    "weighting": "equal_record",
                    "metric": "mia.membership.record.auroc",
                    "fpr_unit": "not_applicable",
                    "target_fpr": None,
                    "fpr_policy": "not_applicable",
                    "identity_scope": "synthetic_fixture_declaration",
                    "entity_namespace": "fixture",
                    "unknown_reasons": {},
                },
                "metric": {
                    "semantic_id": "mia.membership.record.auroc",
                    "direction": "maximize",
                    "role": "all",
                    "unit": "dimensionless",
                },
                "target": "membership",
                "known_columns": ["x"],
            },
            "arms": [
                {
                    "arm_id": "baseline",
                    "game_signature": {
                        "schema_version": "zoo-game-signature-v2",
                        "game_id": "fixture-game",
                        "split_unit": "record",
                        "split_scope": "all_roles",
                        "membership_unit": "record",
                        "membership_inclusion": "single_record",
                        "score_aggregation_unit": "record",
                        "independent_cluster_unit": "population",
                        "privacy_unit": "record",
                        "intervention": "observational_membership",
                        "intervention_unit": "record",
                        "cardinality_policy": "fixed_records",
                        "count_visibility": "public",
                        "donor_law": "not_applicable",
                        "query_unit": "record",
                        "query_columns": ["x"],
                        "aggregation": "equal_record",
                        "weighting": "equal_record",
                        "metric": "mia.membership.record.auroc",
                        "fpr_unit": "not_applicable",
                        "target_fpr": None,
                        "fpr_policy": "not_applicable",
                        "identity_scope": "synthetic_fixture_declaration",
                        "entity_namespace": "fixture",
                        "unknown_reasons": {},
                    },
                    "metric": {
                        "semantic_id": "mia.membership.record.auroc",
                        "direction": "maximize",
                        "role": "all",
                        "unit": "dimensionless",
                    },
                    "target": "membership",
                    "known_columns": ["x"],
                    "query_binding": {
                        "ordered_query_sha256": (
                            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                            "aaaa"
                        ),
                        "truth_binding_sha256": (
                            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                            "bbbb"
                        ),
                        "unknown_reasons": {},
                    },
                    "bindings": {
                        "release": {
                            "state": "known",
                            "value": (
                                "cccccccccccccccccccccccccccccc"
                                "cccccccccccccccccccccccccccccc"
                                "cccc"
                            ),
                            "reason": None,
                        },
                        "training_source": {
                            "state": "known",
                            "value": (
                                "dddddddddddddddddddddddddddddd"
                                "dddddddddddddddddddddddddddddd"
                                "dddd"
                            ),
                            "reason": None,
                        },
                        "background_source": {
                            "state": "known",
                            "value": (
                                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
                                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
                                "eeee"
                            ),
                            "reason": None,
                        },
                        "evaluation_source": {
                            "state": "known",
                            "value": (
                                "ffffffffffffffffffffffffffffff"
                                "ffffffffffffffffffffffffffffff"
                                "ffff"
                            ),
                            "reason": None,
                        },
                        "information_budget": {
                            "state": "known",
                            "value": {
                                "allowed_inputs": ["B", "S", "query_K"],
                                "development_label_count": 0,
                                "generator_knowledge": "declared_equal",
                            },
                            "reason": None,
                        },
                        "compute_budget": {
                            "state": "known",
                            "value": {
                                "fit_calls": 1,
                                "sample_calls": 0,
                                "policy": "fixed_declared_budget",
                            },
                            "reason": None,
                        },
                        "publication_quantity": {
                            "state": "known",
                            "value": {
                                "constraint": "rows_fixed",
                                "amount": 10,
                                "unit": "record",
                                "serialization": "declared_UTF8_csv",
                            },
                            "reason": None,
                        },
                    },
                },
                {
                    "arm_id": "selected",
                    "game_signature": {
                        "schema_version": "zoo-game-signature-v2",
                        "game_id": "fixture-game",
                        "split_unit": "record",
                        "split_scope": "all_roles",
                        "membership_unit": "record",
                        "membership_inclusion": "single_record",
                        "score_aggregation_unit": "record",
                        "independent_cluster_unit": "population",
                        "privacy_unit": "record",
                        "intervention": "observational_membership",
                        "intervention_unit": "record",
                        "cardinality_policy": "fixed_records",
                        "count_visibility": "public",
                        "donor_law": "not_applicable",
                        "query_unit": "record",
                        "query_columns": ["x"],
                        "aggregation": "equal_record",
                        "weighting": "equal_record",
                        "metric": "mia.membership.record.auroc",
                        "fpr_unit": "not_applicable",
                        "target_fpr": None,
                        "fpr_policy": "not_applicable",
                        "identity_scope": "synthetic_fixture_declaration",
                        "entity_namespace": "fixture",
                        "unknown_reasons": {},
                    },
                    "metric": {
                        "semantic_id": "mia.membership.record.auroc",
                        "direction": "maximize",
                        "role": "all",
                        "unit": "dimensionless",
                    },
                    "target": "membership",
                    "known_columns": ["x"],
                    "query_binding": {
                        "ordered_query_sha256": (
                            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                            "aaaa"
                        ),
                        "truth_binding_sha256": (
                            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
                            "bbbb"
                        ),
                        "unknown_reasons": {},
                    },
                    "bindings": {
                        "release": {
                            "state": "known",
                            "value": (
                                "cccccccccccccccccccccccccccccc"
                                "cccccccccccccccccccccccccccccc"
                                "cccc"
                            ),
                            "reason": None,
                        },
                        "training_source": {
                            "state": "known",
                            "value": (
                                "dddddddddddddddddddddddddddddd"
                                "dddddddddddddddddddddddddddddd"
                                "dddd"
                            ),
                            "reason": None,
                        },
                        "background_source": {
                            "state": "known",
                            "value": (
                                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
                                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
                                "eeee"
                            ),
                            "reason": None,
                        },
                        "evaluation_source": {
                            "state": "known",
                            "value": (
                                "ffffffffffffffffffffffffffffff"
                                "ffffffffffffffffffffffffffffff"
                                "ffff"
                            ),
                            "reason": None,
                        },
                        "information_budget": {
                            "state": "known",
                            "value": {
                                "allowed_inputs": ["B", "S", "query_K"],
                                "development_label_count": 0,
                                "generator_knowledge": "declared_equal",
                            },
                            "reason": None,
                        },
                        "compute_budget": {
                            "state": "known",
                            "value": {
                                "fit_calls": 1,
                                "sample_calls": 0,
                                "policy": "fixed_declared_budget",
                            },
                            "reason": None,
                        },
                        "publication_quantity": {
                            "state": "known",
                            "value": {
                                "constraint": "rows_fixed",
                                "amount": 10,
                                "unit": "record",
                                "serialization": "declared_UTF8_csv",
                            },
                            "reason": None,
                        },
                    },
                },
            ],
            "baseline_arm_id": "baseline",
            "weights": {
                "arm_coefficients": {"baseline": -1, "selected": 1},
                "within_population": "equal_complete_paired_metric_units",
                "across_populations": "equal_population",
            },
            "delta": {"value": 0.01, "unit": "dimensionless"},
            "multiplicity": {
                "family_id": "primary-family",
                "scope": ["selected-minus-baseline"],
                "method": None,
                "unknown_reason": "simultaneous_interval_method_not_yet_selected",
            },
            "population": {
                "unit": "population",
                "planned_ids": ["p0", "p1"],
                "independence_evidence_ref": None,
                "unknown_reasons": {
                    "independence_evidence_ref": "population_independence_not_verified_here"
                },
            },
            "missing": {
                "policy": "retain_planned_missing_null",
                "paired_auxiliary": "none",
                "scope_change_reason": None,
            },
            "axis_dispositions": {
                "release": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "training_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "background_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "evaluation_source": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "information_budget": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "compute_budget": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
                "publication_quantity": {
                    "mode": "equal",
                    "reason": "Same predeclared fixed-release paired condition.",
                },
            },
            "scope": "Synthetic metadata declaration of within-corpus selected versus "
            "baseline, conditional on fixed release and registered inputs.",
            "unknown_reasons": {},
        }
    ],
    "catalog": [],
}


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def registration(contract):
    keys = (
        "schema_version",
        "study_contract_schema_version",
        "study_report_schema_version",
        "contract_id",
        "batch_id",
        "derived_exploratory_from",
        "comparisons",
    )
    contract["registered_contract_sha256"] = digest(encode({k: contract[k] for k in keys}))


def build_fixtures():
    source_sha = "89dceadc1699c9ffbedb885eadd47c4f6cc83fd0cb7dcd3cdab3944cbcc7fc11"
    settings_sha = "0" * 64
    template = copy.deepcopy(TEMPLATE)
    manifest_version = "shadow-zoo-utility-comparison-v1"
    saved_version = "shadow-zoo-saved-utility-scalar-v1"
    ids, pending = [], []

    def make(name, data, *, sources=None, third_arm=False):
        contract = copy.deepcopy(template)
        c = contract["comparisons"][0]
        c["question_signature"]["kind"] = "downstream_utility"
        metric = {
            "semantic_id": "utility.protocol.point.mae.v1",
            "direction": "minimize",
            "role": "all",
            "unit": "toy_score_unit",
        }
        c["question_signature"]["metric"] = copy.deepcopy(metric)
        c["question_signature"]["game_signature"]["metric"] = metric["semantic_id"]
        c["question_signature"]["target"] = "toy_target"
        if third_arm:
            extra = copy.deepcopy(c["arms"][1])
            extra["arm_id"] = "additional"
            c["arms"].append(extra)
            c["weights"]["arm_coefficients"]["additional"] = 0
        for arm in c["arms"]:
            arm["metric"] = copy.deepcopy(metric)
            arm["target"] = "toy_target"
            arm["game_signature"]["metric"] = metric["semantic_id"]
        c["weights"].update(
            within_population="equal_query_context_then_sample_then_fit",
            across_populations="equal_population",
        )
        c["delta"]["unit"] = metric["unit"]
        c["population"]["planned_ids"] = list(data)
        c["missing"].update(
            paired_auxiliary="all_arm_common_complete_pairs",
            scope_change_reason=(
                "Registered conditional all-arm"
                " common-support auxiliary; nev"
                "er replaces primary."
            ),
        )
        manifest = {
            "schema_version": manifest_version,
            "derivation_id": "derived." + name,
            "comparison_contract": contract,
            "comparison_id": c["comparison_id"],
            "populations": [],
            "cells": [],
            "independence": {
                "status": "declared_independent_components",
                "evidence_refs": [],
                "reason": None,
                "next_condition": None,
            },
            "interval": {
                "mode": "exhaustive",
                "confidence": 0.5,
                "draws": 16,
                "seed": 17,
                "max_index_cells": 20000,
            },
            "source_bindings": {
                "implementation_sha256": source_sha,
                "settings_sha256": settings_sha,
            },
        }
        captured = {}

        def capture(path, raw):
            sha = digest(raw)
            captured[sha] = raw.hex()
            return {"path": path, "sha256": sha, "bytes": len(raw)}

        evidence = capture(
            "evidence/independence.json",
            encode(
                {
                    "kind": "synthetic_fixture_assumption",
                    "case": name,
                    "not_empirical_independence": True,
                }
            ),
        )
        manifest["independence"]["evidence_refs"] = [evidence]
        for pid, fits in data.items():
            source_ids = (sources or {}).get(pid, ["source." + pid])
            source_evidence = capture(
                "evidence/" + pid + ".json",
                encode({"population": pid, "sources": source_ids, "fixture": True}),
            )
            manifest["populations"].append(
                {
                    "population_id": pid,
                    "source_ids": source_ids,
                    "source_evidence": [source_evidence],
                }
            )
            for fit_id, samples in fits.items():
                for sample_id, query_contexts in samples.items():
                    for index, numbers in enumerate(query_contexts):
                        cid = ".".join((pid, fit_id, sample_id, "q" + str(index)))
                        query = {
                            "ordered_query_sha256": c["arms"][0]["query_binding"][
                                "ordered_query_sha256"
                            ],
                            "truth_binding_sha256": c["arms"][0]["query_binding"][
                                "truth_binding_sha256"
                            ],
                        }
                        cell = {
                            "cell_id": cid,
                            "population_id": pid,
                            "fit_id": fit_id,
                            "sample_id": sample_id,
                            "query_context_id": "q" + str(index),
                            "query_binding": query,
                            "records": [],
                        }
                        for arm, number in zip(c["arms"], numbers, strict=True):
                            aid = arm["arm_id"]
                            if number is None:
                                record = {
                                    "arm_id": aid,
                                    "metric_ref": None,
                                    "prediction_ref": None,
                                    "descriptor_sha256": None,
                                    "missing": {
                                        "status": "failed",
                                        "value": None,
                                        "result_tag": None,
                                        "scored_support": None,
                                        "reason": "saved_run_failed",
                                        "next_condition": (
                                            "complete_new_authorized_run_wi"
                                            "thout_refitting_old_run"
                                        ),
                                    },
                                }
                            else:
                                prediction = capture(
                                    "predictions/" + cid + "." + aid + ".bin",
                                    (
                                        "Opaque synthetic fixture predictions:"
                                        + name
                                        + ":"
                                        + cid
                                        + ":"
                                        + aid
                                    ).encode(),
                                )
                                descriptor_sha = digest(
                                    ("Independent fixture descriptor:" + cid + ":" + aid).encode()
                                )
                                result = {
                                    "status": "computed",
                                    "value": number,
                                    "result_tag": "finite",
                                    "scored_support": 1,
                                    "reason": None,
                                    "next_condition": None,
                                }
                                saved = {
                                    "schema_version": saved_version,
                                    "cell_id": cid,
                                    "arm_id": aid,
                                    "descriptor_sha256": descriptor_sha,
                                    "metric": copy.deepcopy(metric),
                                    "query_binding": copy.deepcopy(query),
                                    "prediction_ref": prediction,
                                    "result": result,
                                }
                                metric_ref = capture(
                                    "metrics/" + cid + "." + aid + ".json", encode(saved)
                                )
                                record = {
                                    "arm_id": aid,
                                    "metric_ref": metric_ref,
                                    "prediction_ref": prediction,
                                    "descriptor_sha256": descriptor_sha,
                                    "missing": None,
                                }
                            cell["records"].append(record)
                        manifest["cells"].append(cell)
        registration(contract)
        return {"case_id": name, "manifest": manifest, "captured_sources_hex": captured}

    def save(value):
        name = value["case_id"]
        ids.append(name)
        pending.append(value)

    def replace_saved(value, transform, *, arm_index=1, cell_index=0):
        record = value["manifest"]["cells"][cell_index]["records"][arm_index]
        reference = record["metric_ref"]
        saved = json.loads(bytes.fromhex(value["captured_sources_hex"][reference["sha256"]]))
        transform(saved)
        raw = encode(saved)
        reference.update(sha256=digest(raw), bytes=len(raw))
        value["captured_sources_hex"][digest(raw)] = raw.hex()

    original = {"p0": {"f0": {"s0": [(10, 10), (10, 8)]}}, "p1": {"f0": {"s0": [(10, 6)]}}}
    base = make("hierarchy.original", original)
    save(base)
    save(
        make(
            "hierarchy.all_inner_levels",
            {
                "p0": {
                    "f0": {"s0": [(20, 20), (20, 18)], "s1": [(20, 16)]},
                    "f1": {"s0": [(20, 10)]},
                },
                "p1": {"f0": {"s0": [(20, 20)]}},
            },
        )
    )
    save(
        make(
            "hierarchy.repeated_inner_support",
            {
                "p0": {"f0": {"s0": [(10, 10), (10, 8)], "s1": [(10, 10), (10, 8)]}},
                "p1": {"f0": {"s0": [(10, 6)], "s1": [(10, 6)]}},
            },
        )
    )
    save(make("support.one_population", {"p0": {"f0": {"s0": [(10, 10), (10, 8)]}}}))
    save(make("sources.direct_sharing", original, sources={"p0": ["A"], "p1": ["A"]}))
    three = {
        "p0": {"f0": {"s0": [(10, 10)]}},
        "p1": {"f0": {"s0": [(10, 8)]}},
        "p2": {"f0": {"s0": [(10, 2)]}},
    }
    save(
        make(
            "sources.transitive_sharing",
            three,
            sources={"p0": ["A"], "p1": ["A", "B"], "p2": ["B"]},
        )
    )
    missing_bridge = {
        "p0": {"f0": {"s0": [(10, 9)]}},
        "p1": {"f0": {"s0": [(10, None)]}},
        "p2": {"f0": {"s0": [(10, 6)]}},
    }
    save(
        make(
            "sources.ineligible_bridge",
            missing_bridge,
            sources={"p0": ["A"], "p1": ["A", "B"], "p2": ["B"]},
        )
    )
    save(
        make("interval.unequal_components", three, sources={"p0": ["A"], "p1": ["A"], "p2": ["B"]})
    )
    save(
        make(
            "missing.primary_and_auxiliary",
            {"p0": {"f0": {"s0": [(10, 9)]}}, "p1": {"f0": {"s0": [(10, None)]}}},
        )
    )
    save(
        make(
            "missing.all_arm_common_support",
            {"p0": {"f0": {"s0": [(10, 9, 8), (20, 18, None)]}}},
            third_arm=True,
        )
    )
    save(
        make(
            "numeric.difference_overflow",
            {"p0": {"f0": {"s0": [(1.7976931348623157e308, -1.7976931348623157e308)]}}},
        )
    )
    save(make("numeric.mean_underflow", {"p0": {"f0": {"s0": [(0, 0), (5e-324, 0)]}}}))
    for name in [
        "sources.unknown",
        "sources.no_independence_evidence",
        "identity.fixed_release_S",
        "identity.query_order",
        "identity.metric_direction",
        "identity.role_unit_truth",
        "identity.process_S_treatment",
        "identity.process_T_difference",
        "identity.explicit_knowledge_budget_contrast",
        "identity.unknown_required_budget",
        "identity.duplicate_cell_or_query",
        "source.hash_or_size",
        "source.strict_JSON",
        "source.derived_version",
        "projection.private_graph",
        "writer.new_destination",
        "status.measured_zero",
        "status.zero_support",
        "status.unknown_support",
        "status.defined_infinity",
        "numeric.lossy_integer",
        "numeric.nonfinite_or_bool",
        "direction.maximize",
        "support.zero_population",
    ]:
        value = copy.deepcopy(base)
        value["case_id"] = name
        value["manifest"]["derivation_id"] = "derived." + name
        manifest = value["manifest"]
        contract = manifest["comparison_contract"]
        c = contract["comparisons"][0]
        if name == "sources.unknown":
            manifest["populations"][1]["source_ids"] = None
        elif name == "sources.no_independence_evidence":
            manifest["independence"].update(
                status="not_established",
                evidence_refs=[],
                reason="actual_independent_sources_not_verified",
                next_condition="obtain_reviewed_source_lineage",
            )
        elif name == "identity.fixed_release_S":
            c["arms"][1]["bindings"]["release"]["value"] = "1" * 64
        elif name == "identity.query_order":
            c["arms"][1]["query_binding"]["ordered_query_sha256"] = "2" * 64
        elif name == "identity.metric_direction":
            c["arms"][1]["metric"]["direction"] = "maximize"
        elif name == "identity.role_unit_truth":
            c["arms"][1]["metric"]["role"] = "member"
        elif name in ("identity.process_S_treatment", "identity.process_T_difference"):
            c["question_signature"]["comparison_type"] = "generator_process"
            c["axis_dispositions"]["release"] = {
                "mode": "intentional_treatment",
                "reason": "Registered generator release treatment",
            }
            c["arms"][1]["bindings"]["release"]["value"] = "3" * 64
            if name == "identity.process_T_difference":
                c["arms"][1]["bindings"]["evaluation_source"]["value"] = "4" * 64
        elif name == "identity.explicit_knowledge_budget_contrast":
            c["arms"][0]["bindings"]["information_budget"]["value"]["generator_knowledge"] = "known"
            c["arms"][1]["bindings"]["information_budget"]["value"]["generator_knowledge"] = (
                "unknown"
            )
            c["axis_dispositions"]["information_budget"] = {
                "mode": "explicit_contrast",
                "reason": "Registered known-versus-unknown information contrast",
            }
        elif name == "identity.unknown_required_budget":
            c["arms"][1]["bindings"]["compute_budget"] = {
                "state": "unknown",
                "value": None,
                "reason": "actual_readaptation_budget_not_acquired",
            }
        elif name == "identity.duplicate_cell_or_query":
            manifest["cells"].append(copy.deepcopy(manifest["cells"][0]))
        elif name == "source.hash_or_size":
            reference = manifest["cells"][0]["records"][1]["metric_ref"]
            raw = bytes.fromhex(value["captured_sources_hex"][reference["sha256"]])
            value["captured_sources_hex"][reference["sha256"]] = (b"[" + raw[1:]).hex()
        elif name == "source.strict_JSON":
            reference = manifest["cells"][0]["records"][1]["metric_ref"]
            raw = b'{"duplicate": 1, "duplicate": 2}\n'
            reference.update(sha256=digest(raw), bytes=len(raw))
            value["captured_sources_hex"][digest(raw)] = raw.hex()
        elif name == "status.measured_zero":
            value = make(name, {"p0": {"f0": {"s0": [(0, 0)]}}})
        elif name in ("status.zero_support", "status.unknown_support"):
            status = "undefined" if name == "status.zero_support" else "not_available"
            support = 0 if name == "status.zero_support" else None
            reason = "insufficient_support" if support == 0 else "support_not_acquired"
            replace_saved(
                value,
                lambda saved: saved.update(
                    result={
                        "status": status,
                        "value": None,
                        "result_tag": None,
                        "scored_support": support,
                        "reason": reason,
                        "next_condition": "obtain_declared_support",
                    }
                ),
            )
        elif name == "status.defined_infinity":
            replace_saved(
                value,
                lambda saved: saved["result"].update(value=None, result_tag="positive_infinity"),
            )
        elif name == "numeric.lossy_integer":
            replace_saved(value, lambda saved: saved["result"].update(value=9007199254740993))
        elif name == "numeric.nonfinite_or_bool":
            replace_saved(value, lambda saved: saved["result"].update(value=True))
        elif name == "direction.maximize":
            value = make(name, {"p0": {"f0": {"s0": [(0.4, 0.7)]}}})
            manifest = value["manifest"]
            contract = manifest["comparison_contract"]
            c = contract["comparisons"][0]
            metric = {
                "semantic_id": "utility.protocol.class.accuracy.v1",
                "direction": "maximize",
                "role": "all",
                "unit": "dimensionless",
            }
            c["question_signature"]["metric"] = metric
            c["question_signature"]["game_signature"]["metric"] = metric["semantic_id"]
            c["delta"]["unit"] = "dimensionless"
            for arm in c["arms"]:
                arm["metric"] = copy.deepcopy(metric)
                arm["game_signature"]["metric"] = metric["semantic_id"]
            for index in (0, 1):
                replace_saved(
                    value, lambda saved: saved.update(metric=copy.deepcopy(metric)), arm_index=index
                )
        elif name == "support.zero_population":
            manifest["populations"] = []
            manifest["cells"] = []
            c["population"]["planned_ids"] = None
            c["population"]["unknown_reasons"]["planned_ids"] = "population_roster_not_acquired"
        registration(value["manifest"]["comparison_contract"])
        save(value)
    for name in (
        "identity.metric_unit",
        "identity.truth_binding",
        "source.size_mismatch",
        "source.overflow_JSON",
        "interval.random_deterministic",
        "interval.resource_condition",
        "sources.unknown_game_cluster_unit",
    ):
        value = copy.deepcopy(base)
        value["case_id"] = name
        value["manifest"]["derivation_id"] = "derived." + name
        manifest = value["manifest"]
        c = manifest["comparison_contract"]["comparisons"][0]
        if name == "identity.metric_unit":
            c["arms"][1]["metric"]["unit"] = "different_unit"
        elif name == "identity.truth_binding":
            c["arms"][1]["query_binding"]["truth_binding_sha256"] = "5" * 64
        elif name == "source.size_mismatch":
            manifest["cells"][0]["records"][1]["metric_ref"]["bytes"] += 1
        elif name == "source.overflow_JSON":
            reference = manifest["cells"][0]["records"][1]["metric_ref"]
            raw = b'{"value": 1e9999}\n'
            reference.update(sha256=digest(raw), bytes=len(raw))
            value["captured_sources_hex"][digest(raw)] = raw.hex()
        elif name == "interval.random_deterministic":
            manifest["interval"].update(mode="random", seed=11, draws=32)
        elif name == "interval.resource_condition":
            manifest["interval"]["max_index_cells"] = 1
        elif name == "sources.unknown_game_cluster_unit":
            c["question_signature"]["game_signature"].update(
                independent_cluster_unit=None,
                unknown_reasons={"independent_cluster_unit": "actual_outer_unit_not_verified"},
            )
            for arm in c["arms"]:
                arm["game_signature"].update(
                    independent_cluster_unit=None,
                    unknown_reasons={"independent_cluster_unit": "actual_outer_unit_not_verified"},
                )
        registration(manifest["comparison_contract"])
        save(value)
    value = make(
        "missing.failed_and_other_population_infinity",
        {"p0": {"f0": {"s0": [(10, None)]}}, "p1": {"f0": {"s0": [(10, 6)]}}},
    )
    replace_saved(
        value,
        lambda saved: saved["result"].update(value=None, result_tag="positive_infinity"),
        cell_index=1,
    )
    save(value)
    save(
        make(
            "interval.mixed_subnormal_endpoint",
            {"p0": {"f0": {"s0": [(0, 5e-324)]}}, "p1": {"f0": {"s0": [(1.5e-323, 0)]}}},
        )
    )
    settings_sha = "d8fea0273520d742114853200205fcb2ce1969f011b015fc1b67b0c5439e24a8"
    for value in pending:
        value["manifest"]["source_bindings"]["settings_sha256"] = settings_sha
    assert len(ids) == len(set(ids)) == 45
    return {value["case_id"]: value for value in pending}
