"""Sample ownership when two live tasks list the same sample.

A sample stores one ``task_id``. XRD starts the vial return while the scan
is still running, so the return has to move that sample without becoming
the only owner, and ending the return must not clear the scan's ownership.
"""

from __future__ import annotations

from bson import ObjectId

from alab_management.task_view.task_enums import TaskStatus
from alab_management.utils.data_objects import get_collection
from alab_management.utils.time import utc_now

# Tasks that have been handed to a worker and have not reached a terminal status.
SHARED_LIVE_TASK_STATUSES = (
    TaskStatus.INITIATED.name,
    TaskStatus.REQUESTING_RESOURCES.name,
    TaskStatus.RUNNING.name,
    TaskStatus.FINISHING.name,
)


def _lists_sample(task_doc: dict | None, sample_id: ObjectId) -> bool:
    if not task_doc:
        return False
    for entry in task_doc.get("samples") or []:
        if entry.get("sample_id") == sample_id:
            return True
    return False


def caller_may_move_shared_sample(
    caller_task_id: ObjectId | None,
    sample_id: ObjectId,
    owner_task_id: ObjectId | None,
) -> bool:
    """True when ``caller_task_id`` may move a sample recorded under ``owner_task_id``.

    The caller may always move a sample it already owns. It may also move a
    sample owned by a different live task when both tasks list that sample.
    A finished owner, or a caller that does not list the sample, is refused.
    """
    if owner_task_id == caller_task_id:
        return True
    if owner_task_id is None or caller_task_id is None:
        return False
    tasks = get_collection("tasks")
    caller = tasks.find_one({"_id": caller_task_id}, {"samples": 1})
    owner = tasks.find_one(
        {"_id": owner_task_id},
        {"samples": 1, "status": 1},
    )
    if not _lists_sample(caller, sample_id) or not _lists_sample(owner, sample_id):
        return False
    return owner.get("status") in SHARED_LIVE_TASK_STATUSES


def release_sample_from_ending_task(
    sample_id: ObjectId, ending_task_id: ObjectId
) -> None:
    """Drop ``ending_task_id`` from a sample without taking it from another live task.

    If the sample is owned by some other task, leave that owner in place. If
    this task is still the owner and another live task lists the sample, hand
    ownership to that task. Otherwise clear it.
    """
    samples = get_collection("samples")
    sample = samples.find_one({"_id": sample_id}, {"task_id": 1})
    if sample is None or sample.get("task_id") != ending_task_id:
        return
    replacement = get_collection("tasks").find_one(
        {
            "_id": {"$ne": ending_task_id},
            "samples.sample_id": sample_id,
            "status": {"$in": list(SHARED_LIVE_TASK_STATUSES)},
        },
        {"_id": 1},
    )
    samples.update_one(
        {"_id": sample_id, "task_id": ending_task_id},
        {
            "$set": {
                "task_id": None if replacement is None else replacement["_id"],
                "last_updated": utc_now(),
            }
        },
    )
