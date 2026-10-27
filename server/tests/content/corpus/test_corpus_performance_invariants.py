"""Batching and indexes preserve exact corpus bytes, ordering and immutable versions."""

from __future__ import annotations

import shutil
import subprocess
import zlib
from datetime import datetime, tzinfo
from typing import TYPE_CHECKING, override

import pytest

from dmw.content.corpus.corpus_repository import (
    read_corpus_state,
    read_indexed_document,
)
from dmw.content.corpus.import_indexes import CorpusImportIndexes
from dmw.content.corpus.import_input import ImportMode
from dmw.content.corpus.import_planning import (
    CorpusImportPlan,
    CorpusImportRequest,
    CorpusState,
    plan_corpus_import,
)
from dmw.content.corpus.review_indexes import CorpusReviewIndexes, comparison_index
from dmw.content.corpus.serialisation import CorpusManifest, serialise_manifest
from dmw.content.corpus.tree_layout import CORPUS_MANIFEST_PATH, document_path
from dmw.content.versioning import pygit2_store, pygit2_tree_writes
from dmw.content.versioning.blob_pack import write_blob_packs
from dmw.content.versioning.ports import CommitDescription, NewCommit, RepositoryPath, WriteFile
from dmw.content.versioning.pygit2_store import CommitterIdentity, Pygit2VersionStoreProvider
from dmw.content.versioning.pygit2_tree_writes import PACKED_WRITE_MINIMUM
from dmw.content.versioning.repository_layout import repository_directory
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.fictional_corpora import (
    REGISTER_RECORDS,
    REGISTER_SEGMENTATION,
    REGISTER_WITH_SENTENCES_SEGMENTATION,
)
from tests.content.support import version_store_provider

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.versioning.ports import VersionStore

DESCRIPTION = CommitDescription("Fictional corpus performance fixture", None)
COLLECTION = CollectionId.generate()


@pytest.mark.parametrize("durable", [False, True])
def test_packed_blobs_reopen_with_exact_ids_and_survive_small_edits(
    tmp_path: Path, *, durable: bool
) -> None:

    provider = Pygit2VersionStoreProvider(
        root_directory=tmp_path,
        main_branch_name="main",
        committer=CommitterIdentity("Fictional", "fictional@invalid"),
        synchronise_writes_to_disk=durable,
    )
    collection = CollectionId.generate()
    store = provider.create(collection)
    files = tuple(
        WriteFile(RepositoryPath(f"documents/aa/file-{i}.json"), b"x" * ((i % 510) * 17))
        for i in range(520)
    )
    first = store.write_commit(NewCommit((), None, files, DESCRIPTION))
    reopened = provider.open(collection)
    assert len(reopened.list_files(first, None)) == len(files)
    for file in files:
        stored = reopened.read_file(first, file.path)
        assert stored is not None
        assert stored.blob == store.blob_id_of(file.content)
        assert reopened.read_blob(stored.blob) == file.content
    edited = WriteFile(files[0].path, b"changed")
    second = reopened.write_commit(NewCommit((first,), first, (edited,), DESCRIPTION))
    assert reopened.read_file(first, edited.path) != reopened.read_file(second, edited.path)
    assert len(reopened.changed_files(first, second)) == 1


