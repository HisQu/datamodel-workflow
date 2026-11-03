"""F162: a step that takes the whole corpus freezes the bound corpus version as its document
files, one unit per document, read with one opening of its repository per few thousand files,
never one per document, and without the documents that already hold a record of the named kind
(workflow design 0.4: "Embed
the corpus" encodes only what has no vectors). Live, the same step froze every head and
subentry one by one: each document opened again, with its own repository and database lookup,
for about six minutes, and then stopped at `maximum_scope_units`. Fictional documents only."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import sqlite3
import threading
import tracemalloc
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.corpus.serialisation import parse_document
from dmw.content.public.corpus import (
    CorpusDocumentsSelector,
    CorpusImportRecord,
    CorpusImportRequest,
    DerivedRecord,
    ImportMode,
    RecordIdentity,
)
from dmw.content.services.corpus.corpora import CorpusService
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.ids import TurnId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.frozen_scopes import file_sets as file_sets_module
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, expand_tool, tool_step, use, workflow
from tests.threads.tool_run_support import finish_run, run_of

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable, Sequence

    from pydantic import JsonValue

    from dmw.content.versioning.pygit2_store import Pygit2VersionStore
    from dmw.kernel.ids import CollectionId
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.frozen_scopes.models import UnitKind
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

KIND: Final = "corpus-vectors/1"
ENTRIES: Final = 300
"""More documents than one contents page holds (128), so a per-document cost would show."""
MEBIBYTE: Final = 1024 * 1024
WORKER_SECONDS: Final = 30.0
"""How long a held worker thread or the test waits for the other side at most."""


def _selector(segments: list[str] | None) -> CorpusDocumentsSelector:
    return CorpusDocumentsSelector.model_validate(
        {"kind": "corpus_documents", "version": 1, "without_records": KIND, "segments": segments}
    )


async def _corpus(
    world: World, records: tuple[CorpusImportRecord, ...] | None = None
) -> tuple[ThreadBindings, CollectionVersionRef]:
    version = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    records = records or tuple(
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


async def test_a_document_file_larger_than_a_text_unit_freezes_and_reads_whole(
    processes_world: World,
) -> None:
    """A document file is not a text unit (Sol r1 P1): a valid document whose stored file is
    over 1 MiB, each of its segments well within it, freezes and reads back whole; the file
    set gives such a file on its own."""
    world = processes_world
    half = "é" * 300_000
    text = f"Fictional register, Valdoria.\n1. {half}\n2. {half}"
    record = CorpusImportRecord(key="fictional-large", text=text)
    bindings, _ = await _corpus(world, (record,))
    sources = world.threads.source_inputs

    frozen = await sources.freeze_documents(_selector(None), bindings)
    (unit,) = await sources.frozen_units(frozen)
    (stored,) = await sources.unit_texts(frozen, (unit,))

    data = stored.encode("utf-8")
    assert unit.size_bytes == len(data) > MEBIBYTE
    assert f"sha256:{hashlib.sha256(data).hexdigest()}" == unit.text_sha256
    assert parse_document(data).text == text


async def test_preparing_a_whole_corpus_holds_its_files_a_batch_at_a_time(
    processes_world: World,
) -> None:
    """However large the corpus, its freeze keeps only a bounded part of its files in memory
    at once, never all of them (Sol r1 P1; NFR native-low-memory): here, under half of a
    corpus of 48 files of 0.9 MB each."""
    world = processes_world
    body = "Invented grant of a fictional field. " * 24_000
    records = tuple(
        CorpusImportRecord(key=f"fictional-{n:02}", text=f"Fictional register {n}.\n1. {body}")
        for n in range(48)
    )
    bindings, corpus = await _corpus(world, records)
    files = await world.content.corpora.document_references(corpus)
    total = sum(len(record.text.encode("utf-8")) for record in records)

    tracemalloc.start()
    try:
        frozen = await world.threads.source_inputs.freeze_documents(_selector(None), bindings)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert frozen.unit_count == len(files) == 48
    assert peak < total / 2, f"held {peak / 1e6:.1f} MB at once of a {total / 1e6:.1f} MB corpus"


async def test_a_cancelled_freeze_closes_its_manifest_only_after_its_worker_is_done(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelled while a worker thread writes a batch into the manifest (a shutdown stops a
    woken advance after 30 s), the freeze lets the worker finish before it closes and removes
    the manifest, never writing to a closed database (Sol r2 P2)."""
    world = processes_world
    bindings, _ = await _corpus(world)
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()
    happened: list[str] = []
    add, close = ManifestBuilder.add, ManifestBuilder.close

    def held(
        manifest: ManifestBuilder, table: str, reference: str, kind: UnitKind, text: str
    ) -> None:
        first = not entered.is_set()
        if first:
            entered.set()
            release.wait(WORKER_SECONDS)
        try:
            add(manifest, table, reference, kind, text)
            if first:
                happened.append("added")
        except sqlite3.ProgrammingError:
            happened.append("wrote to a closed manifest")
            raise
        finally:
            if first:
                finished.set()

    def closed(manifest: ManifestBuilder) -> None:
        happened.append("closed")
        close(manifest)

    monkeypatch.setattr(ManifestBuilder, "add", held)
    monkeypatch.setattr(ManifestBuilder, "close", closed)
    sources = world.threads.source_inputs
    freeze = asyncio.create_task(sources.freeze_documents(_selector(None), bindings))
    assert await asyncio.to_thread(entered.wait, WORKER_SECONDS)
    freeze.cancel()
    # Without the fix the cancelled freeze ends at once and closes the manifest under the
    # worker; with it, it is still waiting when this times out.
    await asyncio.wait({freeze}, timeout=0.2)
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await freeze
    assert await asyncio.to_thread(finished.wait, WORKER_SECONDS)

    assert happened == ["added", "closed"]


