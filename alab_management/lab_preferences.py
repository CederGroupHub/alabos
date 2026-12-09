"""Persistent lab-wide preferences for the AlabOS dashboard / submissions.

Stored as a single document in Mongo ``lab_preferences`` (id ``default``).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from alab_management.utils.data_objects import get_collection
from alab_management.utils.time import utc_now

COLLECTION = "lab_preferences"
DOC_ID = "default"

# expand_composites=True  → Recover/XRD/Ending become leaf chains (cross-sample
#                           leaf scheduling; current modular default).
# expand_composites=False → keep monolith composites (one sample tends to run
#                           start-to-end through that stage before another).
DEFAULT_PREFERENCES: dict[str, Any] = {
    "expand_composites": True,
}

_ALLOWED_KEYS = frozenset(DEFAULT_PREFERENCES)


def _collection():
    return get_collection(COLLECTION)


def get_lab_preferences() -> dict[str, Any]:
    """Return lab preferences merged over defaults."""
    doc = _collection().find_one({"_id": DOC_ID}) or {}
    out = deepcopy(DEFAULT_PREFERENCES)
    for key in _ALLOWED_KEYS:
        if key in doc:
            out[key] = doc[key]
    return out


def set_lab_preferences(patch: dict[str, Any]) -> dict[str, Any]:
    """Merge ``patch`` into stored preferences; return the full document values."""
    if not isinstance(patch, dict):
        raise TypeError("preferences patch must be a dict")
    unknown = set(patch) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown preference keys: {sorted(unknown)}")

    updates: dict[str, Any] = {}
    if "expand_composites" in patch:
        updates["expand_composites"] = bool(patch["expand_composites"])

    if updates:
        updates["last_updated"] = utc_now()
        _collection().update_one(
            {"_id": DOC_ID},
            {"$set": updates},
            upsert=True,
        )
    return get_lab_preferences()


def expand_composites_enabled() -> bool:
    """Whether new submissions should expand Recover/XRD/Ending into leaves."""
    return bool(get_lab_preferences().get("expand_composites", True))
