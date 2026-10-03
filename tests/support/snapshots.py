"""Offline contracts for shared immutable Mongo snapshot storage."""

from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.datamodel.snapshots.models import PinnedSource
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.runtime.snapshot_content_cache import MongoSnapshotCache


class Collection:
    def __init__(self) -> None:
        self.data: dict[str, dict] = {}

    def find_one(self, selector: dict) -> dict | None:
        return next(
            (
                deepcopy(value)
                for value in self.data.values()
                if all(
                    (k not in value) if v == {"$exists": False} else value.get(k) == v
                    for k, v in selector.items()
                )
            ),
            None,
        )

    def insert_one(self, document: dict) -> None:
        if document["_id"] in self.data:
            raise DuplicateKeyError("duplicate")
        self.data[document["_id"]] = deepcopy(document)

    def update_one(self, selector: dict, update: dict) -> SimpleNamespace:
        found = self.find_one(selector)
        if found is None:
            return SimpleNamespace(matched_count=0)
        self.data[found["_id"]].update(update["$set"])
        for key, amount in update.get("$inc", {}).items():
            self.data[found["_id"]][key] += amount
        return SimpleNamespace(matched_count=1)

    def update_many(self, selector: dict, update: dict) -> None:
        for value in self.data.values():
            if all(value.get(k) == v for k, v in selector.items()):
                for key, amount in update.get("$inc", {}).items():
                    value[key] += amount
                value.update(update.get("$set", {}))


def cache() -> MongoSnapshotCache:
    return MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection()
    )


def cached_resolver(sources):
    """Production offline reader with the shared in-memory Mongo contract fake."""
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
    from datamodel_workflow.runtime.snapshot_source import SnapshotSource

    store = cache()
    for source in sources:
        store.put_source(source)

    def no_network(*args, **kwargs):
        raise AssertionError("frozen source reads must not fetch")

    return SnapshotResolver(
        SnapshotSource(store, no_network),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )


def pinned(content: bytes = b"hello") -> PinnedSource:
    return PinnedSource(
        repository="HisQu/Repo", commit_sha="a" * 40, path="core/a.ttl", content=content
    )


def catalog() -> SnapshotCatalog:
    return SnapshotCatalog.model_validate(
        {
            "root_module_ids": ["a"],
            "modules": [
                {
                    "module_id": "a",
                    "ontology_iri": "https://example.org/a",
                    "tbox": {
                        "repository": "HisQu/Repo",
                        "ref_type": "branch",
                        "ref_name": "main",
                        "path": "core/a.ttl",
                    },
                }
            ],
        }
    )


def no_linked_data(url, policy):
    raise AssertionError("linked data transport must be explicitly scripted")
