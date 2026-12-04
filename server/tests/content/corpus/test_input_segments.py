"""Pre-split segments in the import (Q-31, ingestion IN-5): a corpus that takes its
segments from the input stores each document's own tree exactly, refuses trees that do not
fit the text, and keeps re-imports deterministic. All texts are invented."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.corpus.import_input import ImportLimits, parse_json_lines
from dmw.content.corpus.input_segments import input_segment_trees
from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.public.corpus import (
    CorpusImportRecord,
    CorpusImportRequest,
    ImportMode,
    InputSegment,
    SegmentationConfiguration,
    SegmentSource,
    SplitRule,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import SegmentPath, SegmentRef
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.corpus import Segment
    from dmw.content.public.services import CorpusOverview
    from dmw.content.public.versioning import CorpusImportResult
    from dmw.kernel.ids import CollectionId

ACTOR = UserId.generate()
MAXIMUM_SEGMENT_DEPTH: Final = 8

INPUT_SEGMENTATION: Final = SegmentationConfiguration(
    format="dmw-segmentation/1",
    document_segment_type="section",
    rules={},
    source=SegmentSource.INPUT,
)
CHAPTER_TEXT: Final = (
    "# Forschung\n\n"
    "Die erfundene Fabelwerk AG forscht an Zauberlacken.\n\n"
    "Kennzahlen (in Mio. €)\n| | 2025 |\n| Forschungskosten | 12 |"
)
"""An invented chapter in the converter's layout (ingestion IN-4)."""
PAGES: Final = '[[26,"24",0],[27,"25",66]]'


def _segment(
    segment_type: str,
    start: int,
    end: int,
    *,
    ordinal: int | None = None,
    children: tuple[InputSegment, ...] = (),
) -> InputSegment:
    return InputSegment(type=segment_type, ordinal=ordinal, start=start, end=end, children=children)


def _span(part: str) -> tuple[int, int]:
    start = CHAPTER_TEXT.index(part)
    return start, start + len(part)


def _chapter_tree() -> InputSegment:
    def leaf(segment_type: str, part: str, ordinal: int | None = None) -> InputSegment:
        return _segment(segment_type, *_span(part), ordinal=ordinal)

    table_start, _ = _span("Kennzahlen")
    return _segment(
        "section",
        0,
        len(CHAPTER_TEXT),
        children=(
            leaf("heading", "Forschung"),
            leaf("paragraph", "Die erfundene Fabelwerk AG forscht an Zauberlacken.", 1),
            _segment(
                "table",
                table_start,
                len(CHAPTER_TEXT),
                ordinal=1,
                children=(
                    leaf("caption", "Kennzahlen (in Mio. €)"),
                    leaf("header", "| | 2025 |", 1),
                    leaf("row", "| Forschungskosten | 12 |", 1),
                ),
            ),
        ),
    )


CHAPTER: Final = CorpusImportRecord(
    key="fabelwerk-2025-de/1.4",
    text=CHAPTER_TEXT,
    metadata={"pages": PAGES, "report_id": "fabelwerk-2025-de"},
    segments=_chapter_tree(),
)


async def _corpus(
    content_module: ContentModule, segmentation: SegmentationConfiguration
) -> CorpusOverview:
    return await content_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional reports",
        segmentation=segmentation,
        actor=ACTOR,
    )


async def _import(
    content_module: ContentModule,
    corpus_id: CollectionId,
    records: tuple[CorpusImportRecord, ...],
    *,
    mode: ImportMode = ImportMode.UPSERT,
    segmentation: SegmentationConfiguration | None = None,
) -> CorpusImportResult:
    return await content_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(records=records, mode=mode, segmentation=segmentation),
        expected_version=None,
        actor=ACTOR,
    )


def _as_input(segment: Segment) -> InputSegment:
    return _segment(
        segment.segment_type,
        segment.start,
        segment.end,
        ordinal=segment.ordinal,
        children=tuple(_as_input(child) for child in segment.children),
    )


