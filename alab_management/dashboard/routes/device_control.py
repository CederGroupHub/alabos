"""Curated manual-control routes for selected lab devices."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, request

from alab_management.dashboard.lab_views import device_view
from alab_management.dashboard.manual_control import (
    build_claim_state,
    get_manual_claim_id,
    get_pending_auto_release_request,
    is_auto_occupied,
    release_manual_claim_with_token,
    require_manual_claim,
    set_manual_claim_id,
)
from alab_management.device_manager import DevicesClient
from alab_management.device_rpc_status import require_lab_ready_or_503

_T = TypeVar("_T")

# Device RPCs (door close, live status, …) can block for tens of seconds. The dashboard
# runs under gevent; a blocking wait on the request greenlet stalls *every* other HTTP
# handler (claim, release, catalog). Run RPCs on real OS threads and yield to the hub.
# Status reads and button actuations must not share one queue. A slow or dead
# device polled from Device Control or the Devices page would otherwise fill
# the pool and make every other device's buttons wait.
_DEVICE_READ_POOL = ThreadPoolExecutor(
    max_workers=4, thread_name_prefix="device-control-read"
)
_DEVICE_ACTUATE_POOL = ThreadPoolExecutor(
    max_workers=4, thread_name_prefix="device-control-actuate"
)

device_control_bp = Blueprint(
    "/device-control", __name__, url_prefix="/api/device-control"
)

BLOCKED_COMMANDS: dict[str, set[str]] = {
    "DASH_capper": {"open_top_gripper", "close_top_gripper"},
}

DEVICE_CATALOG = [
    {
        "device_name": "BFT_box_a",
        "label": "Box Furnace A",
        "description": "Eurotherm box furnace A — door open/close (blocked while hot or heating).",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
        "group": "furnace_doors",
    },
    {
        "device_name": "BFT_box_b",
        "label": "Box Furnace B",
        "description": "Eurotherm box furnace B — door open/close (blocked while hot or heating).",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
        "group": "furnace_doors",
    },
    {
        "device_name": "BFT_box_c",
        "label": "Box Furnace C",
        "description": "Eurotherm box furnace C — door open/close (blocked while hot or heating).",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
        "group": "furnace_doors",
    },
    {
        "device_name": "BFT_box_d",
        "label": "Box Furnace D",
        "description": "Eurotherm box furnace D — door open/close (blocked while hot or heating).",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
        "group": "furnace_doors",
    },
    {
        "device_name": "DASH_capper",
        "label": "Capper",
        "description": "PLC-backed capper with bottom gripper and spin motor.",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
    },
    {
        "device_name": "DASH_ball_dispenser",
        "label": "Ball Dispenser",
        "description": "Dispenses individual milling balls into a positioned container.",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
    },
    {
        "device_name": "DASH_shaker",
        "label": "Shaker",
        "description": "Vertical shaker and gripper used for powder mixing workflows.",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
    },
    {
        "device_name": "DASH_scale",
        "label": "Scale",
        "description": "Ohaus scale for mass reads and tare operations.",
        "implementation_status": "implemented",
        "not_implemented_reason": None,
    },
    {
        "device_name": "DASH_acrylic_disk_dispenser",
        "label": "Acrylic Disk Dispenser",
        "description": "Cap/disk dispenser hardware present in DASH.",
        "implementation_status": "not_implemented",
        "not_implemented_reason": "Out of v1 scope and needs hardware validation first.",
    },
    {
        "device_name": "DASH_vial_labeler",
        "label": "Vial Labeler",
        "description": "Label printer present in DASH.",
        "implementation_status": "not_implemented",
        "not_implemented_reason": "Out of v1 scope and still workflow-coupled.",
    },
    {
        "device_name": "DASH_aeris_xrd",
        "label": "Aeris XRD",
        "description": "Aeris XRD diffractometer present in DASH.",
        "implementation_status": "not_implemented",
        "not_implemented_reason": "Out of v1 scope and requires hardware-specific validation first.",
    },
]

_BOX_FURNACE_COMMANDS = {
    "get_live_status": {
        "label": "Get Live Status",
        "mode": "read",
        "params": {},
        "target_method": "get_live_status",
    },
    "get_temperature": {
        "label": "Get Temperature",
        "mode": "read",
        "params": {},
        "target_method": "get_temperature",
    },
    "get_setpoint": {
        "label": "Get Setpoint",
        "mode": "read",
        "params": {},
        "target_method": "get_setpoint",
    },
    "get_program_mode": {
        "label": "Get Program Mode",
        "mode": "read",
        "params": {},
        "target_method": "get_program_mode",
    },
    "is_running": {
        "label": "Is Heating / Too Hot?",
        "mode": "read",
        "params": {},
        "target_method": "is_running",
    },
    "is_door_open": {
        "label": "Is Door Open?",
        "mode": "read",
        "params": {},
        "target_method": "is_door_open",
    },
    "open_door": {
        "label": "Open Door",
        "mode": "actuate",
        "params": {},
        "target_method": "open_door",
    },
    "close_door": {
        "label": "Close Door",
        "mode": "actuate",
        "params": {},
        "target_method": "close_door",
    },
}

COMMAND_REGISTRY = {
    "BFT_box_a": dict(_BOX_FURNACE_COMMANDS),
    "BFT_box_b": dict(_BOX_FURNACE_COMMANDS),
    "BFT_box_c": dict(_BOX_FURNACE_COMMANDS),
    "BFT_box_d": dict(_BOX_FURNACE_COMMANDS),
    "DASH_capper": {
        "probe_plc": {
            "label": "Probe PLC",
            "mode": "read",
            "params": {},
            "target_method": "probe_plc",
        },
        "get_state": {
            "label": "Get State",
            "mode": "read",
            "params": {},
            "target_method": "get_state",
        },
        "open_bottom_gripper": {
            "label": "Open Bottom Gripper",
            "mode": "actuate",
            "params": {},
            "target_method": "open_bottom_gripper",
        },
        "close_bottom_gripper": {
            "label": "Close Bottom Gripper",
            "mode": "actuate",
            "params": {},
            "target_method": "close_bottom_gripper",
        },
        "cw_motor": {
            "label": "CW Motor (capping)",
            "mode": "actuate",
            "params": {
                "rpm": {"type": "int", "required": True, "min": 1},
                "revolutions": {"type": "float", "required": True, "min": 0.1},
            },
            "target_method": "cw_motor",
        },
        "ccw_motor": {
            "label": "CCW Motor (decapping)",
            "mode": "actuate",
            "params": {
                "rpm": {"type": "int", "required": True, "min": 1},
                "revolutions": {"type": "float", "required": True, "min": 0.1},
            },
            "target_method": "ccw_motor",
        },
    },
    "DASH_ball_dispenser": {
        "get_state": {
            "label": "Get State",
            "mode": "read",
            "params": {},
            "target_method": "get_state",
        },
        "is_running": {
            "label": "Is Running?",
            "mode": "read",
            "params": {},
            "target_method": "is_running",
        },
        "dispense_one": {
            "label": "Dispense One",
            "mode": "actuate",
            "params": {},
            "target_method": "dispense_one",
        },
    },
    "DASH_shaker": {
        "get_state": {
            "label": "Get State",
            "mode": "read",
            "params": {},
            "target_method": "get_state",
        },
        "is_running": {
            "label": "Is Shaking?",
            "mode": "read",
            "params": {},
            "target_method": "is_running",
        },
        "open_gripper": {
            "label": "Open Gripper",
            "mode": "actuate",
            "params": {},
            "target_method": "open_gripper",
        },
        "close_gripper": {
            "label": "Close Gripper",
            "mode": "actuate",
            "params": {},
            "target_method": "close_gripper",
        },
        "shake": {
            "label": "Shake",
            "mode": "actuate",
            "params": {
                "duration_seconds": {
                    "type": "float",
                    "required": True,
                    "min": 0.1,
                    "default": 60,
                },
                "frequency": {
                    "type": "int",
                    "required": True,
                    "min": 1,
                    "max": 70,
                    "default": 51,
                },
                "close_gripper": {
                    "type": "bool",
                    "required": True,
                    "default": True,
                },
            },
            "target_method": "shake",
        },
        "stop": {
            "label": "Stop Shaking",
            "mode": "actuate",
            "params": {},
            "target_method": "stop",
        },
        "reset": {
            "label": "Reset",
            "mode": "actuate",
            "params": {},
            "target_method": "reset",
        },
    },
    "DASH_scale": {
        "get_mass_in_mg": {
            "label": "Get Mass (mg)",
            "mode": "read",
            "params": {},
            "target_method": "get_mass_in_mg",
        },
        "tare": {
            "label": "Tare",
            "mode": "actuate",
            "params": {},
            "target_method": "tare",
        },
    },
}


def _parse_dashboard_status(task_status: str, pause_status: str) -> str:
    if pause_status == "PAUSED":
        return "PAUSED"
    if pause_status == "REQUESTED":
        return "PAUSE_REQUESTED"
    return task_status


def _get_device_runtime(device_name: str) -> dict[str, Any]:
    device_entry = device_view.get_device(device_name=device_name)
    manual_claim_id = get_manual_claim_id(device_entry)
    dashboard_status = _parse_dashboard_status(
        device_entry["status"], device_entry["pause_status"]
    )
    is_manual_claim = (
        manual_claim_id is not None
        and device_entry.get("task_id") is not None
        and str(device_entry["task_id"]) == manual_claim_id
    )
    pending_auto_release = (
        get_pending_auto_release_request(device_name) is not None
        if is_manual_claim
        else False
    )
    auto_occupied = is_auto_occupied(device_name)
    claim_state = build_claim_state(device_name, dashboard_status, is_manual_claim)
    return {
        "dashboard_status": dashboard_status,
        "task_status": device_entry["status"],
        "pause_status": device_entry["pause_status"],
        "message": device_entry.get("message", ""),
        "task_id": str(device_entry["task_id"]) if device_entry.get("task_id") else None,
        "manual_task_id": manual_claim_id if is_manual_claim else None,
        "manual_claimed": is_manual_claim,
        "auto_release_pending": pending_auto_release,
        "auto_occupied": auto_occupied,
        "claimable": dashboard_status == "IDLE" and not auto_occupied,
        "claim_state": claim_state,
    }


def _normalize_result(value: Any):
    if isinstance(value, dict):
        return {str(key): _normalize_result(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_normalize_result(item) for item in value]
    if isinstance(value, tuple):
        return [_normalize_result(item) for item in value]
    if hasattr(value, "value"):
        return value.value
    return value


def _coerce_value(value: Any, schema: dict[str, Any], field_name: str):
    value_type = schema["type"]
    if value_type == "int":
        try:
            coerced = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Parameter '{field_name}' must be an integer.") from exc
    elif value_type == "float":
        try:
            coerced = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Parameter '{field_name}' must be a number.") from exc
    elif value_type == "bool":
        if isinstance(value, bool):
            coerced = value
        elif isinstance(value, str) and value.lower() in {"true", "false"}:
            coerced = value.lower() == "true"
        else:
            raise ValueError(f"Parameter '{field_name}' must be true or false.")
    else:
        coerced = value

    if "min" in schema and coerced < schema["min"]:
        raise ValueError(
            f"Parameter '{field_name}' must be >= {schema['min']}."
        )
    return coerced


def _validate_params(command_entry: dict[str, Any], params: dict[str, Any] | None):
    params = params or {}
    schema = command_entry["params"]
    unknown = sorted(set(params) - set(schema))
    if unknown:
        raise ValueError(f"Unexpected parameters: {', '.join(unknown)}")

    validated = {}
    for field_name, field_schema in schema.items():
        if field_name not in params:
            if field_schema.get("required"):
                raise ValueError(f"Missing required parameter '{field_name}'.")
            continue
        validated[field_name] = _coerce_value(
            params[field_name], field_schema, field_name
        )
    return validated


def _serialize_command(device_name: str, command_name: str, command: dict[str, Any]):
    return {
        "device_name": device_name,
        "command_name": command_name,
        "label": command["label"],
        "mode": command["mode"],
        "params": command["params"],
    }


def _get_catalog_entry(device_name: str):
    for entry in DEVICE_CATALOG:
        if entry["device_name"] == device_name:
            return entry
    raise ValueError(f"Unknown device '{device_name}'.")


def _require_implemented_device(device_name: str):
    if device_name not in COMMAND_REGISTRY:
        raise ValueError(f"Device '{device_name}' is not implemented in Device Control v1.")


def _await_in_thread(
    fn: Callable[..., _T],
    /,
    *args: Any,
    _pool: ThreadPoolExecutor | None = None,
    **kwargs: Any,
) -> _T:
    """Run ``fn`` in a worker thread without blocking the gevent hub."""
    future = (_pool or _DEVICE_READ_POOL).submit(fn, *args, **kwargs)
    try:
        import gevent
    except ImportError:
        return future.result()

    while not future.done():
        gevent.sleep(0.05)
    return future.result()


_READ_RPC_TIMEOUT_SECONDS = 12


def _device_rpc_timeout_seconds(
    method: str,
    mode: str,
    validated_params: dict[str, Any],
) -> int:
    """Seconds the dashboard will wait for a device RPC before failing.

    Reads stay short so a dead device cannot pin a worker. Actuations that
    block until motion finishes (capper spin, shaker duration) get a budget
    based on that duration. This applies to every device on Device Control.
    """
    if mode == "read":
        return _READ_RPC_TIMEOUT_SECONDS
    if method in {"cw_motor", "ccw_motor"}:
        rpm = max(float(validated_params.get("rpm") or 1.0), 0.1)
        revolutions = max(float(validated_params.get("revolutions") or 0.0), 0.0)
        motion_s = (revolutions / rpm) * 60.0
        return int(max(120.0, motion_s * 1.5 + 60.0))
    duration = validated_params.get("duration_seconds")
    if duration is not None:
        return int(max(60.0, float(duration) * 1.5 + 30.0))
    return 60


def _run_device_command(
    device_name: str,
    method: str,
    *,
    mode: str,
    manual_task_id: str | None,
    validated_params: dict[str, Any],
):
    """Run a device method through the Device Manager's connected drivers."""
    if mode == "actuate":
        if not manual_task_id:
            raise ValueError("Actuation commands require a manual device claim.")
        task_id = ObjectId(str(manual_task_id))
        require_occupation = True
    else:
        task_id = ObjectId()
        require_occupation = False

    rpc_timeout = _device_rpc_timeout_seconds(method, mode, validated_params)

    def _call():
        # Bound waits so a wedged device cannot hang Device Control forever.
        # Motor moves use a duration-based timeout (see above).
        with DevicesClient(task_id=task_id, timeout=rpc_timeout) as client:
            return client.call(
                device_name,
                method,
                require_occupation=require_occupation,
                **validated_params,
            )

    pool = _DEVICE_ACTUATE_POOL if mode == "actuate" else _DEVICE_READ_POOL
    return _await_in_thread(_call, _pool=pool)


