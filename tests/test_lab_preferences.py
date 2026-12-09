"""Lab-wide preference storage used by Lab settings + submissions."""

from __future__ import annotations

from alab_management.lab_preferences import (
    DEFAULT_PREFERENCES,
    DOC_ID,
    expand_composites_enabled,
    get_lab_preferences,
    set_lab_preferences,
)


def test_defaults_when_missing(monkeypatch):
    class _Fake:
        def find_one(self, *_a, **_k):
            return None

    monkeypatch.setattr(
        "alab_management.lab_preferences._collection", lambda: _Fake()
    )
    assert get_lab_preferences() == DEFAULT_PREFERENCES
    assert expand_composites_enabled() is True


def test_set_expand_composites_roundtrip(monkeypatch):
    store: dict = {}

    class _Fake:
        def find_one(self, query):
            return store.get(query.get("_id"))

        def update_one(self, query, update, upsert=False):
            _id = query["_id"]
            doc = store.get(_id, {"_id": _id})
            doc.update(update.get("$set") or {})
            store[_id] = doc
            return None

    monkeypatch.setattr(
        "alab_management.lab_preferences._collection", lambda: _Fake()
    )
    out = set_lab_preferences({"expand_composites": False})
    assert out["expand_composites"] is False
    assert expand_composites_enabled() is False
    assert store[DOC_ID]["expand_composites"] is False

    out = set_lab_preferences({"expand_composites": True})
    assert out["expand_composites"] is True
    assert expand_composites_enabled() is True


def test_unknown_key_rejected(monkeypatch):
    class _Fake:
        def find_one(self, *_a, **_k):
            return None

        def update_one(self, *_a, **_k):
            raise AssertionError("should not write")

    monkeypatch.setattr(
        "alab_management.lab_preferences._collection", lambda: _Fake()
    )
    try:
        set_lab_preferences({"not_a_real_key": 1})
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "Unknown preference" in str(exc)
