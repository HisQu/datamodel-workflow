"""Corpus versions (FR-CORPUS-1 to 4, NFR-4, NFR-16): deterministic files, re-imports that
rehash only what changed, and references that always open the exact text."""

from __future__ import annotations

import asyncio
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest

from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.corpus.serialisation import parse_document, serialise_document
from dmw.content.public.corpus import (
    CorpusDocument,
    CorpusImportRecord,
    CorpusImportRequest,
    ImportMode,
)
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef
from tests.content.fictional_corpora import (
    FLAT_RECORDS,
    FLAT_SEGMENTATION,
    REGISTER_RECORDS,
    REGISTER_SEGMENTATION,
    REGISTER_WITH_SENTENCES_SEGMENTATION,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import SegmentationConfiguration
    from dmw.content.public.services import CorpusOverview
    from dmw.content.public.versioning import CorpusImportResult
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import CollectionVersionRef

ACTOR = UserId.generate()


async def _corpus(
    content_module: ContentModule, segmentation: SegmentationConfiguration
) -> CorpusOverview:
    return await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional register",
        segmentation=segmentation,
        actor=ACTOR,
    )


async def _import(
    content_module: ContentModule,
    corpus_id: CollectionId,
    records: tuple[CorpusImportRecord, ...],
    *,
    mode: ImportMode = ImportMode.REPLACE_ALL,
    segmentation: SegmentationConfiguration | None = None,
) -> CorpusImportResult:
    return await content_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(records=records, mode=mode, segmentation=segmentation),
        expected_version=None,
        actor=ACTOR,
    )


async def _references_by_key(
    content_module: ContentModule, corpus_version: CollectionVersionRef
) -> dict[str, VersionRef]:
    listing = await content_module.corpora.list_documents(corpus_version, offset=0, limit=100)
    return {entry.key: entry.reference for entry in listing.documents}


def test_serialisation_is_deterministic_and_round_trips() -> None:
    record = REGISTER_RECORDS[0]
    item_id = ItemId.generate()

    def build() -> CorpusDocument:
        return CorpusDocument(
            item_id=item_id,
            key=record.key,
            metadata=MappingProxyType({"volume": "1", "hand": "fiktive Hände"}),
            text=record.text,
            root_segment=segment_text(record.text, prepare_segmentation(REGISTER_SEGMENTATION)),
        )

    first, second = serialise_document(build()), serialise_document(build())

    assert first == second
    assert parse_document(first) == build()
    assert first.endswith(b"\n")
    assert "Hände".encode() in first, "non-ASCII text is stored as UTF-8, not escaped"


@pytest.mark.asyncio
async def test_reimport_rehashes_only_the_changed_document(content_module: ContentModule) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    first = await _import(content_module, corpus.record.collection_id, REGISTER_RECORDS)
    changed_records = (
        REGISTER_RECORDS[0],
        REGISTER_RECORDS[1].model_copy(update={"text": "Imma Erfunden, abbess.\n1. Asks again."}),
        REGISTER_RECORDS[2],
    )

    second = await _import(content_module, corpus.record.collection_id, changed_records)

    assert second.created_version
    assert second.modified_item_ids == first.added_item_ids[1:2]
    assert set(second.unchanged_item_ids) == {first.added_item_ids[0], first.added_item_ids[2]}
    before = await _references_by_key(content_module, first.version)
    after = await _references_by_key(content_module, second.version)
    assert after["1/1"] == before["1/1"], "unchanged document keeps its blob ID"
    assert after["1/3"] == before["1/3"]
    assert after["1/2"].item_id == before["1/2"].item_id, "the item keeps its ID"
    assert after["1/2"].version != before["1/2"].version
    changes = await content_module.collection_versions.diff_versions(
        corpus.record.collection_id,
        from_commit=first.version.commit,
        to_commit=second.version.commit,
    )
    assert [change.kind for change in changes] == [FileChangeKind.MODIFIED]


@pytest.mark.asyncio
async def test_identical_reimport_creates_no_version(content_module: ContentModule) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    first = await _import(content_module, corpus.record.collection_id, REGISTER_RECORDS)

    again = await _import(content_module, corpus.record.collection_id, REGISTER_RECORDS)

    assert not again.created_version
    assert again.version == first.version
    versions = await content_module.collection_versions.list_versions(
        corpus.record.collection_id, limit=10
    )
    assert [version.reference for version in versions] == [first.version, corpus.latest_version]


