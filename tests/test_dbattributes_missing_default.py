"""A new device list/dict attribute must appear on first read, not raise KeyError."""

from alab_management.device_view.dbattributes import DictInDatabase, ListInDatabase


class _Collection:
    def __init__(self, document):
        self.document = document
        self.updates = []

    def find_one(self, _query, projection=None):
        if projection is None:
            return dict(self.document)
        projected = {"_id": self.document.get("_id", 1)}
        for path in projection:
            cursor = self.document
            found = True
            for key in path.split("."):
                if not isinstance(cursor, dict) or key not in cursor:
                    found = False
                    break
                cursor = cursor[key]
            if not found:
                continue
            dest = projected
            keys = path.split(".")
            for key in keys[:-1]:
                dest = dest.setdefault(key, {})
            dest[keys[-1]] = cursor
        return projected

    def update_one(self, _query, update):
        self.updates.append(update)
        for path, value in update.get("$set", {}).items():
            dest = self.document
            keys = path.split(".")
            for key in keys[:-1]:
                dest = dest.setdefault(key, {})
            dest[keys[-1]] = value


def test_missing_list_attribute_seeds_default():
    collection = _Collection({"_id": 1, "name": "rack", "attributes": {}})
    stored = ListInDatabase(collection, "rack", "force_failed_scaps", [])
    assert list(stored) == []
    assert collection.document["attributes"]["force_failed_scaps"] == []


def test_missing_dict_attribute_seeds_default():
    collection = _Collection({"_id": 1, "name": "rack", "attributes": {}})
    stored = DictInDatabase(collection, "rack", "booked_scaps", {})
    assert dict(stored.items()) == {}
    assert collection.document["attributes"]["booked_scaps"] == {}
