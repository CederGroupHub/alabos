from unittest.mock import MagicMock, patch

from bson import ObjectId

from alab_management.dashboard.position_conflict import (
    CLEAR_POSITION_CONFLICT_ACTION,
    CLEAR_POSITIONS_OPTION,
    KEEP_WAITING_OPTION,
    UNBLOCK_POSITIONS_OPTION,
    clear_position_conflict_blockers,
    dismiss_position_conflict_prompts,
    ensure_position_conflict_user_input,
    handle_position_conflict_user_input_response,
    instrument_pause_is_active,
    shortages_are_only_reposition_vial,
    shortages_are_silent_station_wait,
)


def _exact_occupied_diagnosis():
    return {
        "shortages": [
            {
                "prefix": "input_rack/slot/3",
                "exact": True,
                "needed": 1,
                "available": 0,
                "blockers": [
                    {
                        "position": "input_rack/slot/3",
                        "reason": "OCCUPIED",
                        "sample_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
                        "sample_name": "ghost",
                        "task_id": None,
                    }
                ],
            }
        ],
        "allow_clear": True,
        "clearable_blockers": [
            {
                "position": "input_rack/slot/3",
                "reason": "OCCUPIED",
                "sample_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
                "sample_name": "ghost",
                "task_id": None,
            }
        ],
        "blocked_blockers": [],
        "allow_unblock_blocked": False,
    }


def _prefix_shortage_diagnosis():
    return {
        "shortages": [
            {
                "prefix": "input_rack/slot",
                "exact": False,
                "needed": 2,
                "available": 0,
                "blockers": [
                    {
                        "position": "input_rack/slot/1",
                        "reason": "OCCUPIED",
                        "sample_id": "bbbbbbbbbbbbbbbbbbbbbbbb",
                        "sample_name": "a",
                        "task_id": None,
                    }
                ],
            }
        ],
        "allow_clear": False,
        "clearable_blockers": [],
        "blocked_blockers": [],
        "allow_unblock_blocked": False,
    }


def _blocked_shortage_diagnosis():
    return {
        "shortages": [
            {
                "prefix": "input_rack/slot",
                "exact": False,
                "needed": 1,
                "available": 0,
                "blockers": [
                    {
                        "position": "input_rack/slot/1",
                        "reason": "BLOCKED",
                        "sample_id": None,
                        "sample_name": None,
                        "task_id": None,
                        "blocked_reason": "all jammed",
                    }
                ],
            }
        ],
        "allow_clear": False,
        "clearable_blockers": [],
        "blocked_blockers": [
            {
                "position": "input_rack/slot/1",
                "reason": "BLOCKED",
                "sample_id": None,
                "sample_name": None,
                "task_id": None,
                "blocked_reason": "all jammed",
            }
        ],
        "allow_unblock_blocked": True,
    }


def test_ensure_position_conflict_creates_clear_prompt_for_exact():
    insert_mock = MagicMock()
    task_id = ObjectId()
    request_id = ObjectId()
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view.get_pending_request_by_context",
        return_value=None,
    ), patch(
        "alab_management.dashboard.position_conflict.user_input_view.insert_request",
        insert_mock,
    ):
        ensure_position_conflict_user_input(
            task_id=task_id,
            resource_request_id=request_id,
            diagnosis=_exact_occupied_diagnosis(),
        )

    insert_mock.assert_called_once()
    kwargs = insert_mock.call_args.kwargs
    assert kwargs["options"] == [CLEAR_POSITIONS_OPTION]
    assert KEEP_WAITING_OPTION not in kwargs["options"]
    assert kwargs["category"] == "Sample Positions"
    assert kwargs["request_context_extra"]["action"] == CLEAR_POSITION_CONFLICT_ACTION
    assert kwargs["request_context_extra"]["allow_clear"] is True
    assert len(kwargs["request_context_extra"]["blockers"]) == 1


def test_ensure_position_conflict_dedupes_pending():
    insert_mock = MagicMock()
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view.get_pending_request_by_context",
        return_value={"_id": ObjectId()},
    ), patch(
        "alab_management.dashboard.position_conflict.user_input_view.insert_request",
        insert_mock,
    ):
        ensure_position_conflict_user_input(
            task_id=ObjectId(),
            resource_request_id=ObjectId(),
            diagnosis=_exact_occupied_diagnosis(),
        )
    insert_mock.assert_not_called()


def test_ensure_position_conflict_prefix_notify_only():
    insert_mock = MagicMock()
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view.get_pending_request_by_context",
        return_value=None,
    ), patch(
        "alab_management.dashboard.position_conflict.user_input_view.insert_request",
        insert_mock,
    ):
        ensure_position_conflict_user_input(
            task_id=ObjectId(),
            resource_request_id=ObjectId(),
            diagnosis=_prefix_shortage_diagnosis(),
        )

    insert_mock.assert_not_called()