@pytest.mark.asyncio
async def test_a_pre_split_chapter_is_stored_as_given_with_its_page_map(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, INPUT_SEGMENTATION)

    first = await _import(content_module, corpus.record.collection_id, (CHAPTER,))
    again = await _import(content_module, corpus.record.collection_id, (CHAPTER,))

    assert first.created_version
    assert not again.created_version, "the same input gives the same document bytes"
    (item_id,) = first.added_item_ids
    document = (
        await content_module.corpora.open_document_in_version(first.version, item_id)
    ).document
    assert CHAPTER.segments is not None
    assert document.root_segment == CHAPTER.segments.to_segment()
    assert document.metadata["pages"] == PAGES, "the page map passes through unchanged"
    row = await content_module.corpora.open_segment(
        SegmentRef(
            document=(await content_module.corpora.latest_document_version(item_id)).reference,
            segment_path=SegmentPath.parse("table.1/row.1"),
        )
    )
    assert row.text == "| Forschungskosten | 12 |"


@pytest.mark.asyncio
async def test_a_register_split_by_its_source_matches_the_rules(
    content_module: ContentModule,
) -> None:
    """The RG converter's split (tools/rg `segments/`): the entry's children as the source
    numbers them. Given as trees, they store the same segments as the rules cut."""
    rules = prepare_segmentation(REGISTER_SEGMENTATION)
    cut_by_rules = {record.key: segment_text(record.text, rules) for record in REGISTER_RECORDS}
    pre_split = tuple(
        record.model_copy(update={"segments": _as_input(cut_by_rules[record.key])})
        for record in REGISTER_RECORDS
    )
    corpus = await _corpus(
        content_module,
        SegmentationConfiguration(
            format="dmw-segmentation/1",
            document_segment_type="entry",
            rules={},
            source=SegmentSource.INPUT,
        ),
    )

    result = await _import(content_module, corpus.record.collection_id, pre_split)

    listing = await content_module.corpora.list_documents(result.version, offset=0, limit=10)
    for entry in listing.documents:
        stored = (await content_module.corpora.open_document(entry.reference)).document
        assert stored.root_segment == cut_by_rules[entry.key]


def test_json_lines_carry_the_tree() -> None:
    line = CHAPTER.model_dump_json(exclude_none=True).encode()
    limits = ImportLimits(
        maximum_import_bytes=1_000_000,
        maximum_documents_per_import=10,
        maximum_document_characters=1_000,
    )

    (record,) = parse_json_lines(line, limits)

    assert record == CHAPTER


def _problem(tree: InputSegment, text: str = CHAPTER_TEXT) -> dict[str, JsonValue]:
    record = CorpusImportRecord(key="k", text=text, segments=tree)
    with pytest.raises(DmwError) as raised:
        input_segment_trees(
            (record,), INPUT_SEGMENTATION, maximum_segment_depth=MAXIMUM_SEGMENT_DEPTH
        )
    assert raised.value.code is ErrorCode.CORPUS_IMPORT_INVALID
    problems = raised.value.details["problems"]
    assert isinstance(problems, list)
    (problem,) = problems
    assert isinstance(problem, dict)
    return problem


def _root(*children: InputSegment, text: str = CHAPTER_TEXT) -> InputSegment:
    return _segment("section", 0, len(text), children=children)