def test_packed_and_loose_writes_make_the_same_trees_and_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The pack path changes how blobs are stored, never which objects a commit names."""
    files = tuple(
        WriteFile(RepositoryPath(f"documents/{i % 7}/fictional-{i}.json"), b"y" * (i % 300))
        for i in range(PACKED_WRITE_MINIMUM + 9)
    )
    # A frozen clock, so equal trees must give equal commit IDs.
    monkeypatch.setattr(pygit2_store, "datetime", _FrozenClock)
    commits: list[str] = []
    for directory, minimum in (("packed", PACKED_WRITE_MINIMUM), ("loose", len(files) + 1)):
        monkeypatch.setattr(pygit2_tree_writes, "PACKED_WRITE_MINIMUM", minimum)
        store = version_store_provider(tmp_path / directory).create(COLLECTION)
        commits.append(str(store.write_commit(NewCommit((), None, files, DESCRIPTION))))
    assert commits[0] == commits[1]
    packed = repository_directory(tmp_path / "packed", COLLECTION) / "objects"
    loose_kinds = {
        zlib.decompress(path.read_bytes()).split(b" ")[0] for path in packed.glob("??/*")
    }
    assert loose_kinds == {b"tree", b"commit"}, "a packed write leaves no loose blobs"


def test_blob_packs_split_below_the_limit_and_satisfy_git(tmp_path: Path) -> None:
    store = version_store_provider(tmp_path).create(COLLECTION)
    repository = repository_directory(tmp_path, COLLECTION)
    contents = [f"fictional blob {i}".encode() * 40 for i in range(30)]
    write_blob_packs(repository, [*contents, contents[0]], durable=True, maximum_pack_bytes=400)
    indexes = sorted((repository / "objects" / "pack").glob("*.idx"))
    assert len(indexes) > 1
    assert not list((repository / "objects" / "pack").glob("tmp_*"))
    for content in contents:
        assert store.read_blob(store.blob_id_of(content)) == content
    git = shutil.which("git")
    if git is None:
        return
    for index in indexes:
        verified = subprocess.run(  # noqa: S603 - fixed Git command on a test repository
            [git, "verify-pack", str(index)], capture_output=True, check=False
        )
        assert verified.returncode == 0, verified.stderr


class _FrozenClock(datetime):
    @override
    @classmethod
    def now(cls, tz: tzinfo | None = None) -> _FrozenClock:
        return cls(2026, 10, 21, 12, 0, tzinfo=tz)


def test_import_index_advances_without_reading_old_bodies_and_keeps_plan_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = version_store_provider(tmp_path)
    collection = CollectionId.generate()
    store = provider.create(collection)
    first = store.write_commit(
        NewCommit(
            (),
            None,
            (
                WriteFile(
                    CORPUS_MANIFEST_PATH,
                    serialise_manifest(CorpusManifest(collection, REGISTER_SEGMENTATION)),
                ),
            ),
            DESCRIPTION,
        )
    )
    indexes = CorpusImportIndexes()
    base = CollectionVersionRef(collection, first)
    initial = indexes.at(store, base)
    request = CorpusImportRequest(REGISTER_RECORDS, ImportMode.UPSERT, None)
    plan = plan_corpus_import(
        initial,
        request,
        blob_id_of=store.blob_id_of,
        new_item_id=ItemId.generate,
        maximum_segment_depth=20,
    )
    second = store.write_commit(NewCommit((first,), first, plan.changes, DESCRIPTION))
    version = CollectionVersionRef(collection, second)
    indexes.advance(store, base, version, plan)
    indexed = indexes.at(store, version)
    loaded = read_corpus_state(store, second)
    for mode, segmentation in [
        (ImportMode.UPSERT, None),
        (ImportMode.REPLACE_ALL, None),
        (ImportMode.UPSERT, REGISTER_WITH_SENTENCES_SEGMENTATION),
    ]:
        update = CorpusImportRequest(REGISTER_RECORDS[:1], mode, segmentation)

        def planned(state: CorpusState, update: CorpusImportRequest = update) -> CorpusImportPlan:
            return plan_corpus_import(
                state,
                update,
                blob_id_of=store.blob_id_of,
                new_item_id=ItemId.generate,
                maximum_segment_depth=20,
                read_document=lambda entry: read_indexed_document(store, entry),
            )

        assert planned(indexed) == planned(loaded)

    def no_body_read(*_args: object) -> None:
        pytest.fail("An unchanged indexed upsert must not read old document bodies.")

    monkeypatch.setattr(type(store), "read_blob", no_body_read)
    assert indexes.at(store, version) is indexed
    again = plan_corpus_import(
        indexed,
        request,
        blob_id_of=store.blob_id_of,
        new_item_id=ItemId.generate,
        maximum_segment_depth=20,
    )
    assert not again.has_changes
    assert len(again.unchanged_item_ids) == len(REGISTER_RECORDS)


def test_comparison_index_is_reused_and_scoped_to_immutable_pairs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store: VersionStore = version_store_provider(tmp_path).create(CollectionId.generate())
    item = ItemId.generate()

    first = store.write_commit(NewCommit((), None, (), DESCRIPTION))
    second = store.write_commit(
        NewCommit((first,), first, (WriteFile(document_path(item), b"fictional"),), DESCRIPTION)
    )
    cache = CorpusReviewIndexes(maximum_pairs=1)
    version = CollectionVersionRef(CollectionId.generate(), first)
    expected = comparison_index(store, first, second)
    assert cache.at(store, version, second) == expected

    def no_scan(*_args: object) -> None:
        pytest.fail("A second page must not re-read either Git tree.")

    monkeypatch.setattr(type(store), "changed_files", no_scan)
    monkeypatch.setattr(type(store), "iter_files", no_scan)
    assert cache.at(store, version, second) == expected
