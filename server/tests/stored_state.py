"""A test server's stored state, built once and copied into each test that starts from it.

A costly fictional setup (seeding a library through the API) runs once; every test gets its own
copy of the resulting database and folder, so tests stay independent. The copy is exact:
collections with their options, indexes and documents, and every file the server wrote. A state
is a folder, so the workers of a run can share one (`built_once`). Only for tests marked
`mongo_integration`.
"""

from __future__ import annotations

import importlib
import io
import os
import pickle
import shutil
import sys
import tarfile
import tempfile
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Self

import bson
from bson.codec_options import CodecOptions
from bson.raw_bson import RawBSONDocument
from pydantic import TypeAdapter
from pymongo import IndexModel, MongoClient

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Mapping

    import pytest
    from pymongo.database import Database

    from dmw.kernel.config import DmwSettings

LOCAL_CONFIGURATION: Final = "local.toml"
"""Each test writes its own settings file; it is not part of the stored state."""
DATABASE: Final = "stored-database"
"""The state's database, in its folder: a BSON file for each collection, whose first document is
its definition and whose others are its documents as MongoDB sent them."""
BUILT_WITHIN_SECONDS: Final = 2400.0
"""How long a worker waits for a state another builds. It only stops a hang: above the bound a
library install ends itself at (1800 s), below the one its tests get (3000 s)."""
_INDEX_FIELDS_NOT_OPTIONS: Final = frozenset({"key", "v", "ns"})
_AS_SENT: Final = CodecOptions(document_class=RawBSONDocument)
_SCRIPTS: Final = Path(__file__).resolve().parents[2] / "scripts"


@dataclass(frozen=True, slots=True)
class _Definition:
    """What a collection is beside its documents. Two are equal when MongoDB would treat them
    alike: an index's fields in their order, its options in any."""

    name: str
    options: dict[str, object]
    indexes: dict[str, tuple[list[tuple[str, int | str]], dict[str, object]]]
    """Each index's fields and options, by its name."""

    @classmethod
    def read(cls, database: Database[dict[str, object]], listed: Mapping[str, object]) -> Self:
        """The one of a collection that `list_collections` listed."""
        name, options = str(listed["name"]), listed.get("options")
        indexes = {
            str(index["name"]): (
                list(index["key"].items()),
                {
                    key: value
                    for key, value in index.items()
                    if key not in _INDEX_FIELDS_NOT_OPTIONS
                },
            )
            for index in database[name].list_indexes()
        }
        return cls(name, dict(options) if isinstance(options, dict) else {}, indexes)

    def create_in(self, database: Database[dict[str, object]]) -> None:
        database.command({"create": self.name, **self.options})
        indexes = [
            IndexModel(fields, **options)
            for name, (fields, options) in self.indexes.items()
            if name != "_id_"
        ]
        if indexes:
            database[self.name].create_indexes(indexes)


_DEFINITION: Final = TypeAdapter(_Definition)


