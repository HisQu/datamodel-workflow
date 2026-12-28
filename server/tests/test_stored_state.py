"""A stored state's copy is what its server left, whatever the copy's database held before; and
a run builds each state once, for all its workers (tests/stored_state.py). Fictional data only."""

from __future__ import annotations

import subprocess
import sys
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import bson
import pytest
from bson.raw_bson import RawBSONDocument
from pymongo import ASCENDING, DESCENDING, MongoClient

from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.mongo_databases import disposable_mongo_url
from tests.stored_state import DATABASE, StoredState, built_once

if TYPE_CHECKING:
    from dmw.kernel.config import DmwSettings

SERVER: Final = Path(__file__).resolve().parents[1]
LETTER: Final = {
    "_id": "letter",
    "count": bson.Int64(3),
    "year": 1512,
    "at": bson.datetime_ms.DatetimeMS(1),
    "seal": bson.Binary(b"\x00\x01", 5),
    "nested": {"z": 1, "a": None},
}
WORKERS: Final = """
import pytest
from tests.stored_state import built_once

@pytest.mark.parametrize("asker", range(4))
def test_asks(asker, tmp_path_factory, worker_id):
    def build(folder):
        with (folder.parent / "builds").open("a") as builds:
            builds.write("built\\n")
        {build}
        return worker_id
    state = built_once(tmp_path_factory, "letters", build)
    (tmp_path_factory.getbasetemp().parent / f"asked-{{asker}}").write_text(state)
"""

ENDED_WORKER: Final = """
import os, sys
from pathlib import Path
from types import SimpleNamespace
from tests.stored_state import built_once

def build(folder):
    print(folder, flush=True)
    os._exit(3)

built_once(SimpleNamespace(getbasetemp=lambda: Path(sys.argv[1])), "abandoned", build)
"""


def _shape(name: str) -> dict[str, tuple[object, object, list[bytes]]]:
    """Each collection's options, indexes and documents, these in their stored bytes."""
    url = disposable_mongo_url()
    client: MongoClient[dict[str, object]] = MongoClient(url)
    as_sent: MongoClient[RawBSONDocument] = MongoClient(url, document_class=RawBSONDocument)
    with client, as_sent:
        return {
            str(listed["name"]): (
                listed.get("options"),
                {
                    str(index["name"]): (list(index["key"].items()), dict(index))
                    for index in client[name][str(listed["name"])].list_indexes()
                },
                [bytes(document.raw) for document in as_sent[name][str(listed["name"])].find()],
            )
            for listed in client[name].list_collections()
        }


# Spec (gate speed, 28 Dec 2026): a copied state is byte for byte what the server left. The
# database it goes into was leased before: another release's index, an index's other field order
# and a collection the state doesn't hold may be there, empty, and none may stay.
@pytest.mark.mongo_integration
def test_a_copy_is_what_the_server_left_whatever_its_database_held(tmp_path: Path) -> None:
    client: MongoClient[dict[str, object]] = MongoClient(disposable_mongo_url())
    folders = [tmp_path / "source", tmp_path / "copy", tmp_path / "second"]
    for folder in folders:
        folder.mkdir()
    leased: list[DmwSettings] = []
    try:
        leased = [mongo_test_settings(folder) for folder in folders]
        source, copy, second = (client[settings.mongo.database_name] for settings in leased)
        source.command({"create": "log", "capped": True, "size": 4096})
        source["log"].insert_one({"_id": bson.ObjectId(), "at": bson.Timestamp(1, 2)})
        source.command(
            {
                "create": "letters",
                "validator": {"_id": {"$type": "string"}},
                "validationLevel": "moderate",
                "collation": {"locale": "de", "strength": 2},
            }
        )
        source["letters"].create_index([("year", ASCENDING), ("count", DESCENDING)], name="by_year")
        source["letters"].insert_many([LETTER, {"_id": "alone"}])
        source["empty"].create_index(
            "text",
            unique=True,
            name="by_text",
            partialFilterExpression={"text": {"$exists": True}},
            expireAfterSeconds=86_400,
        )
        (folders[0] / "repositories").mkdir()
        (folders[0] / "repositories" / "HEAD").write_bytes(b"ref: refs/heads/main\n")
        left = _shape(source.name)
        copy["letters"].create_index([("count", DESCENDING), ("year", ASCENDING)], name="by_year")
        copy["empty"].create_index("other", name="by_other")
        copy["of_another_release"].create_index("text")

        read = StoredState.read(leased[0], folders[0])
        read.pack(tmp_path / "state.tar.xz", emptied=(), left_out=())
        state = StoredState.unpack(tmp_path / "state.tar.xz", tmp_path / "unpacked")
        read.copy_into(leased[1], folders[1])
        copy["letters"].delete_many({})
        (folders[1] / "repositories" / "HEAD").write_bytes(b"changed\n")
        state.copy_into(leased[2], folders[2])

        assert _shape(second.name) == left, "another test's changes to its copy reached the state"
        assert (folders[2] / "repositories" / "HEAD").read_bytes() == b"ref: refs/heads/main\n"
        assert _shape(copy.name) == {**left, "letters": (*left["letters"][:2], [])}
        assert not (folders[2] / DATABASE).exists()
    finally:
        for settings in leased:
            client.drop_database(settings.mongo.database_name)
            release_test_database(settings)
        client.close()