async def test_the_running_connector_reads_the_document_files_page_by_page(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The step's tool run gets the corpus as one file set (tool_runs/2): a contents page is
    cut to the files that fit it by their frozen sizes before anything is read, those are read
    together, each matches its digest, and one file reads on its own whatever its size."""
    world = processes_world
    bindings, _ = await _corpus(world)
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    units_input: JsonValue = {
        "source": "selector",
        "selector": _selector(["head", "subentry"]).model_dump(mode="json"),
    }
    step = await proposal.add(tool_step(tool, inputs={"units": units_input}))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand a fictional corpus",
        workflow=VersionRef.parse(pipeline),
        bindings=bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="corpus-start",
    )
    read: list[int] = []
    document_files = CorpusService.document_files

    def counted(
        corpora: CorpusService, version: CollectionVersionRef, references: Sequence[VersionRef]
    ) -> AsyncIterator[list[tuple[VersionRef, bytes]]]:
        read.append(len(references))
        return document_files(corpora, version, references)

    async with connected(world, features=[TOOL_RUNS_V2_FEATURE]) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        turn_id = TurnId.parse(str(at(start, "turn_id")))
        assert run_of(start).file_sets["units"].file_count == ENTRIES
        file_sets = world.threads.file_sets
        page = await file_sets.page(turn_id, world.connector_id, "units", offset=0, limit=2000)
        entries = page.entries[:10]
        assert {str(entry.label["kind"]) for entry in entries if isinstance(entry.label, dict)} == {
            "corpus_document"
        }
        fits = entries[0].size_bytes + entries[1].size_bytes
        monkeypatch.setattr(file_sets_module, "FILE_CONTENTS_PAGE_BYTES", fits)
        monkeypatch.setattr(CorpusService, "document_files", counted)
        contents = await file_sets.contents(
            turn_id, world.connector_id, "units", [entry.path for entry in entries]
        )
        one = await file_sets.content(turn_id, world.connector_id, "units", entries[5].path)
        monkeypatch.undo()
        await finish_run(socket, start, {"expanded": []})

    assert [file.path for file in contents.files] == [entries[0].path, entries[1].path]
    assert read == [2, 1], "only what the page holds is read, in one batch; then the one file"
    for file, entry in zip(contents.files, entries, strict=False):
        data = base64.b64decode(file.base64)
        assert f"sha256:{hashlib.sha256(data).hexdigest()}" == entry.digest
        assert (
            parse_document(data).item_id == VersionRef.parse(str(at(entry.label, "unit"))).item_id
        )
    assert f"sha256:{hashlib.sha256(one).hexdigest()}" == entries[5].digest