@device_control_bp.route("/catalog", methods=["GET"])
def get_device_control_catalog():
    """Return the curated device list and current runtime state."""
    devices = []
    for entry in DEVICE_CATALOG:
        runtime = _get_device_runtime(entry["device_name"])
        commands = COMMAND_REGISTRY.get(entry["device_name"], {})
        devices.append(
            {
                **entry,
                **runtime,
                "allowlisted_commands": [
                    _serialize_command(entry["device_name"], name, command)
                    for name, command in commands.items()
                    if name not in BLOCKED_COMMANDS.get(entry["device_name"], set())
                ],
            }
        )
    return {"status": "success", "data": {"devices": devices}}


@device_control_bp.route("/claim", methods=["POST"])
def claim_device():
    """Claim a device for manual control."""
    blocked = require_lab_ready_or_503()
    if blocked is not None:
        return blocked
    data = request.get_json(force=True)  # type: ignore[arg-type]
    device_name = data.get("device_name")

    try:
        _require_implemented_device(device_name)
        runtime = _get_device_runtime(device_name)
        if not runtime["claimable"]:
            raise ValueError(
                f"Device '{device_name}' is not claimable because it is {runtime['claim_state']}."
            )
        manual_task_id = ObjectId()
        # occupy_device polls Mongo with time.sleep — keep it off the gevent hub,
        # and off the read pool so a stuck status poll cannot delay Claim.
        _await_in_thread(
            device_view.occupy_device,
            device_name,
            task_id=manual_task_id,
            _pool=_DEVICE_ACTUATE_POOL,
        )
        set_manual_claim_id(device_name, str(manual_task_id))
    except Exception as exception:
        return {"status": "error", "errors": str(exception)}, 400

    return {
        "status": "success",
        "data": {
            "device_name": device_name,
            "manual_task_id": str(manual_task_id),
        },
    }