# Spec (gate speed (b), 28 Dec 2026): a state kept in the public repository leaves out what its
# build must not show: files by path, a collection's documents but not the collection. The same
# state is the same file.
def test_a_packed_state_leaves_out_what_it_is_told_to(tmp_path: Path) -> None:
    left = tmp_path / "left"
    (left / DATABASE).mkdir(parents=True)
    (left / "store" / "empty").mkdir(parents=True)
    for name in ("local.toml", "store/LOG", "store/LOG.old.17", "store/LOCK"):
        (left / name).write_text(name)
    for number, name in enumerate(("sessions", "letters")):
        header = {"name": name, "options": {}, "indexes": {"_id_": [[["_id", 1]], {}]}}
        (left / DATABASE / f"{number:03}").write_bytes(bson.encode(header) + bson.encode(LETTER))
    state, archives = StoredState(left), [tmp_path / "one.tar.xz", tmp_path / "two.tar.xz"]

    for archive in archives:
        state.pack(archive, emptied=["sessions"], left_out=["local.toml", "store/LOG*"])
    StoredState.unpack(archives[0], tmp_path / "kept")

    kept = {path.relative_to(tmp_path / "kept").as_posix() for path in tmp_path.glob("kept/**/*")}
    assert kept == {
        *("store", "store/LOCK", "store/empty", DATABASE, f"{DATABASE}/000", f"{DATABASE}/001")
    }
    sessions, letters = (
        bson.decode_all((tmp_path / "kept" / DATABASE / number).read_bytes())
        for number in ("000", "001")
    )
    assert [document["name"] for document in sessions] == ["sessions"]
    assert [document.get("name", "a document") for document in letters] == ["letters", "a document"]
    assert archives[0].read_bytes() == archives[1].read_bytes()


# Spec (the orchestrator, 28 Dec 2026): unpacking a stored state places nothing outside its folder.
@pytest.mark.parametrize("kind", ["path", "link"])
def test_a_state_with_a_member_outside_its_folder_is_refused(tmp_path: Path, kind: str) -> None:
    archive = tmp_path / "hostile.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        member = tarfile.TarInfo("../outside" if kind == "path" else "inside")
        if kind == "link":
            member.type, member.linkname = tarfile.SYMTYPE, "../outside"
        tar.addfile(member)

    with pytest.raises(tarfile.FilterError):
        StoredState.unpack(archive, tmp_path / "state")

    assert not (tmp_path / "outside").exists()
    assert not (tmp_path / "state" / "inside").is_symlink()


# Spec (gate speed, 28 Dec 2026): each library state is built once a run, though each worker has
# session fixtures of its own; a build that fails fails every test that needs it, with its reason,
# and isn't tried again by each.
@pytest.mark.parametrize("fails", [False, True])
def test_a_run_builds_a_state_once_for_all_its_workers(tmp_path: Path, *, fails: bool) -> None:
    module = tmp_path / "test_askers.py"
    module.write_text(
        WORKERS.format(build="pytest.fail('no letters')" if fails else "pass"), encoding="utf-8"
    )
    root = tmp_path / "root"

    ran = subprocess.run(  # noqa: S603 - this Python's pytest, on the module above
        [
            *(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--numprocesses=2"),
            *(f"--rootdir={tmp_path}", f"--basetemp={root}", str(module)),
        ],
        cwd=SERVER,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert (root / "builds").read_text(encoding="utf-8") == "built\n", ran.stdout
    answers = {path.read_text(encoding="utf-8") for path in root.glob("asked-*")}
    assert len(answers) == (0 if fails else 1), ran.stdout
    assert ("4 failed" if fails else "4 passed") in ran.stdout, ran.stdout
    assert ran.stdout.count("no letters") >= (4 if fails else 0), ran.stdout


# Spec (gate speed, 28 Dec 2026): a state built for one release is never another's.
def test_another_name_is_another_build(tmp_path_factory: pytest.TempPathFactory) -> None:
    first, other, again = (
        built_once(tmp_path_factory, f"installed-{release}", lambda folder: folder.name)
        for release in ("earlier", "later", "earlier")
    )

    assert first == again
    assert first != other


# Spec (review 1 of the package, 28 Dec 2026): the hang guard ends a worker without its cleanup, so
# a server it started may run on; the next build never uses the folder that server writes into.
def test_a_build_whose_worker_ended_is_built_again_in_another_folder(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    ended = subprocess.run(  # noqa: S603 - this Python, on the script above
        [sys.executable, "-c", ENDED_WORKER, str(tmp_path_factory.getbasetemp())],
        cwd=SERVER,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert ended.returncode == 3, ended.stderr
    abandoned = Path(ended.stdout.strip())

    built = built_once(tmp_path_factory, "abandoned", lambda folder: folder)

    assert built != abandoned
    assert abandoned.is_dir()
    assert list(built.iterdir()) == []
