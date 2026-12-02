"""Literal A05 transitions and real private filesystem/CAS failure fixtures."""

import copy
import hashlib
import multiprocessing
import os
from pathlib import Path

import pytest

from shadow_zoo import artifacts
from shadow_zoo.exposure_ledger import (
    A05_SCHEMA,
    EVENT_SCHEMA,
    EventLedger,
    ExposureLedger,
    HeadConflict,
    LedgerError,
    UncommittedTail,
    canonical_event_bytes,
    event_digest,
)

TIME = "2026-10-19T00:00:00Z"
CORPUS = {"corpus_id": None, "source_family": None, "revision": None,
          "unknown_reasons": {"corpus_id": "fixture unknown", "source_family": "fixture unknown",
                              "revision": "fixture unknown"}}


def envelope(name, kind, payload, parent=None, *, origin="self_report", actor=None):
    return {"schema_version": EVENT_SCHEMA, "event_id": name, "event_type": kind,
            "actor": actor, "origin": origin, "previous_hash": parent,
            "recorded_at_utc": TIME, "payload": payload}


def event(name, kind, payload, parent=None, **kwargs):
    return envelope(name, kind, {"schema_version": A05_SCHEMA, "previous_event_hash": parent,
                                **payload}, parent, **kwargs)


def exposure(name="E1", parent=None, **changes):
    payload = {"artifact_sha256": "a" * 64, "artifact_ref": None, "granularity": "label",
               "role": "confirmation", "corpus": copy.deepcopy(CORPUS),
               "observed_at_utc": None, "purpose": "Synthetic self-reported observation",
               "import_record": None, **changes}
    return event(name, "exposure", payload, parent)


def decision(before, after, parent, name="D1", *, pending=False, supersedes=None):
    return event(name, "decision_record", {"decision_id": name, "status": "pending" if pending
                 else "resolved", "before_config_sha256": before, "after_config_sha256": None
                 if pending else after, "reason": None if pending else "Fixture redesign",
                 "purpose_tags": [] if pending else ["development_adaptation"],
                 "supersedes": supersedes}, parent)


def link(eref, dref, parent, name="L1", *, supersedes=None):
    return event(name, "exposure_decision_link", {"exposure_ref": eref, "decision_ref": dref,
                 "supersedes": supersedes, "correction_reason": "Correct fixture link"
                 if supersedes else None}, parent)


def resolution(dref, before, after, parent, name="R2"):
    return event(name, "decision_resolution", {"decision_ref": dref,
                 "before_config_sha256": before, "after_config_sha256": after,
                 "reason": "Fixture resolved", "purpose_tags": ["new_batch"]}, parent)


def application(dref, before, after, parent, name="A1", rref=None):
    return event(name, "config_application", {"decision_ref": dref, "resolution_ref": rref,
                 "before_config_ref": before, "after_config_ref": after}, parent)