@device_control_bp.route("/release", methods=["POST"])
def release_device():
    """Release a manual-control claim."""
    blocked = require_lab_ready_or_503()
    if blocked is not None:
        return blocked
    data = request.get_json(force=True)  # type: ignore[arg-type]
    device_name = data.get("device_name")
    manual_task_id = data.get("manual_task_id")

    try:
        _require_implemented_device(device_name)
        if not manual_task_id:
            raise ValueError("manual_task_id is required.")
        # release_device also polls Mongo with time.sleep — same gevent caution.
        # Actuate pool so Release is not queued behind status polls.
        _await_in_thread(
            release_manual_claim_with_token,
            device_name,
            str(manual_task_id),
            _pool=_DEVICE_ACTUATE_POOL,
        )
    except Exception as exception:
        return {"status": "error", "errors": str(exception)}, 400

    return {
        "status": "success",
        "data": {"device_name": device_name, "manual_task_id": manual_task_id},
    }


@device_control_bp.route("/command", methods=["POST"])
def execute_device_command():
    """Execute an allowlisted device command."""
    blocked = require_lab_ready_or_503()
    if blocked is not None:
        return blocked
    data = request.get_json(force=True)  # type: ignore[arg-type]
    device_name = data.get("device_name")
    command_name = data.get("command_name")
    manual_task_id = data.get("manual_task_id")
    params = data.get("params")

    try:
        _require_implemented_device(device_name)
        command_entry = COMMAND_REGISTRY[device_name].get(command_name)
        if command_entry is None or command_name in BLOCKED_COMMANDS.get(
            device_name, set()
        ):
            raise ValueError(
                f"Command '{command_name}' is not allowlisted for '{device_name}'."
            )
        validated_params = _validate_params(command_entry, params)
        if command_entry["mode"] == "actuate":
            if not manual_task_id:
                raise ValueError(
                    f"Command '{command_name}' requires a manual device claim."
                )
            try:
                ObjectId(str(manual_task_id))
            except (InvalidId, TypeError) as exc:
                raise ValueError("manual_task_id is not a valid ObjectId.") from exc
            require_manual_claim(device_name, str(manual_task_id))
        result = _run_device_command(
            device_name=device_name,
            method=command_entry["target_method"],
            mode=command_entry["mode"],
            manual_task_id=str(manual_task_id) if manual_task_id else None,
            validated_params=validated_params,
        )
    except Exception as exception:
        return {"status": "error", "errors": str(exception)}, 400

    return {
        "status": "success",
        "data": {
            "device_name": device_name,
            "command_name": command_name,
            "mode": command_entry["mode"],
            "result": _normalize_result(result),
        },
    }