@pytest.mark.asyncio
async def test_old_references_open_their_exact_text_after_later_changes(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    first = await _import(content_module, corpus.record.collection_id, REGISTER_RECORDS)
    old_reference = (await _references_by_key(content_module, first.version))["1/1"]
    old_segment = SegmentRef(document=old_reference, segment_path=SegmentPath.parse("subentry.2"))

    rewritten = REGISTER_RECORDS[0].model_copy(update={"text": "Rewritten.\n1. Only one now."})
    await _import(content_module, corpus.record.collection_id, (rewritten,))

    document = await content_module.corpora.open_document(VersionRef.parse(str(old_reference)))
    assert document.document.text == REGISTER_RECORDS[0].text
    segment = await content_module.corpora.open_segment(SegmentRef.parse(str(old_segment)))
    assert segment.text == "2. Asks for a dispensation; refused."
    in_version = await content_module.corpora.open_document_in_version(
        first.version, old_reference.item_id
    )
    assert in_version.reference == old_reference


@pytest.mark.asyncio
async def test_a_reference_never_opens_another_items_text(content_module: ContentModule) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    first = await _import(content_module, corpus.record.collection_id, REGISTER_RECORDS)
    references = await _references_by_key(content_module, first.version)
    mixed = VersionRef(item_id=references["1/1"].item_id, version=references["1/2"].version)

    with pytest.raises(DmwError) as raised:
        await content_module.corpora.open_document(mixed)

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    missing_segment = SegmentRef(references["1/3"], SegmentPath.parse("subentry.1"))
    with pytest.raises(DmwError):
        await content_module.corpora.open_segment(missing_segment)


@pytest.mark.asyncio
async def test_replace_all_removes_missing_documents_and_upsert_keeps_them(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, FLAT_SEGMENTATION)
    corpus_id = corpus.record.collection_id
    await _import(content_module, corpus_id, FLAT_RECORDS)
    newcomer = CorpusImportRecord(key="note-c", text="A third invented note.")

    upserted = await _import(content_module, corpus_id, (newcomer,), mode=ImportMode.UPSERT)
    assert len(upserted.added_item_ids) == 1
    assert len(upserted.unchanged_item_ids) == 2

    replaced = await _import(content_module, corpus_id, (newcomer,))
    assert len(replaced.removed_item_ids) == 2
    remaining = await _references_by_key(content_module, replaced.version)
    assert list(remaining) == ["note-c"]


@pytest.mark.asyncio
async def test_new_segmentation_resegments_every_document_in_one_version(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    corpus_id = corpus.record.collection_id
    first = await _import(content_module, corpus_id, REGISTER_RECORDS)

    resegmented = await _import(
        content_module,
        corpus_id,
        (),
        mode=ImportMode.UPSERT,
        segmentation=REGISTER_WITH_SENTENCES_SEGMENTATION,
    )

    assert resegmented.segmentation_changed
    assert set(resegmented.modified_item_ids) == set(first.added_item_ids[:2])
    assert resegmented.unchanged_item_ids == first.added_item_ids[2:], "no clauses: same file"
    reference = (await _references_by_key(content_module, resegmented.version))["1/1"]
    clause = await content_module.corpora.open_segment(
        SegmentRef(reference, SegmentPath.parse("subentry.1/clause.2"))
    )
    assert clause.text == "granted."


@pytest.mark.asyncio
async def test_concurrent_imports_on_one_version_exactly_one_wins(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, FLAT_SEGMENTATION)
    corpus_id = corpus.record.collection_id
    base = corpus.latest_version.commit

    async def import_one(key: str) -> CorpusImportResult | DmwError:
        try:
            return await content_module.corpora.import_documents(
                corpus_id=corpus_id,
                request=CorpusImportRequest(
                    records=(CorpusImportRecord(key=key, text=f"Fictional {key}."),),
                    mode=ImportMode.UPSERT,
                    segmentation=None,
                ),
                expected_version=base,
                actor=ACTOR,
            )
        except DmwError as error:
            return error

    outcomes = await asyncio.gather(*(import_one(f"note-{number}") for number in range(4)))

    winners = [outcome for outcome in outcomes if not isinstance(outcome, DmwError)]
    losers = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
    assert len(winners) == 1
    assert {loser.code for loser in losers} == {ErrorCode.CONTENT_VERSION_CONFLICT}
    latest = await content_module.corpora.latest_version(corpus_id)
    assert latest == winners[0].version


def test_json_lines_import_reports_every_bad_line(content_module: ContentModule) -> None:
    content = (
        b'{"key": "a", "text": "Fine."}\n'
        b"\n"
        b'{"key": "b"}\n'
        b'{"key": " c", "text": "Key has a leading space."}\n'
        b'{"key": "a", "text": "Duplicate key."}\n'
    )

    with pytest.raises(DmwError) as raised:
        content_module.corpora.parse_json_lines_import(content)

    assert raised.value.code is ErrorCode.CORPUS_IMPORT_INVALID
    problems = raised.value.details["problems"]
    assert isinstance(problems, list)
    assert [problem["line"] for problem in problems if isinstance(problem, dict)] == [3, 4]
    records = content_module.corpora.parse_json_lines_import(content.splitlines()[0])
    assert records == (CorpusImportRecord(key="a", text="Fine."),)