def put(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return {"root_id": "inputs", "artifact": {"path": name,
            "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}}


@pytest.fixture
def setup(tmp_path):
    inputs = tmp_path / "inputs"
    before = put(inputs, "config-v1.json", b'{"config":1}\n')
    after = put(inputs, "config-v2.json", b'{"config":2}\n')
    ledger = ExposureLedger(tmp_path / "ledger", artifact_roots={"inputs": inputs},
                            writer_id="fixture-writer")
    return ledger, inputs, before, after


def stored(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*.json")
            if p.name != "head.json"}


def append(ledger, item):
    return ledger.append_event(item, expected_head=item["previous_hash"])


def test_first_unlinked_then_resolved_link_and_actual_config_application(setup):
    ledger, inputs, before, after = setup
    original_inputs = stored(inputs)
    e = append(ledger, exposure())
    assert ledger.statuses()[0]["unlinked"]
    immutable_e = stored(ledger.root)
    d = append(ledger, decision(before["artifact"]["sha256"], after["artifact"]["sha256"], e.head))
    link_receipt = append(ledger, link(e.event_ref.as_dict(), d.event_ref.as_dict(), d.head))
    immutable_eld = stored(ledger.root)
    assert ledger.statuses()[0]["links"][0]["status"] == "linked_resolved"
    append(ledger, application(d.event_ref.as_dict(), before, after, link_receipt.head))
    assert ledger.statuses()[0]["links"][0]["status"] == "applied"
    assert all(stored(ledger.root)[p] == content for p, content in immutable_e.items())
    assert all(stored(ledger.root)[p] == content for p, content in immutable_eld.items())
    assert stored(inputs) == original_inputs
    assert (ledger.root / "events/E1.json").read_bytes() == canonical_event_bytes(exposure())


def test_pending_link_rejects_application_then_resolution_preserves_old_bytes(setup):
    ledger, _, before, after = setup
    e = append(ledger, exposure("E2"))
    d = append(ledger, decision(before["artifact"]["sha256"], None, e.head, "D2", pending=True))
    link_receipt = append(ledger, link(e.event_ref.as_dict(), d.event_ref.as_dict(), d.head, "L2"))
    assert ledger.statuses()[0]["links"][0]["status"] == "linked_pending"
    old = stored(ledger.root)
    with pytest.raises(LedgerError, match="pending_decision"):
        append(ledger, application(d.event_ref.as_dict(), before, after, link_receipt.head, "bad"))
    assert stored(ledger.root) == old
    assert not (ledger.root / "events/bad.json").exists()
    resolved = append(ledger, resolution(d.event_ref.as_dict(), before["artifact"]["sha256"],
                                        after["artifact"]["sha256"], link_receipt.head))
    assert ledger.statuses()[0]["links"][0]["status"] == "linked_resolved"
    append(ledger, application(d.event_ref.as_dict(), before, after, resolved.head, "A2",
                               resolved.event_ref.as_dict()))
    assert ledger.statuses()[0]["links"][0]["status"] == "applied"
    assert all(stored(ledger.root)[p] == content for p, content in old.items())
    with pytest.raises(LedgerError, match="competing_resolution"):
        append(ledger, resolution(d.event_ref.as_dict(), before["artifact"]["sha256"],
                                  after["artifact"]["sha256"], ledger.inspect().head, "R2b"))


def test_many_decisions_per_exposure_and_superseding_links_keep_history(setup):
    ledger, _, before, after = setup
    e = append(ledger, exposure())
    d1 = append(ledger, decision(before["artifact"]["sha256"], None, e.head, pending=True))
    l1 = append(ledger, link(e.event_ref.as_dict(), d1.event_ref.as_dict(), d1.head))
    d2 = append(ledger, decision(before["artifact"]["sha256"], after["artifact"]["sha256"],
                                l1.head, "D2", supersedes=d1.event_ref.as_dict()))
    l2 = append(ledger, link(e.event_ref.as_dict(), d2.event_ref.as_dict(), d2.head, "L2"))
    rows = ledger.statuses()[0]["links"]
    assert [r["status"] for r in rows] == ["linked_pending", "linked_resolved"]
    old = stored(ledger.root)
    correction = append(ledger, link(e.event_ref.as_dict(), d2.event_ref.as_dict(), l2.head, "L3",
                                     supersedes=l1.event_ref.as_dict()))
    rows = ledger.statuses()[0]["links"]
    assert rows[0]["active"] is False and rows[0]["superseded_by"] == ["L3"]
    assert rows[1]["active"] and rows[2]["active"]
    assert all(stored(ledger.root)[p] == content for p, content in old.items())
    with pytest.raises(LedgerError, match="competing_correction"):
        append(ledger, link(e.event_ref.as_dict(), d2.event_ref.as_dict(), correction.head, "L4",
                             supersedes=l1.event_ref.as_dict()))
    e2 = append(ledger, exposure("E2", correction.head))
    append(ledger, link(e2.event_ref.as_dict(), d2.event_ref.as_dict(), e2.head, "L5"))
    assert len(ledger.statuses()) == 2  # One decision may link to multiple exposures too.


@pytest.mark.parametrize("failure", [
    "missing_exposure", "missing_decision", "bad_hash", "wrong_kind",
])
def test_invalid_link_is_rejected_before_publish(setup, failure):
    ledger, _, before, after = setup
    e = append(ledger, exposure())
    d = append(ledger, decision(before["artifact"]["sha256"], after["artifact"]["sha256"], e.head))
    eref, dref = e.event_ref.as_dict(), d.event_ref.as_dict()
    if failure == "missing_exposure":
        eref["event_id"] = "not-registered"
    elif failure == "missing_decision":
        dref["event_id"] = "not-registered"
    elif failure == "bad_hash":
        dref["sha256"] = "0" * 64
    else:
        dref = e.event_ref.as_dict()
    old, head = stored(ledger.root), ledger.inspect().head
    with pytest.raises(LedgerError):
        append(ledger, link(eref, dref, head, "BAD"))
    assert stored(ledger.root) == old and ledger.inspect().head == head
    assert not (ledger.root / "events/BAD.json").exists()


def test_wrong_actual_config_hash_and_mutation_do_not_apply(setup):
    ledger, inputs, before, after = setup
    e = append(ledger, exposure())
    d = append(ledger, decision(before["artifact"]["sha256"], after["artifact"]["sha256"], e.head))
    wrong = put(inputs, "wrong.json", b'{"config":3}\n')
    for a, z in [(before, wrong), (wrong, after)]:
        with pytest.raises(LedgerError, match="config_hash"):
            append(ledger, application(d.event_ref.as_dict(), a, z, d.head, "BAD"))
    (inputs / "config-v2.json").write_bytes(b"tampered")
    with pytest.raises(ValueError):
        append(ledger, application(d.event_ref.as_dict(), before, after, d.head, "BAD"))
    assert not (ledger.root / "events/BAD.json").exists()


def test_origins_unknown_and_granularity_do_not_invent_viewing(setup):
    ledger, inputs, _, _ = setup
    for i, granularity in enumerate(["schema", "prediction", "label", "aggregate"]):
        item = exposure(f"E{i}", ledger.inspect().head, granularity=granularity)
        item["origin"] = "unknown" if i == 0 else "self_report"
        append(ledger, item)
    rows = ledger.statuses()
    assert all(r["unlinked"] and r["observed_at_utc"] is None and r["actor"] is None for r in rows)
    assert rows[0]["origin"] == "unknown" and rows[1]["origin"] == "self_report"
    actual = put(inputs, "summary.txt", b"synthetic summary only")
    item = exposure("actual", ledger.inspect().head, artifact_ref=actual,
                    artifact_sha256=actual["artifact"]["sha256"])
    append(ledger, item)
    assert ledger.statuses()[-1]["origin"] == "self_report"
    item = exposure("bad", ledger.inspect().head)
    item["origin"] = "machine"
    with pytest.raises(LedgerError, match="machine_requires_artifact"):
        append(ledger, item)


def test_original_opening_import_reads_no_referenced_prediction_or_truth(setup, monkeypatch):
    ledger, inputs, _, _ = setup
    raw = (b'{ "first_opened_at_utc":"2026-10-18T01:02:03+00:00",\n'
           b'"prediction":{"path":"prediction.json","sha256":"' + b'b' * 64 +
           b'","bytes":1},"calibration":{"path":"truth.json","sha256":"' + b'c' * 64 +
           b'","bytes":1} }')
    reference = put(inputs, "opening.json", raw)
    put(inputs, "truth.json", b"private sentinel")
    original_open = Path.open

    def guarded(path, *args, **kwargs):
        if path.parent == inputs:
            assert path.name == "opening.json"
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", guarded)
        receipt = ledger.import_confirmation_opening(event_id="imported", opening_ref=reference,
            corpus=CORPUS, actor="runner-declaration", recorded_at_utc=TIME, expected_head=None)
        imported = ledger.read_committed()[0]
    assert imported["payload"]["observed_at_utc"] is None
    assert imported["payload"]["import_record"]["meaning"] == "runner_opening_only"
    original_stamp = imported["payload"]["import_record"]["first_opened_at_utc"]
    assert original_stamp == "2026-10-18T01:02:03+00:00"
    assert imported["payload"]["artifact_sha256"] == hashlib.sha256(raw).hexdigest()
    assert imported["payload"]["granularity"] == "opening_record"
    assert (inputs / "opening.json").read_bytes() == raw
    assert receipt.head == event_digest(imported)


def test_idempotent_replay_before_stale_head_or_domain_phase_and_no_retroactive_field(setup):
    ledger, _, _, _ = setup
    item = exposure()
    first = append(ledger, item)
    append(ledger, exposure("E2", first.head))
    before, head = stored(ledger.root), ledger.inspect().head
    assert ledger.append_event(item, expected_head=None) == first
    assert stored(ledger.root) == before and ledger.inspect().head == head
    changed = copy.deepcopy(item)
    changed["payload"]["purpose"] = "different"
    with pytest.raises(LedgerError, match="event_id_conflict"):
        ledger.append_event(changed, expected_head=None)
    changed = exposure("new", head)
    changed["payload"]["decision_id"] = "retroactive"
    with pytest.raises(LedgerError, match="payload_fields"):
        append(ledger, changed)
    assert stored(ledger.root) == before


def _accept(history, candidate):
    assert candidate["event_type"] == "hypothesis_transition"


def test_generic_registry_interleaves_global_other_kind_without_second_chain(setup):
    old, inputs, before, after = setup
    ledger = ExposureLedger(old.root, artifact_roots={"inputs": inputs}, writer_id="fixture-writer",
                            extensions={"hypothesis_transition": _accept})
    e = append(ledger, exposure())
    transition = envelope("T1", "hypothesis_transition", {"fixture": "not-U01-controller"}, e.head)
    t = append(ledger, transition)
    d = append(ledger, decision(before["artifact"]["sha256"], after["artifact"]["sha256"], t.head))
    assert [e["event_id"] for e in ledger.read_committed()] == ["E1", "T1", "D1"]
    assert ledger.inspect().head == d.head and t.sequence == 2
    assert ledger.append_event(exposure(), expected_head=None) == e
    with pytest.raises(HeadConflict):
        append(ledger, exposure("stale", e.head))
    with pytest.raises(LedgerError, match="unregistered_type"):
        old.read_committed()


@pytest.mark.parametrize("interruption", ["event", "index", "head_after_replace"])
def test_interrupted_commit_is_explicit_and_exact_recovery_is_idempotent(setup, monkeypatch,
                                                                       interruption):
    ledger, _, _, _ = setup
    e = append(ledger, exposure())
    candidate = exposure("E2", e.head)
    old = stored(ledger.root)
    original_publish = artifacts.publish
    original_head = ledger._write_head

    def publish(path, content):
        original_publish(path, content)
        if (interruption == "event" and path.parent.name == "events") or (
            interruption == "index" and path.parent.name == "sequence"
        ):
            raise RuntimeError("fixture interruption")

    def head(value, previous):
        original_head(value, previous)
        raise RuntimeError("fixture interruption")

    with monkeypatch.context() as patch:
        if interruption == "head_after_replace":
            patch.setattr(ledger, "_write_head", head)
        else:
            patch.setattr(artifacts, "publish", publish)
        with pytest.raises(RuntimeError, match="fixture interruption"):
            append(ledger, candidate)
    if interruption == "head_after_replace":
        assert ledger.inspect().head == event_digest(candidate)
        receipt = ledger.append_event(candidate, expected_head=e.head)
    else:
        assert ledger.inspect().head == e.head and ledger.inspect().pending_event_ids == ("E2",)
        assert ledger.append_event(exposure(), expected_head=None) == e  # Old-ID beats valid tail.
        with pytest.raises(UncommittedTail):
            ledger.read_committed()
        with pytest.raises(UncommittedTail):
            append(ledger, candidate)
        with pytest.raises(LedgerError, match="recovery_conflict"):
            ledger.append_event(exposure("different", e.head), expected_head=e.head,
                                recover_uncommitted=True)
        receipt = ledger.append_event(candidate, expected_head=e.head, recover_uncommitted=True)
    assert receipt.sequence == 2 and receipt.head == event_digest(candidate)
    assert len(ledger.read_committed()) == 2
    assert all(stored(ledger.root)[p] == content for p, content in old.items())


@pytest.mark.parametrize("corrupt", ["event", "missing_sequence", "previous_hash", "head_rollback"])
def test_corrupt_chain_or_rollback_never_silently_rewrites_storage(setup, corrupt):
    ledger, _, _, _ = setup
    e = append(ledger, exposure())
    old_head = (ledger.root / "head.json").read_bytes()
    second = append(ledger, exposure("E2", e.head))
    if corrupt == "event":
        (ledger.root / "events/E1.json").write_bytes(b"{}\n")
    elif corrupt == "missing_sequence":
        (ledger.root / "sequence/00000000000000000001.json").unlink()
    elif corrupt == "previous_hash":
        path = ledger.root / "sequence/00000000000000000002.json"
        value = artifacts.read_json(path)
        value["previous_hash"] = "0" * 64
        path.write_bytes(artifacts.json_bytes(value))
    else:
        (ledger.root / "head.json").write_bytes(old_head)
    old = stored(ledger.root)
    with pytest.raises((LedgerError, UncommittedTail)):
        ledger.read_committed()
    with pytest.raises(LedgerError):
        ledger.append_event(exposure("E3", second.head), expected_head=second.head)
    assert stored(ledger.root) == old


def _race_worker(root, item, barrier, queue):
    ledger = EventLedger(Path(root), validators={"hypothesis_transition": _accept})
    barrier.wait()
    try:
        queue.put(("ok", ledger.append_event(item, expected_head=None).sequence))
    except HeadConflict:
        queue.put(("conflict", None))


def test_concurrent_writers_share_one_CAS_and_loser_publishes_no_leaf(tmp_path):
    context = multiprocessing.get_context("fork")
    barrier, queue = context.Barrier(2), context.Queue()
    root = tmp_path / "cas"
    candidates = [envelope(f"T{i}", "hypothesis_transition", {"fixture": i}) for i in range(2)]
    children = [context.Process(target=_race_worker, args=(str(root), item, barrier, queue))
                for item in candidates]
    for child in children:
        child.start()
    for child in children:
        child.join(timeout=10)
        if child.is_alive():
            child.terminate()
            child.join()
            pytest.fail("CAS fixture child exceeded its bounded wait")
        assert child.exitcode == 0
    results = [queue.get(timeout=2) for _ in children]
    assert sorted(r[0] for r in results) == ["conflict", "ok"]
    ledger = EventLedger(root, validators={"hypothesis_transition": _accept})
    assert len(ledger.read_committed()) == 1
    assert len(list((root / "events").glob("*.json"))) == 1
    assert len(list((root / "sequence").glob("*.json"))) == 1


def test_single_writer_profile_unknown_fields_symlinks_and_duplicate_JSON(setup, tmp_path):
    ledger, inputs, _, _ = setup
    first = append(ledger, exposure())
    other = ExposureLedger(ledger.root, artifact_roots={"inputs": inputs}, writer_id="different")
    with pytest.raises(LedgerError, match="metadata"):
        other.append_event(exposure("E2", first.head), expected_head=first.head)
    item = exposure("E2", first.head)
    item["unknown"] = 1
    with pytest.raises(LedgerError, match="fields"):
        append(ledger, item)
    linked = tmp_path / "linked"
    linked.symlink_to(ledger.root, target_is_directory=True)
    with pytest.raises(LedgerError, match="symlink"):
        EventLedger(linked, validators={})
    path = ledger.root / "head.json"
    head = path.read_bytes()
    path.write_bytes(head.replace(b'"sequence": 1', b'"sequence": 1, "sequence": 1'))
    with pytest.raises(LedgerError):
        ledger.read_committed()


def test_plain_JSON_types_signed_zero_timestamp_and_parent_alias(setup):
    ledger, _, _, _ = setup
    raw = envelope("T", "hypothesis_transition", {"x": -0.0})
    normalized = envelope("T", "hypothesis_transition", {"x": 0.0})
    assert event_digest(raw) == event_digest(normalized)
    assert event_digest(envelope("T", "hypothesis_transition", {"x": 1})) != event_digest(
        envelope("T", "hypothesis_transition", {"x": 1.0}))
    for bad in [float("nan"), 2**53, object(), (1, 2)]:
        with pytest.raises(LedgerError):
            canonical_event_bytes(envelope("T", "hypothesis_transition", {"x": bad}))
    invalid = exposure()
    invalid["payload"]["previous_event_hash"] = "0" * 64
    with pytest.raises(LedgerError, match="previous_alias"):
        append(ledger, invalid)
    for stamp in ["2026-10-19", "2026-10-19T00:00:00+01:00", "2026-02-30T00:00:00Z"]:
        invalid = exposure()
        invalid["recorded_at_utc"] = stamp
        with pytest.raises(LedgerError):
            append(ledger, invalid)


def test_resolution_requires_pending_and_exact_before_then_application_exact_after(setup):
    ledger, inputs, before, after = setup
    d = append(ledger, decision(before["artifact"]["sha256"], None, None, "D2", pending=True))
    with pytest.raises(LedgerError, match="resolution_before"):
        append(ledger, resolution(d.event_ref.as_dict(), "f" * 64,
                                  after["artifact"]["sha256"], d.head, "bad-before"))
    r = append(ledger, resolution(d.event_ref.as_dict(), before["artifact"]["sha256"],
                                  after["artifact"]["sha256"], d.head))
    wrong = put(inputs, "wrong.json", b"wrong after config")
    with pytest.raises(LedgerError, match="config_hash"):
        append(ledger, application(d.event_ref.as_dict(), before, wrong, r.head, "wrong-after",
                                   r.event_ref.as_dict()))
    assert not (ledger.root / "events/wrong-after.json").exists()
    with pytest.raises(LedgerError, match="competing_resolution"):
        append(ledger, resolution(d.event_ref.as_dict(), before["artifact"]["sha256"],
                                  after["artifact"]["sha256"], r.head, "competing"))


def test_ref_paths_root_separation_and_parent_check_are_before_publication(setup, tmp_path):
    ledger, inputs, _, _ = setup
    with pytest.raises(LedgerError, match="separate_artifact_root"):
        ExposureLedger(inputs / "nested-ledger", artifact_roots={"inputs": inputs}, writer_id="w")
    first = append(ledger, exposure())
    candidate = exposure("wrong-parent")
    with pytest.raises(LedgerError, match="previous_hash"):
        ledger.append_event(candidate, expected_head=first.head)
    assert not (ledger.root / "events/wrong-parent.json").exists()
    for bad_path in ["../truth.json", "/absolute.json", "./config.json"]:
        reference = {"root_id": "inputs", "artifact": {"path": bad_path,
                     "sha256": "0" * 64, "bytes": 0}}
        candidate = exposure("unsafe", first.head, artifact_ref=reference,
                             artifact_sha256="0" * 64)
        with pytest.raises(LedgerError, match="artifact_ref.path"):
            append(ledger, candidate)
    target = tmp_path / "outside.txt"
    target.write_bytes(b"sentinel")
    (inputs / "symlink.txt").symlink_to(target)
    reference = {"root_id": "inputs", "artifact": {"path": "symlink.txt",
                 "sha256": hashlib.sha256(b"sentinel").hexdigest(), "bytes": 8}}
    with pytest.raises(LedgerError, match="symlink"):
        append(ledger, exposure("unsafe", first.head, artifact_ref=reference,
                                artifact_sha256=reference["artifact"]["sha256"]))
    assert not (ledger.root / "events/unsafe.json").exists()


def test_declared_pilot_role_is_preserved_without_silent_remapping(setup):
    ledger, _, _, _ = setup
    append(ledger, exposure(role="pilot"))
    assert ledger.read_committed()[0]["payload"]["role"] == "pilot"
    with pytest.raises(LedgerError, match="exposure.role"):
        append(ledger, exposure("empty-role", ledger.inspect().head, role=""))


def test_fifo_lock_is_rejected_before_any_blocking_open(setup, monkeypatch):
    ledger, _, _, _ = setup
    ledger.root.mkdir()
    os.mkfifo(ledger.root / ".writer.lock")
    original_open = os.open
    flags_seen = []

    def checked_open(path, flags, *args, **kwargs):
        if Path(path).name == ".writer.lock":
            assert flags & os.O_NONBLOCK
            flags_seen.append(flags)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", checked_open)
    with pytest.raises(LedgerError, match="ledger.lock"):
        ledger.inspect()
    with pytest.raises(LedgerError, match="ledger.lock"):
        ledger.read_committed()
    with pytest.raises(LedgerError, match="ledger.lock"):
        append(ledger, exposure())
    assert len(flags_seen) == 3


def test_root_replaced_by_dangling_symlink_is_rejected(setup):
    ledger, _, _, _ = setup
    ledger.root.symlink_to(ledger.root.parent / "missing-root", target_is_directory=True)
    assert not ledger.root.exists()
    with pytest.raises(LedgerError, match="path.symlink"):
        ledger.inspect()
    with pytest.raises(LedgerError, match="path.symlink"):
        ledger.read_committed()
