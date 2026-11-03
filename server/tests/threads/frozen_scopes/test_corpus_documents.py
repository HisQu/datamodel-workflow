"""F162: a step that takes the whole corpus freezes the bound corpus version as its document
files, one unit per document, read from one opened repository however large the corpus is, and
without the documents that already hold a record of the named kind (workflow design 0.4: "Embed
the corpus" encodes only what has no vectors). Live, the same step froze every head and
subentry one by one: each document opened again, with its own repository and database lookup,
for about six minutes, and then stopped at `maximum_scope_units`. Fictional documents only."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.serialisation import parse_document
from dmw.content.public.corpus import (
    CorpusImportRecord,
    CorpusImportRequest,
    DerivedRecord,
    ImportMode,
    RecordIdentity,
)
from dmw.content.public.process import CorpusDocumentsSelector
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_corpora import REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable

    from dmw.content.versioning.pygit2_store import Pygit2VersionStore
    from dmw.kernel.ids import CollectionId
    from dmw.threads.domain.settings import ThreadBindings
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

KIND: Final = "corpus-vectors/1"
ENTRIES: Final = 300
"""More documents than one contents page holds (128), so a per-document cost would show."""


def _selector(segments: list[str] | None) -> CorpusDocumentsSelector:
    return CorpusDocumentsSelector.model_validate(
        {"kind": "corpus_documents", "version": 1, "without_records": KIND, "segments": segments}
    )


async def _corpus(world: World) -> tuple[ThreadBindings, CollectionVersionRef]:
    version = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    records = tuple(
        CorpusImportRecord(
            key=f"fictional-{n:04}",
            text=f"Fictional register {n}, Valdoria.\n1. Invented grant {n}.\n2. Invented see.",
        )
        for n in range(ENTRIES)
    )
    imported = await world.content.corpora.import_documents(
        corpus_id=version.collection_id,
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=REGISTER_SEGMENTATION
        ),
        expected_version=version.commit,
        actor=world.host,
    )
    bindings = world.bindings.model_copy(
        update={"corpus_version": str(imported.version), "subject": None}
    )
    return bindings, imported.version


async def _records(documents: Iterable[VersionRef]) -> AsyncIterator[DerivedRecord]:
    for document in documents:
        yield DerivedRecord(document=document, data=str(document).encode())


def _counted_opens(monkeypatch: pytest.MonkeyPatch, opened: list[CollectionId]) -> None:
    open_store = Pygit2VersionStoreProvider.open

    def counted(
        provider: Pygit2VersionStoreProvider, collection: CollectionId
    ) -> Pygit2VersionStore:
        opened.append(collection)
        return open_store(provider, collection)

    monkeypatch.setattr(Pygit2VersionStoreProvider, "open", counted)


async def test_the_whole_corpus_freezes_as_its_document_files_from_one_opening(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = processes_world
    bindings, corpus = await _corpus(world)
    documents = sorted(await world.content.corpora.document_references(corpus), key=str)
    sources = world.threads.source_inputs
    opened: list[CollectionId] = []
    _counted_opens(monkeypatch, opened)

    frozen = await sources.freeze_documents(_selector(["head", "subentry"]), bindings)
    units = await sources.frozen_units(frozen)
    texts = await sources.unit_texts(frozen, units)

    assert frozen.unit_count == ENTRIES
    assert frozen.scope == {
        "kind": "corpus_documents",
        "without_records": KIND,
        "segments": ["head", "subentry"],
    }
    assert [unit.unit for unit in units] == [str(document) for document in documents]
    assert {unit.kind for unit in units} == {"corpus_document"}
    assert opened.count(corpus.collection_id) <= 4, "a fixed number of openings, not one each"
    for unit, text in zip(units, texts, strict=True):
        data = text.encode("utf-8")
        assert f"sha256:{hashlib.sha256(data).hexdigest()}" == unit.text_sha256
        assert parse_document(data).item_id == VersionRef.parse(unit.unit).item_id


async def test_documents_holding_a_record_of_the_kind_are_left_out(
    processes_world: World,
) -> None:
    world = processes_world
    bindings, corpus = await _corpus(world)
    documents = sorted(await world.content.corpora.document_references(corpus), key=str)
    identity = RecordIdentity(kind=KIND, identity={"encoder": "fictional", "table": "t@1"})
    await world.content.corpora.derived_records.store(corpus, identity, _records(documents[:100]))

    frozen = await world.threads.source_inputs.freeze_documents(_selector(None), bindings)
    units = await world.threads.source_inputs.frozen_units(frozen)

    assert [unit.unit for unit in units] == [str(document) for document in documents[100:]]
