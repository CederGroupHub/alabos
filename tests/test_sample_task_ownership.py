"""Shared ownership lets a sibling task move a sample without taking it over."""

from unittest.mock import MagicMock

import pytest
from bson import ObjectId

from alab_management.lab_view import LabView
from alab_management.sample_task_ownership import (
    caller_may_move_shared_sample,
    release_sample_from_ending_task,
)
from alab_management.sample_view.sample import Sample


class _Tasks:
    def __init__(self, docs):
        self.docs = docs

    def find_one(self, query, projection=None):
        if "_id" in query and not isinstance(query["_id"], dict):
            return self.docs.get(query["_id"])
        excluded = None
        if isinstance(query.get("_id"), dict):
            excluded = query["_id"].get("$ne")
        sample_id = query.get("samples.sample_id")
        statuses = set(query.get("status", {}).get("$in", []))
        for doc in self.docs.values():
            if excluded is not None and doc["_id"] == excluded:
                continue
            if statuses and doc.get("status") not in statuses:
                continue
            if sample_id is not None and not any(
                entry.get("sample_id") == sample_id for entry in doc.get("samples") or []
            ):
                continue
            return doc
        return None


class _Samples:
    def __init__(self, doc):
        self.doc = doc
        self.updates = []

    def find_one(self, query, projection=None):
        if query.get("_id") == self.doc["_id"]:
            return dict(self.doc)
        return None

    def update_one(self, query, update):
        self.updates.append((query, update))
        if query.get("task_id") == self.doc.get("task_id") and query.get("_id") == self.doc["_id"]:
            self.doc["task_id"] = update["$set"]["task_id"]
            return MagicMock(matched_count=1)
        return MagicMock(matched_count=0)


def _install(monkeypatch, tasks, samples):
    def get_collection(name):
        if name == "tasks":
            return tasks
        if name == "samples":
            return samples
        raise AssertionError(name)

    monkeypatch.setattr(
        "alab_management.sample_task_ownership.get_collection", get_collection
    )


def _task(task_id, sample_id, status):
    return {
        "_id": task_id,
        "status": status,
        "samples": [{"name": "AppZr_459_9", "sample_id": sample_id}],
    }


def test_sibling_task_may_move_while_the_owner_is_live(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    returning = ObjectId()
    stranger = ObjectId()
    docs = {
        scan: _task(scan, sample_id, "REQUESTING_RESOURCES"),
        returning: _task(returning, sample_id, "RUNNING"),
        stranger: _task(stranger, ObjectId(), "RUNNING"),
    }
    _install(monkeypatch, _Tasks(docs), _Samples({"_id": sample_id, "task_id": scan}))

    assert caller_may_move_shared_sample(returning, sample_id, scan)
    assert caller_may_move_shared_sample(scan, sample_id, scan)
    assert not caller_may_move_shared_sample(stranger, sample_id, scan)
    docs[scan]["status"] = "COMPLETED"
    assert not caller_may_move_shared_sample(returning, sample_id, scan)


def test_ending_return_leaves_the_live_scan_as_owner(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    returning = ObjectId()
    sample = {"_id": sample_id, "task_id": returning}
    tasks = _Tasks(
        {
            scan: _task(scan, sample_id, "REQUESTING_RESOURCES"),
            returning: _task(returning, sample_id, "FINISHING"),
        }
    )
    samples = _Samples(sample)
    _install(monkeypatch, tasks, samples)

    release_sample_from_ending_task(sample_id, returning)

    assert sample["task_id"] == scan


def test_ending_the_only_live_task_clears_ownership(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    sample = {"_id": sample_id, "task_id": scan}
    tasks = _Tasks({scan: _task(scan, sample_id, "FINISHING")})
    samples = _Samples(sample)
    _install(monkeypatch, tasks, samples)

    release_sample_from_ending_task(sample_id, scan)

    assert sample["task_id"] is None


def test_ending_task_does_not_clear_a_different_owner(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    returning = ObjectId()
    sample = {"_id": sample_id, "task_id": scan}
    samples = _Samples(sample)
    _install(monkeypatch, _Tasks({}), samples)

    release_sample_from_ending_task(sample_id, returning)

    assert sample["task_id"] == scan
    assert samples.updates == []


def test_move_sample_accepts_a_live_sibling_owner(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    returning = ObjectId()
    sample = Sample(
        sample_id=sample_id,
        task_id=scan,
        name="AppZr_459_9",
        position="DASH_reposition_vial",
    )
    moved = []

    class SampleView:
        def get_sample(self, sample_id):
            return sample

        def move_sample(self, sample_id, position):
            moved.append((sample_id, position))

    monkeypatch.setattr(
        "alab_management.lab_view.caller_may_move_shared_sample",
        lambda caller, sample_id, owner: caller == returning and owner == scan,
    )
    lab = LabView.__new__(LabView)
    lab._task_id = returning
    lab._sample_view = SampleView()

    lab.move_sample(sample_id, None)

    assert moved == [(sample_id, None)]


def test_move_sample_still_rejects_an_unrelated_task(monkeypatch):
    sample_id = ObjectId()
    scan = ObjectId()
    stranger = ObjectId()
    sample = Sample(
        sample_id=sample_id,
        task_id=scan,
        name="AppZr_459_9",
        position="DASH_reposition_vial",
    )

    class SampleView:
        def get_sample(self, sample_id):
            return sample

        def move_sample(self, sample_id, position):
            raise AssertionError("unrelated task moved the sample")

    monkeypatch.setattr(
        "alab_management.lab_view.caller_may_move_shared_sample",
        lambda *_args: False,
    )
    lab = LabView.__new__(LabView)
    lab._task_id = stranger
    lab._sample_view = SampleView()

    with pytest.raises(ValueError, match="does not belong to this task"):
        lab.move_sample(sample_id, None)
