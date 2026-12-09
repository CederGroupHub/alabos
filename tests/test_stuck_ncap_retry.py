"""A stuck normal cap stops this diffraction and can start another from the rack."""

from unittest.mock import MagicMock

from bson import ObjectId

from alab_management.dashboard.stuck_ncap_retry import (
    RETRY_DIFFRACTION_OPTION,
    STUCK_NCAP_RETRY_ACTION,
    build_diffraction_retry_experiment,
    cancel_exclusive_downstream,
    handle_stuck_ncap_retry_response,
)
from alab_management.task_view.task_enums import TaskStatus


def test_retry_experiment_is_diffraction_from_the_existing_sample():
    sample_id = ObjectId()
    payload = build_diffraction_retry_experiment(
        sample_name="AppZr_494_11",
        sample_id=str(sample_id),
        parameters={
            "schema": "10-100_8-minutes",
            "assume_clean": True,
            "shake_filled_vial": True,
            "modular_phase": "XrdPrepFromVial",
            "advanced_place": False,
        },
        source_task_id="abc",
    )
    assert payload["samples"][0]["reuse_existing"] is True
    assert payload["samples"][0]["sample_id"] == str(sample_id)
    assert [task["type"] for task in payload["tasks"]] == ["Diffraction"]
    assert payload["tasks"][0]["parameters"]["schema"] == "10-100_8-minutes"
    assert "modular_phase" not in payload["tasks"][0]["parameters"]
    assert payload["tasks"][0]["prev_tasks"] == []


def test_other_responses_do_not_submit(monkeypatch):
    def create(_experiment):
        raise AssertionError("should not submit")

    monkeypatch.setattr(
        "alab_management.dashboard.stuck_ncap_retry.ExperimentView",
        lambda: MagicMock(create_experiment=create),
    )
    handle_stuck_ncap_retry_response(
        {"request_context": {"action": "something_else"}},
        RETRY_DIFFRACTION_OPTION,
    )


def test_retry_submits_the_built_experiment(monkeypatch):
    created = {}

    def create(experiment):
        created["experiment"] = experiment
        return ObjectId()

    monkeypatch.setattr(
        "alab_management.dashboard.stuck_ncap_retry.ExperimentView",
        lambda: MagicMock(create_experiment=create),
    )
    sample_id = str(ObjectId())
    handle_stuck_ncap_retry_response(
        {
            "request_context": {
                "action": STUCK_NCAP_RETRY_ACTION,
                "sample_id": sample_id,
                "sample_name": "AppZr_494_11",
                "task_id": "task-1",
                "parameters": {"schema": "10-100_8-minutes", "min_powder_mass": 100},
            }
        },
        RETRY_DIFFRACTION_OPTION,
    )
    experiment = created["experiment"]
    assert experiment.tasks[0].type == "Diffraction"
    assert experiment.tasks[0].parameters["min_powder_mass"] == 100
    assert experiment.samples[0].reuse_existing is True


def test_exclusive_downstream_task_is_cancelled():
    prep = ObjectId()
    scan = ObjectId()
    sample_id = ObjectId()
    tasks = {
        prep: {
            "samples": [{"sample_id": sample_id}],
            "next_tasks": [scan],
            "status": "RUNNING",
        },
        scan: {
            "samples": [{"sample_id": sample_id}],
            "prev_tasks": [prep],
            "next_tasks": [],
            "status": "WAITING",
        },
    }
    view = MagicMock()
    view.get_task.side_effect = lambda task_id, encode=False: tasks[task_id]
    assert cancel_exclusive_downstream(view, prep) == 1
    view.update_status.assert_called_once_with(task_id=scan, status=TaskStatus.CANCELLED)


def test_shared_downstream_task_keeps_the_other_sample():
    prep = ObjectId()
    ending = ObjectId()
    this_sample = ObjectId()
    other_sample = ObjectId()
    tasks = {
        prep: {
            "samples": [{"sample_id": this_sample}],
            "next_tasks": [ending],
            "status": "RUNNING",
        },
        ending: {
            "samples": [
                {"sample_id": this_sample},
                {"sample_id": other_sample},
            ],
            "prev_tasks": [prep, ObjectId()],
            "status": "WAITING",
        },
    }
    view = MagicMock()
    view.get_task.side_effect = lambda task_id, encode=False: tasks[task_id]
    assert cancel_exclusive_downstream(view, prep) == 0
    view.update_status.assert_not_called()
    remaining = view._task_collection.update_one.call_args.args[1]["$set"]["samples"]
    assert remaining == [{"sample_id": other_sample}]
