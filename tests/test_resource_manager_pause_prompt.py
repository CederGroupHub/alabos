"""Paused instruments should not raise position-conflict prompts."""

from unittest.mock import MagicMock

from bson import ObjectId

from alab_management.resource_manager.resource_manager import ResourceManager


def _manager(paused_devices):
    manager = ResourceManager.__new__(ResourceManager)
    manager.device_view = MagicMock()
    manager.device_view.get_paused_devices.return_value = list(paused_devices)
    manager.device_view.get_device.side_effect = lambda name: paused_devices[name]
    manager.sample_view = MagicMock()
    return manager


def test_paused_instrument_skips_position_conflict_prompt():
    manager = _manager(
        {"DASH_arm_JEEVES": {"pause_status": "PAUSED", "attributes": {}}}
    )
    manager._prompt_position_conflict_if_needed(
        task_id=ObjectId(),
        sample_positions_request=[],
        exact_positions=set(),
        resource_request_id=ObjectId(),
    )
    manager.sample_view.diagnose_sample_position_shortage.assert_not_called()


def test_connecting_pause_still_reports_position_conflict(monkeypatch):
    manager = _manager(
        {
            "DASH_arm_JEEVES": {
                "pause_status": "PAUSED",
                "attributes": {"connection_status": "connecting"},
            }
        }
    )
    prompted = {}

    def ensure(**kwargs):
        prompted["called"] = True

    monkeypatch.setattr(
        "alab_management.resource_manager.resource_manager.ensure_position_conflict_user_input",
        ensure,
    )
    manager.sample_view.diagnose_sample_position_shortage.return_value = {
        "shortages": []
    }
    manager._prompt_position_conflict_if_needed(
        task_id=ObjectId(),
        sample_positions_request=[],
        exact_positions=set(),
        resource_request_id=ObjectId(),
    )
    assert prompted["called"] is True


def test_reposition_vial_wait_does_not_create_a_prompt(monkeypatch):
    manager = _manager({})
    prompted = {}

    def ensure(**kwargs):
        prompted["called"] = True

    monkeypatch.setattr(
        "alab_management.resource_manager.resource_manager.ensure_position_conflict_user_input",
        ensure,
    )
    manager.sample_view.diagnose_sample_position_shortage.return_value = {
        "shortages": [{"prefix": "DASH_reposition_vial", "exact": False}]
    }
    manager._prompt_position_conflict_if_needed(
        task_id=ObjectId(),
        sample_positions_request=[],
        exact_positions=set(),
        resource_request_id=ObjectId(),
    )
    assert "called" not in prompted
