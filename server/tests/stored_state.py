"""A test server's stored state, built once and copied into each test that starts from it.

A costly fictional setup (seeding a library through the API) runs once per session; every test
gets its own copy of the resulting database and folder, so tests stay independent. The copy is
exact: collections with their options, indexes and documents, and every file the server wrote.
Only for tests marked `mongo_integration`.
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pymongo import IndexModel, MongoClient

if TYPE_CHECKING:
    from pathlib import Path

    from pymongo.database import Database

    from dmw.kernel.config import DmwSettings

LOCAL_CONFIGURATION: Final = "local.toml"
"""Each test writes its own settings file; it is not part of the stored state."""
_INDEX_FIELDS_NOT_OPTIONS: Final = frozenset({"key", "v", "ns"})


@dataclass(frozen=True, slots=True)
class StoredCollection:
    name: str
    options: dict[str, object]
    indexes: tuple[IndexModel, ...]
    documents: tuple[dict[str, object], ...]


@dataclass(frozen=True, slots=True)
class StoredState:
    """A stopped test server's database, read once, and the folder its settings placed files in."""

    collections: tuple[StoredCollection, ...]
    directory: Path

    @classmethod
    def read(cls, settings: DmwSettings, directory: Path) -> StoredState:
        """The state of the server that ran with `settings`; call it after the server stopped."""
        client: MongoClient[dict[str, object]] = MongoClient(_url(settings))
        with client:
            source = client[settings.mongo.database_name]
            collections = tuple(
                _stored_collection(source, collection) for collection in source.list_collections()
            )
        return cls(collections, directory)

    def copy_into(self, settings: DmwSettings, directory: Path) -> None:
        """Copy the state into the empty database of `settings` and into `directory`. A leased
        database may keep empty plain collections from an earlier test (tests/mongo_databases.py);
        their indexes must match the stored ones, or creating them fails."""
        client: MongoClient[dict[str, object]] = MongoClient(_url(settings))
        with client:
            target = client[settings.mongo.database_name]
            existing = set(target.list_collection_names())
            for collection in self.collections:
                if collection.name not in existing or collection.options:
                    target.drop_collection(collection.name)
                    target.command({"create": collection.name, **collection.options})
                if collection.indexes:
                    target[collection.name].create_indexes(list(collection.indexes))
                if collection.documents:
                    target[collection.name].insert_many(collection.documents)
        for entry in self.directory.iterdir():
            if entry.name == LOCAL_CONFIGURATION:
                continue
            if entry.is_dir():
                shutil.copytree(entry, directory / entry.name, dirs_exist_ok=True)
            else:
                shutil.copy2(entry, directory / entry.name)


def _stored_collection(
    source: Database[dict[str, object]], listed: Mapping[str, object]
) -> StoredCollection:
    name = str(listed["name"])
    indexes = tuple(
        IndexModel(
            list(index["key"].items()),
            **{key: value for key, value in index.items() if key not in _INDEX_FIELDS_NOT_OPTIONS},
        )
        for index in source[name].list_indexes()
        if index["name"] != "_id_"
    )
    options = listed.get("options")
    return StoredCollection(
        name,
        dict(options) if isinstance(options, Mapping) else {},
        indexes,
        tuple(source[name].find()),
    )


def _url(settings: DmwSettings) -> str:
    return settings.mongo.connection_url.get_secret_value()