def test_handle_clear_calls_clear_blockers():
    clear_mock = MagicMock()
    blockers = [
        {
            "position": "input_rack/slot/3",
            "reason": "OCCUPIED",
            "sample_id": "aaaaaaaaaaaaaaaaaaaaaaaa",
            "sample_name": "ghost",
            "task_id": None,
        }
    ]
    request_doc = {
        "request_context": {
            "action": CLEAR_POSITION_CONFLICT_ACTION,
            "allow_clear": True,
            "blockers": blockers,
        }
    }
    with patch(
        "alab_management.dashboard.position_conflict.clear_position_conflict_blockers",
        clear_mock,
    ):
        handle_position_conflict_user_input_response(
            request_doc, CLEAR_POSITIONS_OPTION
        )
    clear_mock.assert_called_once_with(blockers)


def test_handle_keep_waiting_does_not_clear():
    clear_mock = MagicMock()
    request_doc = {
        "request_context": {
            "action": CLEAR_POSITION_CONFLICT_ACTION,
            "allow_clear": True,
            "blockers": [{"position": "input_rack/slot/3", "reason": "LOCKED"}],
        }
    }
    with patch(
        "alab_management.dashboard.position_conflict.clear_position_conflict_blockers",
        clear_mock,
    ):
        handle_position_conflict_user_input_response(
            request_doc, KEEP_WAITING_OPTION
        )
    clear_mock.assert_not_called()


def test_handle_clear_ignored_when_not_allow_clear():
    clear_mock = MagicMock()
    request_doc = {
        "request_context": {
            "action": CLEAR_POSITION_CONFLICT_ACTION,
            "allow_clear": False,
            "blockers": [],
        }
    }
    with patch(
        "alab_management.dashboard.position_conflict.clear_position_conflict_blockers",
        clear_mock,
    ):
        handle_position_conflict_user_input_response(
            request_doc, CLEAR_POSITIONS_OPTION
        )
    clear_mock.assert_not_called()


def test_clear_position_conflict_blockers_occupied_and_locked():
    sample_id = ObjectId()
    stale_lock = ObjectId()
    move_mock = MagicMock()
    release_mock = MagicMock()
    occupant = MagicMock()
    occupant.position = "input_rack/slot/3"

    def position_doc(name):
        if name == "input_rack/slot/3":
            return {"name": name, "task_id": stale_lock}
        return {"name": name, "task_id": stale_lock}

    with patch(
        "alab_management.dashboard.position_conflict.sample_view.move_sample",
        move_mock,
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.release_sample_position",
        release_mock,
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.get_sample_position",
        side_effect=lambda position: position_doc(position),
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.get_sample",
        return_value=occupant,
    ):
        clear_position_conflict_blockers(
            [
                {
                    "position": "input_rack/slot/3",
                    "reason": "OCCUPIED",
                    "sample_id": str(sample_id),
                },
                {
                    "position": "input_rack/slot/4",
                    "reason": "LOCKED",
                    "sample_id": None,
                },
            ]
        )

    move_mock.assert_called_once_with(sample_id, None)
    assert release_mock.call_count == 2
    release_mock.assert_any_call("input_rack/slot/3")
    release_mock.assert_any_call("input_rack/slot/4")


def test_clear_keeps_lock_taken_while_sample_is_cleared():
    sample_id = ObjectId()
    new_lock = ObjectId()
    move_mock = MagicMock()
    release_mock = MagicMock()
    occupant = MagicMock()
    occupant.position = "input_rack/slot/5"
    calls = {"n": 0}

    def position_doc(_position):
        calls["n"] += 1
        # First read is before the sample is moved. The second read is after
        # the waiting task has locked the now-empty slot.
        if calls["n"] == 1:
            return {"name": "input_rack/slot/5", "task_id": None}
        return {"name": "input_rack/slot/5", "task_id": new_lock}

    with patch(
        "alab_management.dashboard.position_conflict.sample_view.move_sample",
        move_mock,
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.release_sample_position",
        release_mock,
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.get_sample_position",
        side_effect=position_doc,
    ), patch(
        "alab_management.dashboard.position_conflict.sample_view.get_sample",
        return_value=occupant,
    ):
        clear_position_conflict_blockers(
            [
                {
                    "position": "input_rack/slot/5",
                    "reason": "OCCUPIED",
                    "sample_id": str(sample_id),
                }
            ]
        )

    move_mock.assert_called_once_with(sample_id, None)
    release_mock.assert_not_called()


