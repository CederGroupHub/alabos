"""Operator notice after a sieve cap will not unscrew."""

from typing import Any

from bson import ObjectId

from alab_management.sample_view.sample_view import SampleView

STUCK_SIEVE_VIAL_ACTION = "stuck_sieve_vial_removed"
VIAL_REMOVED_OPTION = "Vial removed"
SET_ASIDE_METADATA_KEY = "stuck_sieve_cap_set_aside"


def handle_stuck_sieve_vial_response(request_doc: dict[str, Any], response: str) -> None:
    """Clear the sample position once the operator has taken the vial out."""
    context = request_doc.get("request_context") or {}
    if context.get("action") != STUCK_SIEVE_VIAL_ACTION:
        return
    if response != VIAL_REMOVED_OPTION:
        return
    sample_id = context.get("sample_id")
    if not sample_id:
        return
    sample_view = SampleView()
    sample_oid = ObjectId(sample_id)
    sample_view.move_sample(sample_oid, None)
    sample_view.update_sample_metadata(sample_oid, {SET_ASIDE_METADATA_KEY: True})
