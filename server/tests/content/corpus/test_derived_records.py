"""Derived records of a corpus version (workflow design 0.4, "Embed the corpus"): a set is
complete only when every document has a record; after a corpus update only the changed
documents lack one; records name documents of the bound version only. Fictional register
entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import (
    CorpusImportRecord,
    CorpusImportRequest,
    DerivedRecord,
    ImportMode,
    PublishOutcome,
    RecordIdentity,
)
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.frozen_scopes.manifests import ManifestBuilder
from dmw.threads.frozen_scopes.records import freeze_record_units
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import merged
from tests.content.project.library_shelf import example, watch_opened
from tests.content.project.test_item_reads import _miss, _refusal

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads.frozen_scopes.models import DerivedRecordsScope

ACTOR: Final = UserId.generate()
PROJECT: Final = ProjectId.generate()
KIND: Final = "corpus-vectors/1"
IDENTITY: Final = RecordIdentity(kind=KIND, identity={"encoder": "fictional", "table": "t@1"})
PUBLISHER: Final = ThreadEntryRef(thread_id=ThreadId.generate(), entry_number=7)


async def _register(content: ContentModule, project: ProjectId = PROJECT) -> CollectionVersionRef:
    corpus = await content.corpora.create_corpus(
        project_id=project,
        name="Fictional register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    return await _import(content, corpus.record.collection_id, REGISTER_RECORDS, None)


async def _import(
    content: ContentModule,
    corpus_id: object,
    records: tuple[CorpusImportRecord, ...],
    expected: CollectionVersionRef | None,
) -> CollectionVersionRef:
    result = await content.corpora.import_documents(
        corpus_id=corpus_id,  # type: ignore[arg-type]
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=expected.commit if expected is not None else None,
        actor=ACTOR,
    )
    return result.version


async def _records(documents: Iterable[VersionRef]) -> AsyncIterator[DerivedRecord]:
    for document in documents:
        yield DerivedRecord(document=document, data=str(document).encode())


async def _documents(content: ContentModule, version: CollectionVersionRef) -> list[VersionRef]:
    return sorted(await content.corpora.document_references(version), key=str)


@pytest.mark.asyncio
async def test_a_set_is_complete_only_when_every_document_has_a_record(
    content_module: ContentModule,
) -> None:
    """Spec: 0.4 and the brief: the index is marked complete only when every unit is
    encoded; until then a Run finds no complete set."""
    version = await _register(content_module)
    first, second, third = await _documents(content_module, version)
    records = content_module.corpora.derived_records
    await records.store(version, IDENTITY, _records([first, second]))

    partial = await records.publish(version, IDENTITY, PUBLISHER)

    assert (partial.outcome, partial.document_count, partial.missing_count) == (
        PublishOutcome.INCOMPLETE,
        3,
        1,
    )
    assert await records.complete_set(version, KIND) is None
    await records.store(version, IDENTITY, _records([third]))
    complete = await records.publish(version, IDENTITY, PUBLISHER)
    assert complete.outcome is PublishOutcome.PUBLISHED
    found = await records.complete_set(version, KIND)
    assert found is not None
    assert (found.document_count, found.identity_digest, found.published_by) == (
        3,
        IDENTITY.digest,
        str(PUBLISHER),
    )
    assert (await records.read(found, second)).data == str(second).encode()


@pytest.mark.asyncio
async def test_after_a_corpus_update_only_the_changed_document_lacks_a_record(
    content_module: ContentModule,
) -> None:
    """Spec: 0.4 and FR-CORPUS-3: "Embed the corpus" re-encodes only changed documents.
    Unchanged documents keep their version, so their records count for the new corpus
    version; the changed one is all that is left to encode."""
    version = await _register(content_module)
    records = content_module.corpora.derived_records
    await records.store(version, IDENTITY, _records(await _documents(content_module, version)))
    changed = tuple(
        record.model_copy(update={"text": record.text + " Changed."})
        if record.key == "1/2"
        else record
        for record in REGISTER_RECORDS
    )
    updated = await _import(content_module, version.collection_id, changed, version)
    new_documents = await _documents(content_module, updated)

    left = await records.without_records(updated.collection_id, KIND, new_documents)

    old_documents = set(await _documents(content_module, version))
    assert left == frozenset(new_documents) - old_documents
    assert len(left) == 1
    incomplete = await records.publish(updated, IDENTITY, PUBLISHER)
    assert (incomplete.outcome, incomplete.missing_count) == (PublishOutcome.INCOMPLETE, 1)
    await records.store(updated, IDENTITY, _records(left))
    assert (await records.publish(updated, IDENTITY, PUBLISHER)).outcome is PublishOutcome.PUBLISHED


@pytest.mark.asyncio
async def test_records_of_documents_outside_the_corpus_version_are_refused(
    content_module: ContentModule,
) -> None:
    """Spec: design note I7: an upload never stores a record for another version's document."""
    version = await _register(content_module)
    first = (await _documents(content_module, version))[0]
    stranger = VersionRef.parse(f"{first.item_id}@{'1' * 40}")

    with pytest.raises(DmwError) as raised:
        await content_module.corpora.derived_records.store(version, IDENTITY, _records([stranger]))

    assert raised.value.code is ErrorCode.INVALID_VALUE


