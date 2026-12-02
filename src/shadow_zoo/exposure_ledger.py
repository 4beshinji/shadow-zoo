"""Zoo-original global event writer and exposure-ledger-v1 domain adapter.

One event chain, immutable event/index leaves, and an advisory-lock head CAS.
This evaluator API is neither an actor authenticator nor an access sandbox.
"""

from __future__ import annotations

import copy
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Iterator, Mapping

from . import artifacts

EVENT_SCHEMA = "shadow-zoo-ledger-event-v1"
A05_SCHEMA = "exposure-ledger-v1"
A05_TYPES = (
    "exposure", "decision_record", "decision_resolution", "exposure_decision_link",
    "config_application",
)
EventValidator = Callable[[tuple[dict, ...], dict], None]


class LedgerError(ValueError):
    """Invalid metadata, references, storage or declared writer profile."""


class HeadConflict(LedgerError):
    """The expected global head is stale."""


class UncommittedTail(LedgerError):
    """A published leaf has not been committed by head CAS."""


def _require(condition: bool, field: str) -> None:
    if not condition:
        raise LedgerError(field)


def _fields(value: object, names: set[str], field: str) -> None:
    _require(type(value) is dict and set(value) == names, field)


def _text(value: object, field: str) -> None:
    _require(type(value) is str and bool(value.strip()), field)


def _id(value: object, field: str) -> None:
    _require(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value) is not None,
             field)


def _sha(value: object, field: str) -> None:
    _require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, field)


def _time(value: object, field: str) -> None:
    _require(type(value) is str and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", value
    ) is not None, field)
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise LedgerError(field) from None
    _require(parsed.utcoffset() == dt.timedelta(0), field)


def _plain(value: object, active: set[int] | None = None) -> object:
    if value is None or type(value) in (str, bool):
        return value
    if type(value) is int:
        _require(-(2**53) < value < 2**53, "json.integer")
        return value
    if type(value) is float:
        _require(math.isfinite(value), "json.float")
        return 0.0 if value == 0.0 else value
    _require(type(value) in (dict, list), "json.type")
    active = set() if active is None else active
    _require(id(value) not in active, "json.cycle")
    active.add(id(value))
    try:
        if type(value) is dict:
            _require(all(type(k) is str for k in value), "json.key")
            return {k: _plain(v, active) for k, v in value.items()}
        return [_plain(v, active) for v in value]
    finally:
        active.remove(id(value))


def canonical_event_bytes(envelope: dict) -> bytes:
    value = _plain(envelope)
    _fields(value, {"schema_version", "event_id", "event_type", "actor", "origin",
                    "previous_hash", "recorded_at_utc", "payload"}, "event.fields")
    _require(value["schema_version"] == EVENT_SCHEMA, "event.schema_version")
    _id(value["event_id"], "event.event_id")
    _id(value["event_type"], "event.event_type")
    if value["actor"] is not None:
        _text(value["actor"], "event.actor")
    _require(value["origin"] in ("machine", "self_report", "unknown"), "event.origin")
    if value["previous_hash"] is not None:
        _sha(value["previous_hash"], "event.previous_hash")
    _time(value["recorded_at_utc"], "event.recorded_at_utc")
    _require(type(value["payload"]) is dict, "event.payload")
    return artifacts.json_bytes(value)


def event_digest(envelope: dict) -> str:
    return hashlib.sha256(canonical_event_bytes(envelope)).hexdigest()


