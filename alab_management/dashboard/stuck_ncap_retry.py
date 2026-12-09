"""Stop the rest of a diffraction run and submit it again from the rack."""

from typing import Any

from bson import ObjectId

from alab_management.experiment_view.experiment import InputExperiment
from alab_management.experiment_view.experiment_view import ExperimentView
from alab_management.task_view.task_enums import TaskStatus
from alab_management.utils.time import utc_now

STUCK_NCAP_RETRY_ACTION = "stuck_ncap_retry_diffraction"
RETRY_DIFFRACTION_OPTION = "Retry diffraction"
_TERMINAL = {"COMPLETED", "ERROR", "CANCELLED"}
_RETRY_PARAMETER_KEYS = (
    "QA_schema",
    "schema",
    "min_powder_mass",
    "assume_clean",
    "skip_sample_scan",
    "advanced_place",
    "skip_pictures",
    "shake_filled_vial",
)


def build_diffraction_retry_experiment(
    *,
    sample_name: str,
    sample_id: str,
    parameters: dict[str, Any] | None,
    source_task_id: str | None,
) -> dict[str, Any]:
    """One Diffraction task for a sample that is already in its vial slot."""
    params = {
        key: (parameters or {})[key]
        for key in _RETRY_PARAMETER_KEYS
        if key in (parameters or {})
    }
    params.pop("modular_phase", None)
    return {
        "name": f"Retry diffraction {sample_name}",
        "samples": [
            {
                "name": sample_name,
                "sample_id": str(sample_id),
                "tags": [],
                "metadata": {},
                "reuse_existing": True,
            }
        ],
        "tasks": [
            {
                "type": "Diffraction",
                "parameters": params,
                "prev_tasks": [],
                "samples": [sample_name],
            }
        ],
        "tags": ["retry-diffraction"],
        "metadata": {"retried_from_task": str(source_task_id or "")},
    }


def cancel_exclusive_downstream(task_view, task_id) -> int:
    """Cancel tasks that exist only to follow ``task_id``.

    A downstream task shared with another sample loses this sample and keeps
    running for the others. ``task_id`` itself is left running so this prep
    can finish after the hardware is home.
    """
    task = task_view.get_task(task_id, encode=False)
    if not task:
        return 0
    samples_here = [
        entry.get("sample_id")
        for entry in (task.get("samples") or [])
        if isinstance(entry, dict)
    ]
    cancelled = 0
    for next_id in list(task.get("next_tasks") or []):
        next_task = task_view.get_task(next_id, encode=False)
        if not next_task or str(next_task.get("status")) in _TERMINAL:
            continue
        prev = next_task.get("prev_tasks") or []
        if len(prev) <= 1:
            _cancel(task_view, next_id)
            cancelled += 1
            continue
        remaining = [
            entry
            for entry in (next_task.get("samples") or [])
            if not isinstance(entry, dict) or entry.get("sample_id") not in samples_here
        ]
        if not remaining:
            _cancel(task_view, next_id)
            cancelled += 1
            continue
        task_view._task_collection.update_one(
            {"_id": next_id},
            {
                "$pull": {"prev_tasks": task_id if isinstance(task_id, ObjectId) else ObjectId(task_id)},
                "$set": {"samples": remaining, "last_updated": utc_now()},
            },
        )
        task_view.try_to_mark_task_ready(task_id=next_id)
    return cancelled


def _cancel(task_view, task_id) -> None:
    task_view.update_status(task_id=task_id, status=TaskStatus.CANCELLED)
    task_view.set_message(
        task_id=task_id,
        message="Cancelled because the normal cap could not be removed.",
    )


def handle_stuck_ncap_retry_response(request_doc: dict[str, Any], response: str) -> None:
    """Submit filled-vial diffraction again from the rack slot."""
    context = request_doc.get("request_context") or {}
    if context.get("action") != STUCK_NCAP_RETRY_ACTION:
        return
    if response != RETRY_DIFFRACTION_OPTION:
        return
    sample_id = context.get("sample_id")
    sample_name = context.get("sample_name")
    if not sample_id or not sample_name:
        return
    payload = build_diffraction_retry_experiment(
        sample_name=str(sample_name),
        sample_id=str(sample_id),
        parameters=context.get("parameters") or {},
        source_task_id=str((context.get("task_id") or "")),
    )
    ExperimentView().create_experiment(InputExperiment(**payload))
