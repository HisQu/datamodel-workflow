"""A test server's stored state, built once and copied into each test that starts from it.

A costly fictional setup (seeding a library through the API) runs once per session; every test
gets its own copy of the resulting database and folder, so tests stay independent. The copy is
exact: collections with their options, indexes and documents, and every file the server wrote.
Only for tests marked `mongo_integration`.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pymongo import IndexModel, MongoClient

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config import DmwSettings

LOCAL_CONFIGURATION: Final = "local.toml"
"""Each test writes its own settings file; it is not part of the stored state."""
_INDEX_FIELDS_NOT_OPTIONS: Final = frozenset({"key", "v", "ns"})


@dataclass(frozen=True, slots=True)
class StoredState:
    """A closed test server's database and the folder its settings placed files in."""

    connection_url: str
    database_name: str
    directory: Path

    @classmethod
    def of(cls, settings: DmwSettings, directory: Path) -> StoredState:
        """The state of the server that ran with `settings`; call it after the server stopped."""
        return cls(
            connection_url=settings.mongo.connection_url.get_secret_value(),
            database_name=settings.mongo.database_name,
            directory=directory,
        )

    def copy_into(self, settings: DmwSettings, directory: Path) -> None:
        """Copy the state into the empty database of `settings` and into `directory`."""
        client: MongoClient[dict[str, object]] = MongoClient(self.connection_url)
        with client:
            source = client[self.database_name]
            target = client[settings.mongo.database_name]
            for collection in source.list_collections():
                name = str(collection["name"])
                target.create_collection(name, **dict(collection.get("options") or {}))
                indexes = [
                    IndexModel(
                        list(index["key"].items()),
                        **{k: v for k, v in index.items() if k not in _INDEX_FIELDS_NOT_OPTIONS},
                    )
                    for index in source[name].list_indexes()
                    if index["name"] != "_id_"
                ]
                if indexes:
                    target[name].create_indexes(indexes)
                if documents := list(source[name].find()):
                    target[name].insert_many(documents)
        for entry in self.directory.iterdir():
            if entry.name == LOCAL_CONFIGURATION:
                continue
            if entry.is_dir():
                shutil.copytree(entry, directory / entry.name, dirs_exist_ok=True)
            else:
                shutil.copy2(entry, directory / entry.name)
