"""
TaskLauncher is the core module of the system,
which actually executes the tasks.
"""

import logging
import time
from contextlib import contextmanager
from traceback import format_exc
from typing import Any, cast

import dill
from bson import ObjectId

from alab_management.dashboard.manual_control import (
    ensure_auto_release_user_input,
    is_manually_claimed,
)
from alab_management.dashboard.position_conflict import (
    dismiss_position_conflict_prompts,
    ensure_position_conflict_user_input,
    instrument_pause_is_active,
    shortages_are_silent_station_wait,
)
from alab_management.device_view.device_view import DeviceView
from alab_management.logger import DBLogger
from alab_management.resource_manager.enums import _EXTRA_REQUEST
from alab_management.resource_manager.resource_requester import (
    RequestMixin,
    RequestStatus,
)
from alab_management.sample_view.sample import SamplePosition
from alab_management.sample_view.sample_view import SamplePositionRequest, SampleView
from alab_management.task_view import TaskView
from alab_management.task_view.task_enums import CancelingProgress, TaskStatus
from alab_management.utils.data_objects import get_collection
from alab_management.utils.module_ops import load_definition
from alab_management.utils.time import utc_now

cli_logger = logging.getLogger(__name__)


class ResourceManager(RequestMixin):
    """
    TaskManager will.

    (1) find all the ready tasks and submit them,
    (2) handle all the resource requests
    """

    def __init__(self):
        load_definition()
        self.task_view = TaskView()
        self.sample_view = SampleView()
        self.device_view = DeviceView()
        self._request_collection = get_collection("requests")

        self._pause_resource_assigning = False

        self.logger = DBLogger(task_id=None)
        super().__init__()
        time.sleep(1)  # allow some time for other modules to launch

    @contextmanager
    def pause_resource_assigning(self):
        """Pause the resource assigning."""
        try:
            self._pause_resource_assigning = True
            cli_logger.info("Pausing resource assigning.")
            yield
        finally:
            self._pause_resource_assigning = False
            cli_logger.info("Resuming resource assigning.")

    def run(self):
        """Start the loop."""
        while True:
            self._loop()
            time.sleep(0.5)

    def _loop(self):
        self.handle_released_resources()
        if self._operator_pause_active():
            # A paused instrument keeps its sample positions. Waiting tasks retry
            # on the next pass; do not raise a position-conflict prompt for that.
            dismiss_position_conflict_prompts()
        if not self._pause_resource_assigning:
            self.handle_requested_resources()

    def _operator_pause_active(self) -> bool:
        devices = []
        for name in self.device_view.get_paused_devices():
            try:
                devices.append(self.device_view.get_device(name))
            except ValueError:
                continue
        return instrument_pause_is_active(devices)

    def handle_released_resources(self):
        """Release the resources."""
        for request in self.get_requests_by_status(RequestStatus.NEED_RELEASE):
            # Requests that fail before assignment leave these fields as None.
            # Releasing must not crash the resource-manager thread.
            devices = request.get("assigned_devices") or {}
            sample_positions = request.get("assigned_sample_positions") or {}
            self._release_devices(devices)
            self._release_sample_positions(sample_positions)
            self.update_request_status(
                request_id=request["_id"],
                status=RequestStatus.RELEASED,
                original_status=RequestStatus.NEED_RELEASE,
            )

    def handle_requested_resources(self):
        """
        Check if there are any requests that are in PENDING status. If so,
        try to assign the resources to it.
        """
        requests = list(self.get_requests_by_status(RequestStatus.PENDING))
        # prioritize the oldest requests at the highest priority value
        requests.sort(key=lambda x: x["submitted_at"])
        requests.sort(key=lambda x: x["priority"], reverse=True)
        for request in requests:
            self._handle_requested_resources(request)

    def _handle_requested_resources(self, request_entry: dict[str, Any]):
        try:
            resource_request = request_entry["request"]
            task_id = request_entry["task_id"]

            task_status = self.task_view.get_status(task_id=task_id)
            if task_status != TaskStatus.REQUESTING_RESOURCES or task_id in {
                task["task_id"]
                for task in self.task_view.get_tasks_to_be_canceled(
                    canceling_progress=CancelingProgress.WORKER_NOTIFIED
                )
            }:
                # this implies the Task has been cancelled or errored somewhere else in the chain -- we should
                # not allocate any resources to the broken Task.
                self.update_request_status(
                    request_id=request_entry["_id"],
                    status=RequestStatus.CANCELED,
                    original_status=RequestStatus.PENDING,
                )
                return

            devices = self.device_view.request_devices(
                task_id=task_id,
                device_names_str=[
                    entry["device"]["content"]
                    for entry in resource_request
                    if entry["device"]["identifier"] == "name"
                ],
                device_types_str=[
                    entry["device"]["content"]
                    for entry in resource_request
                    if entry["device"]["identifier"] == "type"
                ],
            )
            # some devices are not available now
            # the request cannot be fulfilled
            if devices is None:
                self._prompt_manual_release_if_needed(
                    task_id=task_id,
                    resource_request=resource_request,
                    resource_request_id=request_entry["_id"],
                )
                return

            # replace device placeholder in sample position request
            # and make it into a single list
            parsed_sample_positions_request = []
            exact_positions_set: set[str] = set()
            # Convert list from database back to set for easier lookup
            exact_positions_raw = set(request_entry.get("exact_positions", []))

            for request in resource_request:
                if request["device"]["identifier"] == _EXTRA_REQUEST:
                    device_prefix = ""
                else:
                    device_name = devices[request["device"]["content"]]["name"]
                    device_prefix = f"{device_name}{SamplePosition.SEPARATOR}"

                for pos in request["sample_positions"]:
                    prefix = pos["prefix"]
                    # if this is a nested resource request, lets not prepend the device name twice.
                    if not prefix.startswith(device_prefix):
                        prefix = device_prefix + prefix
                    parsed_sample_positions_request.append(
                        SamplePositionRequest(prefix=prefix, number=pos["number"])
                    )
                    # If the original prefix (before device prefix) was in exact_positions, add the full path
                    original_prefix = pos["prefix"]
                    if original_prefix in exact_positions_raw:
                        exact_positions_set.add(prefix)

            self._request_collection.update_one(
                {"_id": request_entry["_id"]},
                {
                    "$set": {
                        "parsed_sample_positions_request": [
                            dict(spr) for spr in parsed_sample_positions_request
                        ]
                    }
                },
            )
            sample_positions = self.sample_view.request_sample_positions(
                task_id=task_id,
                sample_positions=parsed_sample_positions_request,
                exact_positions=exact_positions_set if exact_positions_set else None,
            )
            if sample_positions is None:
                self._prompt_position_conflict_if_needed(
                    task_id=task_id,
                    sample_positions_request=parsed_sample_positions_request,
                    exact_positions=exact_positions_set,
                    resource_request_id=request_entry["_id"],
                )
                return

        # in case some errors happen, we will raise the error in the task process instead of the main process
        except Exception as error:  # pylint: disable=broad-except
            # we will store the error in the database for easier debugging
            error.args = (format_exc(),)
            returned_value = self._request_collection.update_one(
                {"_id": request_entry["_id"], "status": RequestStatus.PENDING.name},
                {
                    "$set": {
                        "status": RequestStatus.ERROR.name,
                        "error": dill.dumps(error),
                        "assigned_devices": None,
                        "assigned_sample_positions": None,
                    }
                },
            )
            if returned_value.modified_count != 1:
                # Someone else (typically the requesting task cancelling itself while we were
                # assigning) already moved this request out of PENDING. There is nothing left
                # to record; raising here used to kill the resource manager thread and, with
                # it, every later resource request in the lab.
                cli_logger.warning(
                    f"Request {request_entry['_id']} left PENDING while it was being handled "
                    f"({error.args[0].strip().splitlines()[-1] if error.args else error}); skipping it."
                )
            return

        # if both devices and sample positions can be satisfied
        request_entry = self._request_collection.find_one(
            {"_id": request_entry["_id"], "status": RequestStatus.PENDING.name}
        )

        if request_entry is not None:
            # label the resources as occupied. If another task won the device
            # between the availability check and this write, leave the request
            # pending so this task waits instead of driving the arm.
            try:
                self._occupy_devices(devices=devices, task_id=task_id)
                self._occupy_sample_positions(
                    sample_positions=sample_positions, task_id=task_id
                )
            except Exception as error:
                cli_logger.warning(
                    "Request %s could not occupy its devices (%s). It will retry.",
                    request_entry["_id"],
                    error,
                )
                return

            returned_value = self._request_collection.update_one(
                {"_id": request_entry["_id"], "status": RequestStatus.PENDING.name},
                {
                    "$set": {
                        "assigned_devices": devices,
                        "assigned_sample_positions": sample_positions,
                        "status": RequestStatus.FULFILLED.name,
                        "fulfilled_at": utc_now(),
                    }
                },
            )

            # if the request status cannot be updated (due to status change), release the resources
            if returned_value.modified_count != 1:
                self._release_devices(devices)
                self._release_sample_positions(sample_positions)

    def _occupy_devices(self, devices: dict[str, dict[str, Any]], task_id: ObjectId):
        taken: list[dict[str, Any]] = []
        try:
            for device in devices.values():
                self.device_view.occupy_device(
                    device=cast(str, device["name"]), task_id=task_id
                )
                taken.append(device)
        except Exception:
            for device in taken:
                if device.get("need_release", True):
                    self.device_view.release_device(device["name"])
            raise

    def _occupy_sample_positions(
        self, sample_positions: dict[str, list[dict[str, Any]]], task_id: ObjectId
    ):
        locked: list[str] = []
        try:
            for sample_positions_ in sample_positions.values():
                for sample_position_ in sample_positions_:
                    name = cast(str, sample_position_["name"])
                    self.sample_view.lock_sample_position(task_id, name)
                    locked.append(name)
        except Exception:
            for name in locked:
                self.sample_view.release_sample_position(name)
            raise

    def _release_devices(self, devices: dict[str, dict[str, Any]]):
        for device in devices.values():
            if device["need_release"]:
                self.device_view.release_device(device["name"])

    def _release_sample_positions(
        self, sample_positions: dict[str, list[dict[str, Any]]]
    ):
        for sample_positions_ in sample_positions.values():
            for sample_position in sample_positions_:
                if sample_position["need_release"]:
                    self.sample_view.release_sample_position(sample_position["name"])

    def _prompt_manual_release_if_needed(
        self,
        *,
        task_id: ObjectId,
        resource_request: list[dict[str, Any]],
        resource_request_id: ObjectId,
    ):
        requested_device_names = [
            entry["device"]["content"]
            for entry in resource_request
            if entry["device"]["identifier"] == "name"
        ]
        for device_name in requested_device_names:
            if not is_manually_claimed(device_name):
                continue
            ensure_auto_release_user_input(
                device_name=device_name,
                task_id=task_id,
                resource_request_id=resource_request_id,
            )

    def _prompt_position_conflict_if_needed(
        self,
        *,
        task_id: ObjectId,
        sample_positions_request: list[SamplePositionRequest],
        exact_positions: set[str],
        resource_request_id: ObjectId,
    ):
        if self._operator_pause_active():
            return
        diagnosis = self.sample_view.diagnose_sample_position_shortage(
            task_id=task_id,
            sample_positions=sample_positions_request,
            exact_positions=exact_positions,
        )
        if shortages_are_silent_station_wait(diagnosis):
            return
        ensure_position_conflict_user_input(
            task_id=task_id,
            resource_request_id=resource_request_id,
            diagnosis=diagnosis,
        )