async def _frozen(
    content: ContentModule,
    folder: Path,
    version: CollectionVersionRef,
    items: list[str],
    subject: VersionRef,
) -> tuple[DerivedRecordsScope, dict[str, str]]:
    manifest = ManifestBuilder(folder, 100)
    try:
        table = manifest.table()
        scope = await freeze_record_units(
            content,
            manifest,
            table,
            project_id=PROJECT,
            record_kind=KIND,
            corpus_version=version,
            items=items,
            subject=subject,
        )
        units = {unit.unit: unit.text_sha256 for unit in manifest.units(table)}
    finally:
        manifest.close()
    return scope, units


@pytest.mark.asyncio
async def test_without_a_complete_set_a_rank_step_gets_no_record_and_is_told_none(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """Spec: the brief, the "no index" case: a Run on a corpus version with no complete set
    freezes no record, so nothing is encoded, and its value says so for the rank tool."""
    version = await _register(content_module)
    first, second, _ = await _documents(content_module, version)
    await content_module.corpora.derived_records.store(version, IDENTITY, _records([first, second]))

    scope, units = await _frozen(content_module, tmp_path, version, [str(second)], first)

    assert scope.status == "none"
    assert units == {}
    assert [candidate.document for candidate in scope.candidates] == [str(second)]


@pytest.mark.asyncio
async def test_a_complete_set_freezes_the_entry_and_each_candidate_document_once(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """Spec: 0.4: rank looks up the entry's and the candidates' vectors in the published index
    for the Run's corpus version; the entry's own document is never a candidate (v1 skipped
    the query itself), and each record goes by reference, named by the hash of its text."""
    version = await _register(content_module)
    first, second, third = await _documents(content_module, version)
    records = content_module.corpora.derived_records
    await records.store(version, IDENTITY, _records([first, second, third]))
    await records.publish(version, IDENTITY, PUBLISHER)

    scope, units = await _frozen(
        content_module, tmp_path, version, [str(third), str(first), str(second)], first
    )

    assert scope.status == "complete"
    assert scope.identity_digest == IDENTITY.digest
    assert scope.subject == str(first)
    assert [(c.item, c.document) for c in scope.candidates] == [
        (str(third), str(third)),
        (str(second), str(second)),
    ]
    assert [(left.item, left.reason) for left in scope.left_out] == [(str(first), "same_document")]
    expected = DerivedRecord(document=second, data=str(second).encode()).text()
    assert set(units) == {str(first), str(second), str(third)}
    assert units[str(second)] == sha256_digest(expected.encode())


@pytest.mark.asyncio
async def test_a_candidate_is_read_as_one_of_the_runs_project(
    content_module: ContentModule, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: process-governance.md, "Reference scope" (M-3): a candidate names an item or a
    document of the Run's project. Another project's and one nothing has are refused alike,
    unopened; the project's own document of another corpus is left out, as before."""
    version = await _register(content_module)
    first, second, _ = await _documents(content_module, version)
    elsewhere = (await _documents(content_module, await _register(content_module)))[0]

    async def example_of(project: ProjectId) -> VersionRef:
        made = await merged(
            content_module, project, [CreateItem(example("Example", "Petition", str(second)))]
        )
        return VersionRef.parse(new_reference(made, ProjectItemKind.FEW_SHOT_EXAMPLE, "Example"))

    own, stranger = await example_of(PROJECT), ProjectId.generate()
    theirs = (await _documents(content_module, await _register(content_module, stranger)))[0]
    nowhere = VersionRef.parse(f"{ItemId.generate()}@{'1' * 40}")
    outside = (await example_of(stranger), theirs, nowhere)
    opened = watch_opened(monkeypatch)

    for reference in outside:
        for named in ([str(reference)], [str(own), str(reference)]):
            reading = _frozen(content_module, tmp_path, version, named, first)
            assert await _refusal(reading) == _miss(reference)
    assert set(opened) == {own}

    scope, _ = await _frozen(
        content_module, tmp_path, version, [str(own), str(elsewhere), f"{theirs}#head"], first
    )
    assert [(c.item, c.document) for c in scope.candidates] == [(str(own), str(second))]
    assert [(left.item, left.reason) for left in scope.left_out] == [
        (str(elsewhere), "not_in_corpus"),
        (f"{theirs}#head", "not_in_corpus"),
    ]


@pytest.mark.asyncio
async def test_a_changed_encoder_or_table_reencodes_every_document_by_the_next_run(
    content_module: ContentModule,
) -> None:
    """Spec: design note A5 (sol-loop round 1, S1): records of another encoder or table never
    count for a new one. After a complete set, a run under a changed identity finds nothing to
    do under the old one and stores no record; the next run then has every document to encode,
    and its set becomes complete. Each run is what "Embed the corpus" does: the documents
    `without_records` gives, encoded, stored, published."""
    version = await _register(content_module)
    documents = await _documents(content_module, version)
    records = content_module.corpora.derived_records

    async def run(identity: RecordIdentity) -> PublishOutcome:
        left = await records.without_records(version.collection_id, KIND, documents)
        await records.store(version, identity, _records(sorted(left, key=str)))
        return (await records.publish(version, identity, PUBLISHER)).outcome

    assert await run(IDENTITY) is PublishOutcome.PUBLISHED
    other = RecordIdentity(kind=KIND, identity={"encoder": "another", "table": "t@2"})

    first, second = await run(other), await run(other)

    assert (first, second) == (PublishOutcome.INCOMPLETE, PublishOutcome.PUBLISHED)
    complete = await records.complete_set(version, KIND)
    assert complete is not None
    assert complete.identity_digest == other.digest