@dataclass(frozen=True, slots=True)
class StoredState:
    """A stopped test server's files and database, in `directory`. No server runs on it."""

    directory: Path

    @classmethod
    def read(cls, settings: DmwSettings, directory: Path) -> StoredState:
        """The state of the server that ran with `settings` and placed its files in `directory`,
        its database stored beside them; call it after the server stopped."""
        stored = directory / DATABASE
        stored.mkdir()
        client, as_sent = _clients(settings)
        with client, as_sent:
            source = client[settings.mongo.database_name]
            for number, listed in enumerate(source.list_collections()):
                definition = _Definition.read(source, listed)
                with (stored / f"{number:03}").open("wb") as file:
                    file.write(bson.encode(asdict(definition)))
                    for document in as_sent[source.name][definition.name].find():
                        file.write(document.raw)
        return cls(directory)

    def copy_into(self, settings: DmwSettings, directory: Path) -> None:
        """Copy the state into the database of `settings`, which holds no document, and into
        `directory`. A leased database may keep empty collections from an earlier test
        (tests/mongo_databases.py): each that differs from this state's is dropped first."""
        client, as_sent = _clients(settings)
        with client, as_sent:
            target = client[settings.mongo.database_name]
            found = [_Definition.read(target, listed) for listed in target.list_collections()]
            left = {definition.name: definition for definition in found}
            for path in sorted((self.directory / DATABASE).iterdir()):
                with path.open("rb") as file:
                    definition = _DEFINITION.validate_python(next(bson.decode_file_iter(file)))
                    documents = list(bson.decode_file_iter(file, _AS_SENT))
                if left.pop(definition.name, None) != definition:
                    target.drop_collection(definition.name)
                    definition.create_in(target)
                if documents:
                    as_sent[target.name][definition.name].insert_many(documents)
            for name in left:
                target.drop_collection(name)
        for entry in self.directory.iterdir():
            if entry.name in {LOCAL_CONFIGURATION, DATABASE}:
                continue
            if entry.is_dir():
                shutil.copytree(entry, directory / entry.name, dirs_exist_ok=True)
            else:
                shutil.copy2(entry, directory / entry.name)

    def pack(self, archive: Path, *, emptied: Collection[str], left_out: Collection[str]) -> None:
        """The state as one file, the same bytes for the same state. The collections `emptied`
        keep their definition alone; files whose path matches a pattern of `left_out` stay out."""
        with tarfile.open(archive, "w:xz", preset=9) as tar:
            for path in sorted(self.directory.rglob("*")):
                name = path.relative_to(self.directory)
                if any(name.full_match(pattern) for pattern in left_out):
                    continue
                member = tarfile.TarInfo(name.as_posix())
                if path.is_dir():
                    member.type, member.mode = tarfile.DIRTYPE, 0o755
                    tar.addfile(member)
                    continue
                content = path.read_bytes()
                if name.parts[0] == DATABASE:
                    definition = next(bson.decode_file_iter(io.BytesIO(content)))
                    if definition["name"] in emptied:
                        content = bson.encode(definition)
                member.size = len(content)
                tar.addfile(member, io.BytesIO(content))

    @classmethod
    def unpack(cls, archive: Path, directory: Path) -> StoredState:
        """The state `pack` wrote, in the empty `directory`. Reading it runs nothing, and a member
        that would land outside `directory` is refused (tarfile's data filter)."""
        with tarfile.open(archive, "r:xz") as tar:
            tar.extractall(directory, filter="data")
        return cls(directory)


def built_once[T](factory: pytest.TempPathFactory, name: str, build: Callable[[Path], T]) -> T:
    """What `build` returned for `name`, built once a run in an empty folder of its own and
    unpickled for every caller: xdist's workers each have their own session fixtures, so the first
    worker that asks builds it and the others wait. `name` holds every input that may differ
    within a run. A build that failed fails every caller, with its reason. One whose worker ended
    is built again, in another folder: a server it started may still write into the first."""
    run = factory.getbasetemp()
    if "PYTEST_XDIST_WORKER" in os.environ:  # each worker's root is a folder of the run's
        run = run.parent
    result, failure = (run / f"{name}{suffix}" for suffix in (".result", ".failure"))
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    held_lock = importlib.import_module("gate_runner.snapshot").held_lock
    with held_lock(run / f"{name}.lock", BUILT_WITHIN_SECONDS):
        if failure.is_file():
            message = f"{name} was not built:\n{failure.read_text(encoding='utf-8')}"
            raise AssertionError(message)
        if not result.is_file():
            try:
                built = pickle.dumps(build(Path(tempfile.mkdtemp(prefix=f"{name}-", dir=run))))
            except BaseException:  # pytest.fail's too, which is no Exception
                failure.write_text(traceback.format_exc(), encoding="utf-8")
                raise
            unfinished = result.with_suffix(".unfinished")
            unfinished.write_bytes(built)
            unfinished.replace(result)
    built_here: T = pickle.loads(result.read_bytes())  # noqa: S301 - this run wrote it
    return built_here


def _clients(
    settings: DmwSettings,
) -> tuple[MongoClient[dict[str, object]], MongoClient[RawBSONDocument]]:
    """The settings' MongoDB, read as values and as the bytes it sends."""
    url = settings.mongo.connection_url.get_secret_value()
    return MongoClient(url), MongoClient(url, document_class=RawBSONDocument)