@pytest.mark.parametrize(
    ("tree", "segment_path", "says"),
    [
        (_segment("chapter", 0, len(CHAPTER_TEXT)), None, "has type 'chapter'"),
        (_segment("section", 0, 10), None, "spans the whole text"),
        (_segment("section", 0, len(CHAPTER_TEXT), ordinal=1), None, "no ordinal"),
        (_root(_segment("paragraph", 5, 5, ordinal=1)), "paragraph.1", "is empty"),
        (
            _root(_segment("paragraph", 0, 9, ordinal=1), _segment("paragraph", 5, 12, ordinal=2)),
            "paragraph.2",
            "before the end 9",
        ),
        (
            _root(
                _segment("table", 0, 9, ordinal=1, children=(_segment("row", 3, 12, ordinal=1),))
            ),
            "table.1/row.1",
            "after its parent's end 9",
        ),
        (
            _root(_segment("paragraph", 0, 9, ordinal=1), _segment("paragraph", 10, 12, ordinal=3)),
            "paragraph.3",
            "should be 2",
        ),
        (
            _root(_segment("paragraph", 0, 9, ordinal=1), _segment("heading", 10, 12)),
            "heading",
            "only the first child",
        ),
    ],
)
def test_a_tree_that_does_not_fit_its_text_is_refused(
    tree: InputSegment, segment_path: str | None, says: str
) -> None:
    problem = _problem(tree)

    assert problem["key"] == "k"
    assert problem["segment_path"] == segment_path
    assert says in str(problem["problem"])


def test_a_tree_deeper_than_the_limit_is_refused() -> None:
    text = "x" * 20
    tree = _segment("leaf", 0, 20, ordinal=1)
    for _ in range(MAXIMUM_SEGMENT_DEPTH - 1):
        tree = _segment("level", 0, 20, ordinal=1, children=(tree,))
    problem = _problem(_root(tree, text=text), text)

    assert "deeper than content.maximum_segment_depth = 8" in str(problem["problem"])


def test_a_corpus_cut_by_rules_refuses_given_segments_and_vice_versa() -> None:
    with pytest.raises(DmwError) as by_rules:
        input_segment_trees((CHAPTER,), REGISTER_SEGMENTATION, maximum_segment_depth=8)
    with pytest.raises(DmwError) as by_input:
        input_segment_trees(
            (CHAPTER.model_copy(update={"segments": None}),),
            INPUT_SEGMENTATION,
            maximum_segment_depth=8,
        )

    assert by_rules.value.details["keys"] == [CHAPTER.key]
    assert "carries `segments`" in str(by_input.value.details["problems"])
    # F-6: the sentence the page shows names the document and the reason.
    assert f"The first is {CHAPTER.key}: " in by_input.value.message
    assert "carries `segments`" in by_input.value.message


def test_segments_from_the_input_come_without_rules() -> None:
    with pytest.raises(ValidationError, match="has no rules"):
        SegmentationConfiguration(
            format="dmw-segmentation/1",
            document_segment_type="section",
            rules={
                "section": SplitRule(
                    boundary_pattern="\\n\\n",
                    leading_segment_type=None,
                    repeated_segment_type="block",
                    trim_whitespace=True,
                )
            },
            source=SegmentSource.INPUT,
        )


@pytest.mark.asyncio
async def test_switching_to_input_keeps_stored_trees_and_back_recuts_them(
    content_module: ContentModule,
) -> None:
    corpus = await _corpus(content_module, REGISTER_SEGMENTATION)
    corpus_id = corpus.record.collection_id
    await _import(content_module, corpus_id, REGISTER_RECORDS)
    entry_input = INPUT_SEGMENTATION.model_copy(update={"document_segment_type": "entry"})
    given = CorpusImportRecord(
        key="1/9", text="Erfundener Eintrag.", segments=_segment("entry", 0, 19)
    )

    with pytest.raises(DmwError) as misfit:
        await _import(
            content_module,
            corpus_id,
            (given.model_copy(update={"segments": _segment("section", 0, 19)}),),
            segmentation=INPUT_SEGMENTATION,
        )
    switched = await _import(content_module, corpus_id, (given,), segmentation=entry_input)
    back = await _import(content_module, corpus_id, (), segmentation=REGISTER_SEGMENTATION)

    assert misfit.value.code is ErrorCode.CORPUS_IMPORT_INVALID
    assert misfit.value.details["keys"] == ["1/1", "1/2", "1/3"]
    assert switched.segmentation_changed
    assert len(switched.unchanged_item_ids) == len(REGISTER_RECORDS), "stored trees are kept"
    assert back.modified_item_ids == switched.added_item_ids, "the rules cut the given one anew"
