"""M3-2: exact segment evidence, bounded diff and paged review of fictional imports."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.corpus.segment_changes import (
    SegmentChangeKind,
    compare_document_segments,
    text_replacement,
)
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.change_sets import ChangeSetOrigin
from dmw.content.domain.documents import CorpusDocument, DocumentVersion, Segment
from dmw.content.public.corpus import (
    CorpusImportProvenance,
    CorpusImportRecord,
    CorpusImportRequest,
    ImportMode,
)
from dmw.content.services.corpus.corpus_change_set_reads import text_diff_page
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId, SegmentPath
from dmw.kernel.refs import VersionRef as DocumentRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import CorpusChangeSetView

ACTOR = UserId.generate()
ITEM = ItemId.generate()
OLD_TEXT = "Invented register.\n1. Granted.\n2. Unchanged."
NEW_TEXT = "Invented register.\n1. Refused instead.\n2. Unchanged."
PROVENANCE = CorpusImportProvenance(
    tool="fictional-tool",
    runtime="fictional-runtime",
    environment_digest=None,
    source_files=(),
    import_sha256="sha256:" + "1" * 64,
    mode=ImportMode.REPLACE_ALL,
)


def version(text: str, blob: str) -> DocumentVersion:
    document = CorpusDocument(
        ITEM, "fixture", {}, text, segment_text(text, prepare_segmentation(REGISTER_SEGMENTATION))
    )
    return DocumentVersion(DocumentRef(ITEM, GitObjectId.parse(blob * 40)), document)


def test_changed_regest_and_offset_shifted_unchanged_regest() -> None:
    old, new = version(OLD_TEXT, "1"), version(NEW_TEXT, "2")
    comparison = compare_document_segments(old, new)
    assert comparison.counts.modified == 1
    assert comparison.counts.unchanged == 2
    changed, unchanged = comparison.segments[1:]
    assert str(changed.path) == "subentry.1"
    assert unchanged.change is SegmentChangeKind.UNCHANGED
    assert unchanged.old is not None
    assert unchanged.new is not None
    assert unchanged.old.start != unchanged.new.start
    assert unchanged.old.reference != unchanged.new.reference
    assert unchanged.old.text_sha256 == unchanged.new.text_sha256
    assert unchanged.old.text_sha256 == "sha256:" + hashlib.sha256(b"2. Unchanged.").hexdigest()
    diff = text_replacement("1. Granted.", "1. Refused instead.")
    assert diff.removed == "Grante"
    assert diff.added == "Refused instea"
    assert diff.prefix_characters == 3
    assert diff.suffix_characters == 2


def test_path_additions_removals_metadata_only_and_flat_root() -> None:
    old = version(OLD_TEXT, "1")
    added = compare_document_segments(None, old)
    removed = compare_document_segments(old, None)
    assert added.counts.added == removed.counts.removed == 3
    metadata_only = replace(old, document=replace(old.document, metadata={"title": "new"}))
    assert compare_document_segments(old, metadata_only).counts.unchanged == 3
    new = version("Invented register.\n1. Granted.", "2")
    assert compare_document_segments(old, new).counts.removed == 1
    flat = version("A flat fictional note.", "3")
    flat = replace(
        flat,
        document=replace(
            flat.document, root_segment=replace(flat.document.root_segment, children=())
        ),
    )
    assert compare_document_segments(None, flat).segments == ()
    assert compare_document_segments(None, flat).document_text.new is not None


def test_a_wide_segment_tree_keeps_complete_counts() -> None:
    size = 10_000
    old = version("a" * size, "1")
    root = Segment(
        "entry",
        None,
        0,
        size,
        tuple(Segment("letter", ordinal + 1, ordinal, ordinal + 1, ()) for ordinal in range(size)),
    )
    old = replace(old, document=replace(old.document, root_segment=root))
    new = replace(
        old,
        reference=DocumentRef(ITEM, GitObjectId.parse("2" * 40)),
        document=replace(old.document, text="a" * (size - 1) + "b"),
    )
    comparison = compare_document_segments(old, new)
    assert comparison.counts.modified == 1
    assert comparison.counts.unchanged == size - 1
    assert str(comparison.segments[-1].path) == "letter.10000"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("", "🙂\r\n"),
        ("e\u0301", "é"),
        ("a\r\nb", "a\nb\n"),
        ("a" * 100_000 + "x", "a" * 100_000 + "y"),
        ("same", "same"),
        ("abcXXXdefYYYghi", "abcZZZdefQQQghi"),
    ],
    ids=["empty", "unicode", "newlines", "repetitive", "equal", "separated-edits"],
)
def test_diff_pages_reconstruct_the_exact_replacement(old: str, new: str) -> None:
    offset, removed, added = 0, "", ""
    while True:
        diff = text_diff_page(text_replacement(old, new), offset=offset, limit=2)
        assert len(diff.removed) <= 2
        assert len(diff.added) <= 2
        removed += diff.removed
        added += diff.added
        if diff.next_offset is None:
            break
        offset = diff.next_offset
    assert len(removed) == diff.removed_characters
    assert len(added) == diff.added_characters
    tail = old[len(old) - diff.suffix_characters :] if diff.suffix_characters else ""
    assert old[: diff.prefix_characters] + added + tail == new


async def proposal(content: ContentModule) -> CorpusChangeSetView:
    corpus = await content.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Invented register",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=REGISTER_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )
    records = (
        REGISTER_RECORDS[0].model_copy(update={"text": OLD_TEXT}),
        REGISTER_RECORDS[1],
        CorpusImportRecord(key="new", text="A new fictional document."),
    )
    view = await content.corpus_change_sets.propose_import(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        title="Review invented source update",
        actor=ACTOR,
        origin=ChangeSetOrigin(()),
        provenance=PROVENANCE,
    )
    assert view is not None
    return view


@pytest.mark.asyncio
async def test_document_and_segment_pages_have_complete_counts(
    content_module: ContentModule,
) -> None:
    view = await proposal(content_module)
    service = content_module.corpus_change_sets
    page = await service.view(view.record.change_set_id, limit=1)
    assert (
        page.counts.added,
        page.counts.modified,
        page.counts.removed,
        page.counts.unchanged,
    ) == (1, 1, 1, 1)
    ids: list[ItemId] = []
    for offset in range(3):
        current = await service.view(
            view.record.change_set_id, offset=offset, limit=1, reviewed_head=view.head
        )
        assert current.counts == page.counts
        ids.extend(document.item_id for document in current.documents)
    assert len(set(ids)) == 3
    assert (await service.view(view.record.change_set_id, offset=3, limit=1)).documents == ()
    modified = next(document for document in view.documents if document.change == "modified")
    segments = await service.document_segments(
        view.record.change_set_id, modified.item_id, reviewed_head=view.head, offset=1, limit=1
    )
    assert len(segments.segments) == 1
    assert segments.counts.total == 3
    assert segments.next_offset == 2
    diff = await service.segment_diff(
        view.record.change_set_id,
        modified.item_id,
        reviewed_head=view.head,
        path=SegmentPath.parse("subentry.1"),
        offset=0,
        limit=2,
    )
    assert len(diff.removed) <= 2
    assert len(diff.added) <= 2
    with pytest.raises(DmwError, match="page"):
        await service.view(view.record.change_set_id, limit=501)
    with pytest.raises(DmwError, match="offset"):
        await service.view(view.record.change_set_id, offset=-1)
    with pytest.raises(DmwError) as missing:
        await service.document_segments(
            view.record.change_set_id, ItemId.generate(), reviewed_head=view.head
        )
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_archived_reads_stay_exact_and_stale_heads_fail(
    content_module: ContentModule,
) -> None:
    view = await proposal(content_module)
    service = content_module.corpus_change_sets
    document = view.documents[0]
    before = await service.document_segments(
        view.record.change_set_id, document.item_id, reviewed_head=view.head
    )
    await service.scrap(view.record.change_set_id, actor=ACTOR, reason="Fixture review.")
    assert (
        await service.document_segments(
            view.record.change_set_id, document.item_id, reviewed_head=view.head
        )
        == before
    )
    with pytest.raises(DmwError) as stale:
        await service.segment_diff(
            view.record.change_set_id,
            document.item_id,
            reviewed_head=GitObjectId.parse("f" * 40),
            path=None,
        )
    assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
