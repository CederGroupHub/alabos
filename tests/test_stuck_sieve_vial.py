"""Vial removed clears the sample after a stuck sieve cap."""

from unittest.mock import MagicMock, patch

from bson import ObjectId

from alab_management.dashboard.stuck_sieve_vial import (
    SET_ASIDE_METADATA_KEY,
    STUCK_SIEVE_VIAL_ACTION,
    VIAL_REMOVED_OPTION,
    handle_stuck_sieve_vial_response,
)


def test_vial_removed_clears_the_sample_position():
    sample_id = ObjectId()
    sample_view = MagicMock()
    with patch(
        "alab_management.dashboard.stuck_sieve_vial.SampleView",
        return_value=sample_view,
    ):
        handle_stuck_sieve_vial_response(
            {
                "request_context": {
                    "action": STUCK_SIEVE_VIAL_ACTION,
                    "sample_id": str(sample_id),
                }
            },
            VIAL_REMOVED_OPTION,
        )
    sample_view.move_sample.assert_called_once_with(sample_id, None)
    sample_view.update_sample_metadata.assert_called_once_with(
        sample_id, {SET_ASIDE_METADATA_KEY: True}
    )


def test_other_responses_leave_the_sample():
    sample_view = MagicMock()
    with patch(
        "alab_management.dashboard.stuck_sieve_vial.SampleView",
        return_value=sample_view,
    ):
        handle_stuck_sieve_vial_response(
            {"request_context": {"action": "something_else"}},
            VIAL_REMOVED_OPTION,
        )
    sample_view.move_sample.assert_not_called()
