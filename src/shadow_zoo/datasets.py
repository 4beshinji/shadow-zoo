"""Load sources, normalize schema and retain deduplication custody separately."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .contracts import DatasetBundle, TableSchema
from .csv_reading import read_csv, read_options
from .tabular import validate

ADULT_COLUMNS = (
    "age",
    "workclass",
    "fnlwgt",
    "education",
    "education_num",
    "marital_status",
    "occupation",
    "relationship",
    "race",
    "sex",
    "capital_gain",
    "capital_loss",
    "hours_per_week",
    "native_country",
    "income",
)
ADULT_NUMERIC = ("age", "fnlwgt", "education_num", "capital_gain", "capital_loss", "hours_per_week")
ADULT_SCHEMA = TableSchema(
    ADULT_COLUMNS, ADULT_NUMERIC, tuple(c for c in ADULT_COLUMNS if c not in ADULT_NUMERIC)
)


def record_hashes(frame: pd.DataFrame, schema: TableSchema) -> list[str]:
    return [
        hashlib.sha256(
            json.dumps(list(row), ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        for row in frame[list(schema.columns)].itertuples(index=False, name=None)
    ]


def deduplicate(
    partitions: dict[str, pd.DataFrame], schema: TableSchema, files: tuple[Path, ...], scope: str
) -> DatasetBundle:
    seen, frames, source_ids, profiles = set(), {}, {}, {}
    for split in partitions:
        frame = partitions[split].loc[:, schema.columns].copy()
        validate(frame, schema)
        hashes = record_hashes(frame, schema)
        keep = []
        for index, digest in enumerate(hashes):
            if digest not in seen:
                keep.append(index)
                seen.add(digest)
        if not keep:
            raise ValueError("Empty source partition after record deduplication")
        frames[split] = frame.iloc[keep].reset_index(drop=True)
        source_ids[split] = [hashes[index] for index in keep]
        profiles[split] = {
            "raw_rows": len(frame),
            "retained_rows": len(keep),
            "removed_exact_records": len(frame) - len(keep),
            "original_source_positions": keep,
        }
    return DatasetBundle(
        schema,
        frames,
        source_ids,
        {
            "profiles": profiles,
            "source_scope": scope,
            "deduplication": "normalized_complete_record_across_source_partitions",
            "physical_people_identity_verified": False,
        },
        files,
    )


def load_adult(params: dict) -> DatasetBundle:
    """Read a user-supplied Adult archive; never download or infer person IDs."""
    if set(params) != {"archive"}:
        raise ValueError("Adult adapter parameters differ")
    archive_path = Path(params["archive"]).resolve()
    content = archive_path.read_bytes()
    partitions = {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for split, filename in (("train", "adult.data"), ("test", "adult.test")):
            frame = pd.read_csv(
                io.BytesIO(archive.read(filename)),
                names=ADULT_COLUMNS,
                skipinitialspace=True,
                comment="|",
            )
            frame["income"] = frame.income.str.removesuffix(".")
            partitions[split] = frame
    result = deduplicate(partitions, ADULT_SCHEMA, (archive_path,), "one_Adult_corpus")
    result.custody.update(
        {
            "normalization": "income_terminal_period_removed;question_mark_retained",
            "license": "user_must_preserve_source_rights_and_attribution",
        }
    )
    result.custody["loaded_source_hashes"] = {
        str(archive_path): hashlib.sha256(content).hexdigest()
    }
    return result


def load_csv(params: dict) -> DatasetBundle:
    """Read two row-level source partitions using an explicit visible schema."""
    required = {"train", "test", "schema"}
    if set(params) not in (required, required | {"read_options"}):
        raise ValueError("CSV adapter requires row-level train/test paths and schema")
    schema = TableSchema.from_dict(params["schema"])
    options = read_options(params.get("read_options"), schema.columns)
    files = tuple(Path(params[split]).resolve() for split in ("train", "test"))
    contents = [path.read_bytes() for path in files]
    frames = {
        split: read_csv(content, options, role=split)
        for split, content in zip(("train", "test"), contents, strict=True)
    }
    for frame in frames.values():
        validate(frame, schema)
    result = deduplicate(frames, schema, files, "one_user_supplied_corpus")
    result.custody["read_options"] = options
    result.custody["loaded_source_hashes"] = {
        str(path): hashlib.sha256(content).hexdigest()
        for path, content in zip(files, contents, strict=True)
    }
    return result


def load_adult_projection(params: dict) -> DatasetBundle:
    """Project public Adult columns while retaining complete-source record custody."""
    if set(params) != {"archive", "columns"}:
        raise ValueError("Adult projection requires archive and explicit columns")
    columns = params["columns"]
    if (
        not isinstance(columns, list)
        or not columns
        or len(set(columns)) != len(columns)
        or set(columns) - set(ADULT_SCHEMA.columns)
    ):
        raise ValueError("Invalid Adult projection columns")
    bundle = load_adult({"archive": params["archive"]})
    bundle.schema = TableSchema(
        tuple(columns),
        tuple(c for c in columns if c in ADULT_NUMERIC),
        tuple(c for c in columns if c not in ADULT_NUMERIC),
    )
    bundle.partitions = {
        split: frame.loc[:, columns].copy() for split, frame in bundle.partitions.items()
    }
    bundle.custody["projection"] = columns
    bundle.custody["identity_scope"] = (
        "complete_normalized_source_record_not_projected_values_or_person"
    )
    return bundle


def load_synthetic(params: dict) -> DatasetBundle:
    """Independent diagnostic source draws; not a real population model."""
    if set(params) != {"seed", "train_rows", "test_rows", "schema"}:
        raise ValueError("Synthetic adapter parameters differ")
    schema = TableSchema.from_dict(params["schema"])
    if any(type(params[k]) is not int or params[k] < 1 for k in ("train_rows", "test_rows")):
        raise ValueError("Synthetic row counts must be positive integers")
    if type(params["seed"]) is not int or params["seed"] < 0:
        raise ValueError("Synthetic seed must be a nonnegative integer")
    rng = np.random.default_rng(params["seed"])
    frames = {}
    for split in ("train", "test"):
        count = params[f"{split}_rows"]
        frame = pd.DataFrame({column: rng.uniform(20, 80, count) for column in schema.numeric})
        for column in schema.categorical:
            frame[column] = rng.choice(["a", "b", "?"], count)
        frames[split] = frame.loc[:, schema.columns]
    return deduplicate(frames, schema, (), "independent_synthetic_source_draws_fixture_only")


def load_synthetic_world(params: dict) -> DatasetBundle:
    """Controlled population draws with explicit distribution interventions."""
    required = {
        "seed",
        "train_rows",
        "test_rows",
        "schema",
        "location",
        "scale",
        "correlation",
        "rare_probability",
        "category_levels",
    }
    if set(params) != required:
        raise ValueError("Synthetic world distribution fields differ")
    schema = TableSchema.from_dict(params["schema"])
    if (
        type(params["seed"]) is not int
        or params["seed"] < 0
        or any(type(params[k]) is not int or params[k] < 2 for k in ("train_rows", "test_rows"))
        or not np.isfinite(params["location"])
        or not np.isfinite(params["scale"])
        or params["scale"] <= 0
        or not 0 <= params["correlation"] <= 1
        or not 0 < params["rare_probability"] < 1
        or set(params["category_levels"]) != set(schema.categorical)
        or any(
            not isinstance(v, list) or len(v) != 2 or len(set(v)) != 2
            for v in params["category_levels"].values()
        )
    ):
        raise ValueError("Invalid synthetic world distribution")
    rng, frames = np.random.default_rng(params["seed"]), {}
    for split in ("train", "test"):
        n = params[f"{split}_rows"]
        shared = rng.normal(size=n)
        corr = params["correlation"]
        frame = pd.DataFrame(
            {
                c: params["location"]
                + params["scale"]
                * (np.sqrt(corr) * shared + np.sqrt(1 - corr) * rng.normal(size=n))
                for c in schema.numeric
            }
        )
        for c, levels in params["category_levels"].items():
            frame[c] = np.where(rng.random(n) < params["rare_probability"], levels[1], levels[0])
        frames[split] = frame.loc[:, schema.columns]
    result = deduplicate(frames, schema, (), "controlled_synthetic_population_draw")
    result.custody["population_distribution"] = {
        k: params[k]
        for k in ("location", "scale", "correlation", "rare_probability", "category_levels")
    }
    return result


def load_multisource_csv(params: dict) -> DatasetBundle:
    """Explicit train/test/background sources with row provenance and byte custody."""
    required = {"sources", "schema"}
    if set(params) not in (required, required | {"read_options"}) or not isinstance(
        params["sources"], dict
    ):
        raise ValueError("Multiple-source CSV parameters differ")
    sources = params["sources"]
    if set(sources) != {"train", "test", "background"}:
        raise ValueError("Multiple-source CSV requires train/test/background roles")
    schema = TableSchema.from_dict(params["schema"])
    options = read_options(params.get("read_options"), schema.columns)
    frames, origins, files, hashes, names = {}, {}, [], {}, set()
    for split in ("train", "test", "background"):
        records = sources[split]
        if not isinstance(records, list) or not records:
            raise ValueError("Source roles require nonempty source lists")
        parts, positions = [], []
        for spec in records:
            if (
                not isinstance(spec, dict)
                or set(spec) != {"name", "path"}
                or not isinstance(spec["name"], str)
                or not spec["name"]
                or spec["name"] in names
            ):
                raise ValueError("Source identities must be unique and nonempty")
            names.add(spec["name"])
            path = Path(spec["path"]).resolve()
            if path in files:
                raise ValueError("A CSV file cannot be assigned to multiple sources")
            content = path.read_bytes()
            frame = read_csv(content, options, role=f"{split}/{spec['name']}")
            validate(frame, schema)
            parts.append(frame)
            positions.extend({"source": spec["name"], "row": i} for i in range(len(frame)))
            files.append(path)
            hashes[str(path)] = hashlib.sha256(content).hexdigest()
        frames[split] = pd.concat(parts, ignore_index=True)
        origins[split] = positions
    result = deduplicate(frames, schema, tuple(files), "explicit_multiple_CSV_sources")
    result.custody.update(
        {
            "sources": sources,
            "read_options": options,
            "loaded_source_hashes": hashes,
            "retained_record_origins": {
                split: [origins[split][i] for i in profile["original_source_positions"]]
                for split, profile in result.custody["profiles"].items()
            },
            "source_independence_verified": False,
        }
    )
    return result


HEART_COLUMNS = (
    "age",
    "anaemia",
    "creatinine_phosphokinase",
    "diabetes",
    "ejection_fraction",
    "high_blood_pressure",
    "platelets",
    "serum_creatinine",
    "serum_sodium",
    "sex",
    "smoking",
    "time",
    "DEATH_EVENT",
)
HEART_CATEGORICAL = (
    "anaemia",
    "diabetes",
    "high_blood_pressure",
    "sex",
    "smoking",
    "DEATH_EVENT",
)
HEART_SCHEMA = TableSchema(
    HEART_COLUMNS,
    tuple(c for c in HEART_COLUMNS if c not in HEART_CATEGORICAL),
    HEART_CATEGORICAL,
)


def load_heart_failure(params: dict) -> DatasetBundle:
    """Load a supplied clinical-record CSV; row split is not a clinical validation."""
    if set(params) != {"csv", "split_seed", "test_fraction"}:
        raise ValueError("Heart Failure adapter parameters differ")
    if (
        type(params["split_seed"]) is not int
        or params["split_seed"] < 0
        or isinstance(params["test_fraction"], bool)
        or not isinstance(params["test_fraction"], (int, float))
        or not 0 < params["test_fraction"] < 1
    ):
        raise ValueError("Invalid Heart Failure record split")
    path = Path(params["csv"]).resolve()
    content = path.read_bytes()
    frame = read_csv(content, read_options(None, HEART_SCHEMA.columns), role="heart_failure")
    validate(frame, HEART_SCHEMA)
    for column in HEART_CATEGORICAL:
        if not frame[column].isin([0, 1]).all():
            raise ValueError("Heart Failure binary column contains another category")
    # Deduplicate before splitting to avoid arbitrary allocation of repeated records.
    keep = ~pd.Series(record_hashes(frame, HEART_SCHEMA)).duplicated()
    positions = np.flatnonzero(keep)
    frame = frame.iloc[positions].reset_index(drop=True)
    test_n = int(np.ceil(len(frame) * params["test_fraction"]))
    if not 0 < test_n < len(frame):
        raise ValueError("Heart Failure source needs nonempty train/test partitions")
    order = np.random.default_rng(params["split_seed"]).permutation(len(frame))
    indices = {"train": order[test_n:], "test": order[:test_n]}
    result = deduplicate(
        {split: frame.iloc[index] for split, index in indices.items()},
        HEART_SCHEMA,
        (path,),
        "one_Heart_Failure_corpus_record_split",
    )
    result.custody.update(
        {
            "loaded_source_hashes": {str(path): hashlib.sha256(content).hexdigest()},
            "raw_rows": len(keep),
            "removed_exact_records_before_split": int((~keep).sum()),
            "retained_original_source_positions": {
                split: positions[index].tolist() for split, index in indices.items()
            },
            "split_seed": params["split_seed"],
            "test_fraction": params["test_fraction"],
            "license": "user_must_preserve_source_rights_and_attribution",
            "clinical_validation": False,
        }
    )
    return result


def load_grouped_csv(params: dict) -> DatasetBundle:
    """Load declared group IDs separately from visible data; preserve different entities."""
    required = {"partitions", "schema", "group_column", "group_unit", "group_identity_scope"}
    if set(params) not in (required, required | {"read_options"}) or (
        set(params["partitions"]) not in ({"train", "test"}, {"train", "test", "background"})
    ):
        raise ValueError("Grouped CSV partition/parameter contract differs")
    schema = TableSchema.from_dict(params["schema"])
    column = params["group_column"]
    if (
        not isinstance(column, str)
        or not column
        or column in schema.columns
        or any(
            not isinstance(params[k], str) or not params[k]
            for k in ("group_unit", "group_identity_scope")
        )
    ):
        raise ValueError("Group identifier must be hidden and have a declared unit/scope")
    options = read_options(params.get("read_options"), (*schema.columns, column))
    if options.get("dtype", {}).get(column, "str") not in {"str", "string"}:
        raise ValueError("Group identifier must retain a string dtype")
    options["dtype"] = {**options.get("dtype", {}), column: "str"}
    files, frames, groups, record_ids, hashes, profiles = [], {}, {}, {}, {}, {}
    seen_groups = set()
    for split in ("train", "test", "background"):
        if split not in params["partitions"]:
            continue
        path = Path(params["partitions"][split]).resolve()
        if path in files:
            raise ValueError("A grouped source file cannot serve multiple partitions")
        content = path.read_bytes()
        frame = read_csv(content, options, role=split)
        if set(frame) != {*schema.columns, column} or frame[column].isna().any():
            raise ValueError("Grouped CSV schema or group IDs differ")
        ids = frame.pop(column).tolist()
        if any(not i or not i.strip() for i in ids) or seen_groups & set(ids):
            raise ValueError("Missing group identity or group crosses source partitions")
        seen_groups.update(ids)
        validate(frame, schema)
        # Equal visible records from different groups remain separate entities.
        keys = [
            hashlib.sha256(json.dumps([g, h]).encode()).hexdigest()
            for g, h in zip(ids, record_hashes(frame, schema), strict=True)
        ]
        seen, keep = set(), []
        for index, key in enumerate(keys):
            if key not in seen:
                seen.add(key)
                keep.append(index)
        if not keep:
            raise ValueError("Empty grouped partition")
        frames[split] = frame.iloc[keep].loc[:, schema.columns].reset_index(drop=True)
        groups[split] = [ids[i] for i in keep]
        record_ids[split] = [keys[i] for i in keep]
        files.append(path)
        hashes[str(path)] = hashlib.sha256(content).hexdigest()
        profiles[split] = {
            "raw_rows": len(frame),
            "retained_rows": len(keep),
            "removed_within_group_exact_records": len(frame) - len(keep),
            "original_source_positions": keep,
        }
    return DatasetBundle(
        schema,
        frames,
        record_ids,
        {
            "profiles": profiles,
            "loaded_source_hashes": hashes,
            "group_identity_scope": params["group_identity_scope"],
            "read_options": options,
            "deduplication": "same_declared_group_and_complete_record",
            "physical_people_identity_verified": False,
        },
        tuple(files),
        groups,
        params["group_unit"],
    )


def load_grouped_synthetic(params: dict) -> DatasetBundle:
    """Diagnostic repeated-record groups with distinct train/test group namespaces."""
    required = {"seed", "schema", "train_groups", "test_groups", "rows_per_group"}
    if set(params) != required or any(
        type(params[k]) is not int or params[k] < 1
        for k in ("train_groups", "test_groups", "rows_per_group")
    ):
        raise ValueError("Grouped synthetic parameters differ")
    if not TableSchema.from_dict(params["schema"]).numeric:
        raise ValueError("Grouped synthetic fixture requires a numeric column")
    rows = params["rows_per_group"]
    result = load_synthetic(
        {
            "seed": params["seed"],
            "schema": params["schema"],
            "train_rows": params["train_groups"] * rows,
            "test_rows": params["test_groups"] * rows,
        }
    )
    result.group_ids = {
        split: [f"{split}-group-{i // rows}" for i in profile["original_source_positions"]]
        for split, profile in result.custody["profiles"].items()
    }
    result.group_unit = "fixture_entity"
    result.custody["group_identity_scope"] = "declared_synthetic_fixture_groups_not_real_people"
    return result


def load_grouped_csv_v2(params: dict) -> DatasetBundle:
    """Opt-in CSV identity policy; ordinary grouped CSV remains byte-compatible."""
    from .groups import IdentityPolicyV2, canonicalize_group_bundle_v2

    if not isinstance(params, dict) or "identity_policy" not in params:
        raise ValueError("Grouped CSV v2 requires an explicit identity_policy")
    arguments = dict(params)
    policy = IdentityPolicyV2(arguments.pop("identity_policy"))
    crosswalk = arguments.pop("identity_crosswalk", None)
    bundle = load_grouped_csv(arguments)
    return canonicalize_group_bundle_v2(bundle, policy, crosswalk=crosswalk)


def load_csv_v2(params: dict) -> DatasetBundle:
    """Load explicitly declared storage/meanings through the common strict reader.

    The sidecar is checked across all actual roles before CSV conversion. Values
    go directly to Q07's canonical helper without concat dtype promotion. Source
    dictionaries are declarations, not authenticated clinical or person evidence.
    """
    from .csv_reading import read_csv_v2, read_options_v2
    from .dataset_identity import deduplicate_v2
    from .dataset_semantics import DatasetSemantics, _snapshot
    from .input_contracts import InputContractError
    from .record_identity import RecordIdentityError

    params = _snapshot(params, "semantics")[1]
    if type(params) is not dict or set(params) != {"partitions", "schema", "semantics"}:
        raise InputContractError("csv_v2", "semantics", "v2 dataset parameters differ")
    sources = params["partitions"]
    if type(sources) is not dict or set(sources) not in (
        {"train", "test"},
        {"train", "test", "background"},
    ):
        raise InputContractError(
            "csv_v2", "semantics", "v2 requires train/test and optional background"
        )
    schema = TableSchema.from_dict(params["schema"])
    order = tuple(role for role in ("train", "test", "background") if role in sources)
    role_names, paths, declared_options = {}, {}, {}
    for role in order:
        source = sources[role]
        if (
            type(source) is not dict
            or "path" not in source
            or set(source) - {"path", "source_name", "read_options"}
        ):
            raise InputContractError("csv_v2", role, "v2 source fields differ")
        name = source.get("source_name")
        if name is not None and (type(name) is not str or not name.strip()):
            raise InputContractError(
                "csv_v2", role, "source name must be nonempty text"
            )
        role_names[role] = role if name is None else f"{role}/{name}"
        if type(source["path"]) is not str or not source["path"]:
            raise InputContractError(
                "csv_v2", role_names[role], "source path must be text"
            )
        paths[role] = Path(source["path"]).resolve()
        declared_options[role] = source.get("read_options")
    if len(set(paths.values())) != len(order):
        raise InputContractError(
            "csv_v2", "semantics", "CSV file assigned to multiple source roles"
        )
    semantics = DatasetSemantics.load(
        params["semantics"], schema, order, role_names=role_names
    )
    parser = semantics.parser_declarations()
    frames, hashes, options_by_role, raw_headers = {}, semantics.source_hashes, {}, {}
    for role in order:
        options = read_options_v2(
            declared_options[role], schema.columns, role=role_names[role], **parser
        )
        try:
            content = paths[role].read_bytes()
        except OSError as error:
            raise InputContractError(
                "csv_v2", role_names[role], "CSV source unavailable"
            ) from error
        frame = read_csv_v2(
            content, options, role=role_names[role], columns=schema.columns
        )
        raw_headers[role] = frame.columns.tolist()
        frames[role] = semantics.validate_frame(frame, schema, role)
        hashes[str(paths[role])] = hashlib.sha256(content).hexdigest()
        options_by_role[role] = options
    try:
        identity = deduplicate_v2(
            frames, schema, semantics.identity_policy, role_order=order
        )
    except RecordIdentityError as error:
        raise InputContractError(
            "csv_v2",
            "identity",
            "record identity contract rejected inputs",
            identity_error=error.details["code"],
        ) from error
    files = tuple(dict.fromkeys((*paths.values(), *semantics.source_files)))
    diagnostics = identity.private_diagnostics
    return DatasetBundle(
        schema,
        identity.partitions,
        identity.source_ids,
        {
            "dataset_adapter": {"name": "csv_v2", "version": "2"},
            "dataset_semantics": semantics.custody(schema),
            "identity_policy": semantics.as_dict()["identity_policy"],
            "record_identity": diagnostics,
            "record_identity_public": identity.public_summary(),
            "profiles": diagnostics["profiles"],
            "role_order": list(order),
            "read_options": options_by_role,
            "raw_headers": raw_headers,
            "loaded_source_hashes": hashes,
            "source_scope": "one_declared_csv_v2_corpus",
            "physical_people_identity_verified": False,
            "event_identity_verified": False,
        },
        files,
    )