def test_ensure_skips_empty_diagnosis():
    insert_mock = MagicMock()
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view.insert_request",
        insert_mock,
    ):
        ensure_position_conflict_user_input(
            task_id=ObjectId(),
            resource_request_id=ObjectId(),
            diagnosis={
                "shortages": [],
                "allow_clear": False,
                "clearable_blockers": [],
            },
        )
    insert_mock.assert_not_called()


def test_ensure_position_conflict_offers_unblock_for_blocked():
    insert_mock = MagicMock()
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view.get_pending_request_by_context",
        return_value=None,
    ), patch(
        "alab_management.dashboard.position_conflict.user_input_view.insert_request",
        insert_mock,
    ):
        ensure_position_conflict_user_input(
            task_id=ObjectId(),
            resource_request_id=ObjectId(),
            diagnosis=_blocked_shortage_diagnosis(),
        )

    kwargs = insert_mock.call_args.kwargs
    assert kwargs["options"] == [UNBLOCK_POSITIONS_OPTION]
    assert kwargs["request_context_extra"]["allow_unblock_blocked"] is True
    assert len(kwargs["request_context_extra"]["blocked_blockers"]) == 1
    assert "operator-blocked" in kwargs["prompt"]
    assert "blocked (all jammed)" in kwargs["prompt"]


def test_handle_unblock_calls_unblock_blockers():
    unblock_mock = MagicMock()
    blockers = [
        {
            "position": "input_rack/slot/1",
            "reason": "BLOCKED",
            "blocked_reason": "all jammed",
        }
    ]
    request_doc = {
        "request_context": {
            "action": CLEAR_POSITION_CONFLICT_ACTION,
            "allow_unblock_blocked": True,
            "blocked_blockers": blockers,
        }
    }
    with patch(
        "alab_management.dashboard.position_conflict.unblock_position_conflict_blockers",
        unblock_mock,
    ):
        handle_position_conflict_user_input_response(
            request_doc, UNBLOCK_POSITIONS_OPTION
        )
    unblock_mock.assert_called_once_with(blockers)


def test_connecting_device_is_not_an_operator_pause():
    assert instrument_pause_is_active(
        [
            {
                "pause_status": "PAUSED",
                "attributes": {"connection_status": "connecting"},
            }
        ]
    ) is False
    assert instrument_pause_is_active(
        [{"pause_status": "REQUESTED", "attributes": {}}]
    ) is True


def test_dismiss_position_conflict_prompts_marks_them_waiting():
    update = MagicMock()
    update.modified_count = 2
    collection = MagicMock()
    collection.update_many.return_value = update
    with patch(
        "alab_management.dashboard.position_conflict.user_input_view._input_collection",
        collection,
    ):
        assert dismiss_position_conflict_prompts() == 2
    query = collection.update_many.call_args.args[0]
    change = collection.update_many.call_args.args[1]["$set"]
    assert query["request_context.action"] == CLEAR_POSITION_CONFLICT_ACTION
    assert change["response"] == KEEP_WAITING_OPTION
    assert change["status"] == "fulfilled"


def test_reposition_vial_wait_does_not_need_a_prompt():
    assert shortages_are_only_reposition_vial(
        {
            "shortages": [
                {"prefix": "DASH_reposition_vial", "exact": False, "blockers": []}
            ]
        }
    )
    assert not shortages_are_only_reposition_vial(
        {
            "shortages": [
                {"prefix": "DASH_reposition_vial", "exact": False},
                {"prefix": "DASH_capper/vial_slot", "exact": True},
            ]
        }
    )
    assert not shortages_are_only_reposition_vial({"shortages": []})


def test_powder_station_wait_does_not_need_a_prompt():
    powder_only = {
        "shortages": [
            {"prefix": "DASH_powder_dispensing_xrd", "exact": False, "blockers": []}
        ]
    }
    assert shortages_are_silent_station_wait(powder_only)
    assert not shortages_are_only_reposition_vial(powder_only)
    assert shortages_are_silent_station_wait(
        {
            "shortages": [
                {"prefix": "DASH_reposition_vial", "exact": False},
                {"prefix": "DASH_powder_dispensing_xrd", "exact": False},
            ]
        }
    )
    assert not shortages_are_silent_station_wait(
        {
            "shortages": [
                {"prefix": "DASH_powder_dispensing_xrd", "exact": False},
                {"prefix": "DASH_capper/vial_slot", "exact": True},
            ]
        }
    )
    assert shortages_are_silent_station_wait(
        {
            "shortages": [
                {"prefix": "DASH_shaker/gripper_slot", "exact": False, "blockers": []}
            ]
        }
    )