def _decode(content: bytes) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            _require(key not in result, "json.duplicate_key")
            result[key] = value
        return result

    try:
        value = json.loads(content, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise LedgerError("json.invalid") from None
    value = _plain(value)
    _require(type(value) is dict and artifacts.json_bytes(value) == content, "json.canonical")
    return value


@dataclass(frozen=True)
class EventRef:
    event_id: str
    sha256: str

    def __post_init__(self) -> None:
        _id(self.event_id, "reference.event_id")
        _sha(self.sha256, "reference.sha256")

    def as_dict(self) -> dict:
        return {"event_id": self.event_id, "sha256": self.sha256}


@dataclass(frozen=True)
class CommitReceipt:
    sequence: int
    event_ref: EventRef
    head: str


@dataclass(frozen=True)
class LedgerSnapshot:
    events: tuple[dict, ...]
    head: str | None
    pending_event_ids: tuple[str, ...]


def _no_symlinks(path: Path) -> None:
    for candidate in (path, *path.parents):
        _require(not candidate.is_symlink(), "path.symlink")


def _read(path: Path) -> bytes:
    _no_symlinks(path)
    _require(path.is_file(), "path.regular_file")
    return path.read_bytes()


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class EventLedger:
    """The common cooperating-writer engine; validators own domain transitions."""

    def __init__(
        self, root: Path, *, validators: Mapping[str, EventValidator], profile: str = "cas",
        writer_id: str | None = None,
    ) -> None:
        self.root = Path(root).absolute()
        _no_symlinks(self.root)
        self.root = self.root.resolve()
        _require(profile in ("cas", "single_writer"), "ledger.profile")
        if profile == "single_writer":
            _id(writer_id, "ledger.writer_id")
        else:
            _require(writer_id is None, "ledger.writer_id")
        self.validators = dict(validators)
        for name, validator in self.validators.items():
            _id(name, "ledger.event_type")
            _require(callable(validator), "ledger.validator")
        self.metadata = {"schema_version": "shadow-zoo-event-store-v1", "profile": profile,
                         "writer_id": writer_id}

    @contextmanager
    def _lock(self, *, create: bool) -> Iterator[None]:
        _no_symlinks(self.root)
        if create:
            self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        _require(self.root.is_dir(), "ledger.root")
        path = self.root / ".writer.lock"
        flags = (os.O_RDWR | os.O_CREAT) if create else os.O_RDONLY
        fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            _require(stat.S_ISREG(os.fstat(fd).st_mode), "ledger.lock")
            fcntl.flock(fd, fcntl.LOCK_EX if create else fcntl.LOCK_SH)
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _initialize(self) -> None:
        allowed = {".writer.lock", "ledger.json", "events", "sequence", "head.json"}
        _require(all(p.name in allowed or p.name.startswith(".head.")
                     for p in self.root.iterdir()), "ledger.root_contents")
        meta = self.root / "ledger.json"
        if not meta.exists():
            _require(not any(p.name != ".writer.lock" for p in self.root.iterdir()),
                     "ledger.uninitialized_contents")
            artifacts.publish(meta, artifacts.json_bytes(self.metadata))
        for name in ("events", "sequence"):
            path = self.root / name
            _no_symlinks(path)
            path.mkdir(exist_ok=True, mode=0o700)
            _require(path.is_dir(), "ledger.directory")

    def _validate(self, history: list[dict], event: dict) -> None:
        kind = event["event_type"]
        _require(kind in self.validators, "event.unregistered_type")
        self.validators[kind](tuple(copy.deepcopy(history)), copy.deepcopy(event))

    def _scan(
        self,
    ) -> tuple[LedgerSnapshot, dict[str, bytes], dict[str, CommitReceipt], bytes | None]:
        allowed = {".writer.lock", "ledger.json", "events", "sequence", "head.json"}
        _require(all(p.name in allowed or p.name.startswith(".head.")
                     for p in self.root.iterdir()), "ledger.root_contents")
        _require(_read(self.root / "ledger.json") == artifacts.json_bytes(self.metadata),
                 "ledger.metadata")
        for name in ("events", "sequence"):
            _no_symlinks(self.root / name)
            _require((self.root / name).is_dir(), "ledger.directory")
        event_bytes = {}
        for path in (self.root / "events").iterdir():
            if path.name.startswith("."):
                continue  # Unpublished artifacts.publish temporary files are never events.
            _require(path.suffix == ".json", "ledger.event_path")
            _id(path.stem, "ledger.event_path")
            event_bytes[path.stem] = _read(path)
        indexes = {}
        for path in (self.root / "sequence").iterdir():
            if path.name.startswith("."):
                continue
            _require(re.fullmatch(r"[0-9]{20}\.json", path.name) is not None,
                     "ledger.sequence_path")
            index = int(path.stem)
            _require(index > 0, "ledger.sequence_path")
            indexes[index] = _decode(_read(path))
        head_path = self.root / "head.json"
        raw_head = _read(head_path) if head_path.exists() or head_path.is_symlink() else None
        head = _decode(raw_head) if raw_head is not None else None
        count = 0
        if head is not None:
            _fields(head, {"schema_version", "sequence", "event_ref", "event_bytes"},
                    "head.fields")
            _require(head["schema_version"] == "shadow-zoo-ledger-head-v1", "head.schema")
            count = head["sequence"]
            _require(type(count) is int and count > 0, "head.sequence")
        _require(count <= len(indexes) and all(i in indexes for i in range(1, count + 1)),
                 "ledger.missing_sequence")
        history, receipts = [], {}
        previous = None
        for index in range(1, count + 1):
            record = indexes[index]
            event, reference = self._index_event(record, index, previous, event_bytes)
            _require(reference.event_id not in receipts, "ledger.duplicate_event_id")
            self._validate(history, event)
            receipts[reference.event_id] = CommitReceipt(index, reference, reference.sha256)
            history.append(event)
            previous = reference.sha256
        if head is not None:
            last = indexes[count]
            _require(head["event_ref"] == last["event_ref"] and
                     type(head["event_bytes"]) is int and
                     head["event_bytes"] == last["event_bytes"], "head.reference")
        extra = sorted(set(indexes) - set(range(1, count + 1)))
        pending = set(event_bytes) - set(receipts)
        _require(len(pending) <= 1 and (not extra or extra == [count + 1]),
                 "ledger.inconsistent_tail")
        if extra:
            event, reference = self._index_event(
                indexes[extra[0]], count + 1, previous, event_bytes
            )
            _require(reference.event_id in pending, "ledger.tail_reference")
        for name in pending:
            event = _decode(event_bytes[name])
            _require(canonical_event_bytes(event) == event_bytes[name] and
                     event["event_id"] == name and event["previous_hash"] == previous,
                     "ledger.tail_event")
        return (LedgerSnapshot(tuple(history), previous, tuple(sorted(pending))),
                event_bytes, receipts, raw_head)

    @staticmethod
    def _index_event(
        record: dict, index: int, previous: str | None, event_bytes: dict[str, bytes],
    ) -> tuple[dict, EventRef]:
        _fields(record, {"schema_version", "sequence", "event_ref", "event_bytes", "previous_hash"},
                "sequence.fields")
        _require(record["schema_version"] == "shadow-zoo-ledger-sequence-v1" and
                 type(record["sequence"]) is int and record["sequence"] == index and
                 record["previous_hash"] == previous, "sequence.parent")
        _fields(record["event_ref"], {"event_id", "sha256"}, "sequence.event_ref")
        reference = EventRef(**record["event_ref"])
        _require(reference.event_id in event_bytes, "sequence.missing_event")
        content = event_bytes[reference.event_id]
        _require(type(record["event_bytes"]) is int and record["event_bytes"] == len(content) and
                 hashlib.sha256(content).hexdigest() == reference.sha256, "sequence.hash")
        event = _decode(content)
        _require(canonical_event_bytes(event) == content and
                 event["event_id"] == reference.event_id and event["previous_hash"] == previous,
                 "sequence.event")
        return event, reference

    def inspect(self) -> LedgerSnapshot:
        _no_symlinks(self.root)
        if not self.root.exists():
            return LedgerSnapshot((), None, ())
        if not (self.root / ".writer.lock").exists():
            _require(not any(self.root.iterdir()), "ledger.missing_lock")
            return LedgerSnapshot((), None, ())
        with self._lock(create=False):
            snapshot, _, _, _ = self._scan()
            return snapshot

    def read_committed(self) -> tuple[dict, ...]:
        snapshot = self.inspect()
        if snapshot.pending_event_ids:
            raise UncommittedTail("ledger.uncommitted_tail")
        return snapshot.events

    def _write_head(self, head: dict, previous_bytes: bytes | None) -> None:
        path = self.root / "head.json"
        actual = _read(path) if path.exists() or path.is_symlink() else None
        _require(actual == previous_bytes, "head.changed_during_commit")
        fd, name = tempfile.mkstemp(prefix=".head.", dir=self.root)
        temporary = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(artifacts.json_bytes(head))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            _fsync_dir(self.root)
        finally:
            temporary.unlink(missing_ok=True)

    def append_event(
        self, envelope: dict, *, expected_head: str | None, recover_uncommitted: bool = False,
    ) -> CommitReceipt:
        content = canonical_event_bytes(envelope)
        event = _decode(content)
        if expected_head is not None:
            _sha(expected_head, "append.expected_head")
        _require(type(recover_uncommitted) is bool, "append.recover_uncommitted")
        with self._lock(create=True):
            self._initialize()
            snapshot, event_bytes, receipts, raw_head = self._scan()
            name = event["event_id"]
            if name in receipts:
                _require(event_bytes[name] == content, "append.event_id_conflict")
                return receipts[name]  # Before stale parent/phase and valid pending-tail rejection.
            if snapshot.head != expected_head:
                raise HeadConflict("append.expected_head")
            _require(event["previous_hash"] == snapshot.head, "append.previous_hash")
            if snapshot.pending_event_ids:
                if not recover_uncommitted:
                    raise UncommittedTail("append.uncommitted_tail")
                _require(snapshot.pending_event_ids == (name,) and event_bytes[name] == content,
                         "append.recovery_conflict")
            self._validate(list(snapshot.events), event)
            index = len(snapshot.events) + 1
            reference = EventRef(name, hashlib.sha256(content).hexdigest())
            record = {"schema_version": "shadow-zoo-ledger-sequence-v1", "sequence": index,
                      "event_ref": reference.as_dict(), "event_bytes": len(content),
                      "previous_hash": snapshot.head}
            artifacts.publish(self.root / "events" / f"{name}.json", content)
            artifacts.publish(self.root / "sequence" / f"{index:020d}.json",
                              artifacts.json_bytes(record))
            head = {"schema_version": "shadow-zoo-ledger-head-v1", "sequence": index,
                    "event_ref": reference.as_dict(), "event_bytes": len(content)}
            self._write_head(head, raw_head)
            return CommitReceipt(index, reference, reference.sha256)


def _target(history: tuple[dict, ...], reference: dict, kind: str) -> dict:
    _fields(reference, {"event_id", "sha256"}, "domain.event_ref")
    ref = EventRef(**reference)
    matches = [e for e in history if e["event_id"] == ref.event_id]
    _require(len(matches) == 1 and matches[0]["event_type"] == kind and
             event_digest(matches[0]) == ref.sha256, "domain.reference_target")
    return matches[0]


def _artifact(reference: dict, roots: Mapping[str, Path]) -> bytes:
    _fields(reference, {"root_id", "artifact"}, "artifact_ref.fields")
    _id(reference["root_id"], "artifact_ref.root_id")
    _require(reference["root_id"] in roots, "artifact_ref.unregistered_root")
    leaf = reference["artifact"]
    _fields(leaf, {"path", "sha256", "bytes"}, "artifact_ref.artifact")
    _text(leaf["path"], "artifact_ref.path")
    path = PurePosixPath(leaf["path"])
    _require(not path.is_absolute() and ".." not in path.parts and
             path.as_posix() == leaf["path"] and path.parts and "\\" not in leaf["path"],
             "artifact_ref.path")
    _sha(leaf["sha256"], "artifact_ref.sha256")
    _require(type(leaf["bytes"]) is int and 0 <= leaf["bytes"] < 2**53, "artifact_ref.bytes")
    root = Path(roots[reference["root_id"]]).absolute()
    _no_symlinks(root / path)
    artifacts.verify(root, [leaf])
    content = _read(root / path)
    _require(len(content) == leaf["bytes"] and
             hashlib.sha256(content).hexdigest() == leaf["sha256"], "artifact_ref.changed_bytes")
    return content


def _tags(value: object) -> None:
    _require(type(value) is list and all(type(s) is str and s.strip() for s in value) and
             len(set(value)) == len(value), "decision.purpose_tags")


def _resolved_fields(payload: dict) -> None:
    _sha(payload["before_config_sha256"], "decision.before_config_sha256")
    _sha(payload["after_config_sha256"], "decision.after_config_sha256")
    _text(payload["reason"], "decision.reason")
    _tags(payload["purpose_tags"])
    _require(bool(payload["purpose_tags"]), "decision.purpose_tags")


def _resolution(history: tuple[dict, ...], decision: dict) -> dict | None:
    reference = {"event_id": decision["event_id"], "sha256": event_digest(decision)}
    matches = [e for e in history if e["event_type"] == "decision_resolution" and
               e["payload"]["decision_ref"] == reference]
    _require(len(matches) <= 1, "decision.competing_resolution")
    return matches[0] if matches else None


def _validate_a05(history: tuple[dict, ...], event: dict, roots: Mapping[str, Path]) -> None:
    kind, payload = event["event_type"], event["payload"]
    common = {"schema_version", "previous_event_hash"}
    fields = {
        "exposure": {"artifact_sha256", "artifact_ref", "granularity", "role", "corpus",
                     "observed_at_utc", "purpose", "import_record"},
        "decision_record": {"decision_id", "status", "before_config_sha256",
                            "after_config_sha256", "reason", "purpose_tags", "supersedes"},
        "decision_resolution": {"decision_ref", "before_config_sha256", "after_config_sha256",
                                "reason", "purpose_tags"},
        "exposure_decision_link": {"exposure_ref", "decision_ref", "supersedes",
                                   "correction_reason"},
        "config_application": {"decision_ref", "resolution_ref", "before_config_ref",
                               "after_config_ref"},
    }
    _require(kind in fields, "domain.event_type")
    _fields(payload, common | fields[kind], "domain.payload_fields")
    _require(payload["schema_version"] == A05_SCHEMA, "domain.schema_version")
    _require(payload["previous_event_hash"] == event["previous_hash"], "domain.previous_alias")
    if kind == "exposure":
        _sha(payload["artifact_sha256"], "exposure.artifact_sha256")
        _require(payload["granularity"] in ("schema", "prediction", "label", "aggregate",
                 "summary", "ranking", "plot", "failure_log", "opening_record"),
                 "exposure.granularity")
        _text(payload["role"], "exposure.role")
        _text(payload["purpose"], "exposure.purpose")
        if payload["observed_at_utc"] is not None:
            _time(payload["observed_at_utc"], "exposure.observed_at_utc")
        corpus = payload["corpus"]
        _fields(corpus, {"corpus_id", "source_family", "revision", "unknown_reasons"},
                "exposure.corpus")
        missing = {key for key in ("corpus_id", "source_family", "revision")
                   if corpus[key] is None}
        _require(type(corpus["unknown_reasons"]) is dict and
                 set(corpus["unknown_reasons"]) == missing, "exposure.corpus.unknown_reasons")
        for key in ("corpus_id", "source_family", "revision"):
            _text(corpus["unknown_reasons"][key] if key in missing else corpus[key],
                  "exposure.corpus.value")
        reference = payload["artifact_ref"]
        if reference is not None:
            content = _artifact(reference, roots)
            _require(hashlib.sha256(content).hexdigest() == payload["artifact_sha256"],
                     "exposure.artifact_hash")
        else:
            _require(event["origin"] != "machine", "exposure.machine_requires_artifact")
        imported = payload["import_record"]
        if imported is not None:
            _fields(imported, {"kind", "first_opened_at_utc", "meaning"}, "exposure.import")
            _require(imported["kind"] == "confirmation_opening" and
                     imported["meaning"] == "runner_opening_only" and
                     payload["observed_at_utc"] is None and reference is not None and
                     event["origin"] == "machine", "exposure.import")
            _time(imported["first_opened_at_utc"], "exposure.runner_opened_at_utc")
            original = _opening_json(content)
            _require(original.get("first_opened_at_utc") == imported["first_opened_at_utc"],
                     "exposure.runner_timestamp")
    elif kind == "decision_record":
        _id(payload["decision_id"], "decision.decision_id")
        _require(not any(e["event_type"] == kind and
                         e["payload"]["decision_id"] == payload["decision_id"] for e in history),
                 "decision.duplicate_decision_id")
        _require(payload["status"] in ("pending", "resolved"), "decision.status")
        _sha(payload["before_config_sha256"], "decision.before_config_sha256")
        _tags(payload["purpose_tags"])
        if payload["status"] == "pending":
            _require(payload["after_config_sha256"] is None, "decision.pending_after")
            if payload["reason"] is not None:
                _text(payload["reason"], "decision.reason")
        else:
            _resolved_fields(payload)
        if payload["supersedes"] is not None:
            _target(history, payload["supersedes"], "decision_record")
    elif kind == "decision_resolution":
        decision = _target(history, payload["decision_ref"], "decision_record")
        _require(decision["payload"]["status"] == "pending" and
                 _resolution(history, decision) is None, "decision.competing_resolution")
        _resolved_fields(payload)
        _require(payload["before_config_sha256"] == decision["payload"]["before_config_sha256"],
                 "decision.resolution_before")
    elif kind == "exposure_decision_link":
        _target(history, payload["exposure_ref"], "exposure")
        _target(history, payload["decision_ref"], "decision_record")
        if payload["supersedes"] is None:
            _require(payload["correction_reason"] is None, "link.correction_reason")
        else:
            _target(history, payload["supersedes"], "exposure_decision_link")
            _text(payload["correction_reason"], "link.correction_reason")
            _require(not any(e["event_type"] == kind and
                             e["payload"]["supersedes"] == payload["supersedes"]
                             for e in history), "link.competing_correction")
    elif kind == "config_application":
        decision = _target(history, payload["decision_ref"], "decision_record")
        resolved = decision["payload"]
        if resolved["status"] == "pending":
            _require(payload["resolution_ref"] is not None, "application.pending_decision")
            resolution = _target(history, payload["resolution_ref"], "decision_resolution")
            _require(resolution == _resolution(history, decision), "application.resolution")
            resolved = resolution["payload"]
        else:
            _require(payload["resolution_ref"] is None, "application.unexpected_resolution")
        for before_after in ("before", "after"):
            content = _artifact(payload[f"{before_after}_config_ref"], roots)
            _require(hashlib.sha256(content).hexdigest() ==
                     resolved[f"{before_after}_config_sha256"], "application.config_hash")


def exposure_validators(artifact_roots: Mapping[str, Path]) -> dict[str, EventValidator]:
    """Explicit A05 registry; merge other domain callbacks into the SAME writer."""
    roots = dict(artifact_roots)

    def validate(history: tuple[dict, ...], event: dict) -> None:
        _validate_a05(history, event, roots)

    return {kind: validate for kind in A05_TYPES}


def exposure_statuses(events: tuple[dict, ...]) -> list[dict]:
    """Pure view over already validated committed envelopes, with per-link history.

    This helper neither verifies artifacts nor grants permissions. EventLedger is
    the verified read boundary. A caller supplying self-reported envelopes obtains
    only a projection of those declarations, not evidence of unobserved accesses.
    """
    links = [e for e in events if e["event_type"] == "exposure_decision_link"]
    applications = [e for e in events if e["event_type"] == "config_application"]
    result = []
    for exposure in (e for e in events if e["event_type"] == "exposure"):
        reference = {"event_id": exposure["event_id"], "sha256": event_digest(exposure)}
        rows = []
        for link in links:
            if link["payload"]["exposure_ref"] != reference:
                continue
            own_ref = {"event_id": link["event_id"], "sha256": event_digest(link)}
            corrected_by = [e["event_id"] for e in links if e["payload"]["supersedes"] == own_ref]
            decision_ref = link["payload"]["decision_ref"]
            decision = _target(events, decision_ref, "decision_record")
            resolution = _resolution(events, decision)
            applied = [e["event_id"] for e in applications
                       if e["payload"]["decision_ref"] == decision_ref]
            status = ("applied" if applied else "linked_resolved"
                      if decision["payload"]["status"] == "resolved" or resolution
                      else "linked_pending")
            rows.append({"link_ref": own_ref, "decision_ref": copy.deepcopy(decision_ref),
                         "status": status, "active": not corrected_by,
                         "superseded_by": corrected_by, "applications": applied,
                         "resolution_ref": None if resolution is None else
                         {"event_id": resolution["event_id"], "sha256": event_digest(resolution)}})
        result.append({"exposure_ref": reference, "unlinked": not any(r["active"] for r in rows),
                       "origin": exposure["origin"], "actor": exposure["actor"],
                       "observed_at_utc": exposure["payload"]["observed_at_utc"], "links": rows})
    return result


def _opening_json(content: bytes) -> dict:
    def pairs(items):
        result = {}
        for key, value in items:
            _require(key not in result, "opening.duplicate_key")
            result[key] = value
        return result

    try:
        value = json.loads(content, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        raise LedgerError("opening.json") from None
    value = _plain(value)
    _require(type(value) is dict and {"prediction", "calibration", "first_opened_at_utc"}
             <= set(value), "opening.fields")
    _time(value["first_opened_at_utc"], "opening.first_opened_at_utc")
    for name in ("prediction", "calibration"):
        reference = value[name]
        _fields(reference, {"path", "sha256", "bytes"}, "opening.reference_fields")
        _text(reference["path"], "opening.reference_path")
        path = PurePosixPath(reference["path"])
        _require(not path.is_absolute() and ".." not in path.parts and path.parts and
                 path.as_posix() == reference["path"] and "\\" not in reference["path"],
                 "opening.reference_path")
        _sha(reference["sha256"], "opening.reference_sha256")
        _require(type(reference["bytes"]) is int and 0 <= reference["bytes"] < 2**53,
                 "opening.reference_bytes")
    return value


class ExposureLedger(EventLedger):
    """A05 restricted profile and domain adapter over the common storage engine."""

    def __init__(
        self, root: Path, *, artifact_roots: Mapping[str, Path], writer_id: str | None,
        profile: str = "single_writer", extensions: Mapping[str, EventValidator] | None = None,
    ) -> None:
        self.artifact_roots = {key: Path(path).absolute() for key, path in artifact_roots.items()}
        ledger_root = Path(root).absolute().resolve()
        for key, path in self.artifact_roots.items():
            _id(key, "artifact_roots.id")
            _no_symlinks(path)
            path = path.resolve()
            _require(not ledger_root.is_relative_to(path) and
                     not path.is_relative_to(ledger_root), "ledger.separate_artifact_root")
        validators = exposure_validators(self.artifact_roots)
        extensions = {} if extensions is None else dict(extensions)
        _require(not set(extensions) & set(validators), "ledger.override_domain_validator")
        super().__init__(root, validators={**validators, **extensions}, profile=profile,
                         writer_id=writer_id)

    def statuses(self) -> list[dict]:
        return exposure_statuses(self.read_committed())

    def import_confirmation_opening(
        self, *, event_id: str, opening_ref: dict, corpus: dict, actor: str | None,
        recorded_at_utc: str, expected_head: str | None,
    ) -> CommitReceipt:
        """Read exactly the opening bytes; do not follow prediction/calibration/truth."""
        content = _artifact(opening_ref, self.artifact_roots)
        opening = _opening_json(content)
        event = {"schema_version": EVENT_SCHEMA, "event_id": event_id, "event_type": "exposure",
                 "actor": actor, "origin": "machine", "previous_hash": expected_head,
                 "recorded_at_utc": recorded_at_utc,
                 "payload": {"schema_version": A05_SCHEMA, "previous_event_hash": expected_head,
                             "artifact_sha256": hashlib.sha256(content).hexdigest(),
                             "artifact_ref": copy.deepcopy(opening_ref),
                             "granularity": "opening_record",
                             "role": "confirmation", "corpus": copy.deepcopy(corpus),
                             "observed_at_utc": None, "purpose": "Import original runner opening",
                             "import_record": {"kind": "confirmation_opening",
                                               "first_opened_at_utc":
                                               opening["first_opened_at_utc"],
                                               "meaning": "runner_opening_only"}}}
        return self.append_event(event, expected_head=expected_head)
