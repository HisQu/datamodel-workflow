"""The one search and the document lists by documents' keys (TR-B5-02, TR-B4-03, F136; CO-14),
the same cases for both engines (`conftest.py`). All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import (
    AttachedData,
    AttachedKind,
    AttachedState,
    AttachedWith,
    CitationForm,
    CorpusImportRecord,
    CorpusImportRequest,
    EntryOrder,
    ImportMode,
    KeyForm,
    LabelMark,
    LabelRef,
)
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.content.search.corpus_search_support import ACTOR, make_corpus

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef
    from tests.content.search.corpus_search_support import Recorded

pytestmark = [pytest.mark.asyncio(loop_scope="module"), pytest.mark.xdist_group("corpus_search")]

_KEYED_RECORDS: Final = (
    CorpusImportRecord(key="10300058", text="Hiltrud Ausgedacht, nun.\n1. Asks for a benefice."),
    CorpusImportRecord(
        key="10300059", text="Gerold Erdacht, cleric. Mentions 10300058 in passing."
    ),
    CorpusImportRecord(key="Letter~1", text="A fictional letter whose key is no search syntax."),
)
_KEYED: Final = REGISTER_SEGMENTATION.model_copy(
    update={"key_forms": (KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}"),)}
)


async def test_a_document_is_found_by_its_key_in_full_or_in_its_corpus_short_form(
    search_module: ContentModule,
) -> None:
    """TR-B5-02, TR-B4-03; v1 accepted both (`regestIdFormatter.ts`): the whole query names a
    document's key, in full or in a short form its corpus declares, and that document comes first;
    a key the corpus lacks finds no document by key."""
    register = await make_corpus(search_module, _KEYED_RECORDS, _KEYED)

    async def first(query: str) -> tuple[str, bool] | None:
        result = await search_module.corpus_search.search(
            [register], query, segment_type=None, limit=10
        )
        return None if not result.hits else (result.hits[0].document_key, result.hits[0].by_key)

    assert await first("10300058") == ("10300058", True)
    assert await first("3/58") == ("10300058", True)
    assert await first(" 3 / 59 ") == ("10300059", True)
    assert await first("10399999") is None
    assert await first("3/99999") is None
    # A word that is no key is searched as text only.
    assert await first("benefice") == ("10300058", False)
    # A key is found even where it is no search syntax, on either engine (Sol S3).
    assert await first("Letter~1") == ("Letter~1", True)


async def test_the_document_a_key_names_comes_before_the_text_hits_and_only_once(
    search_module: ContentModule,
) -> None:
    """The merged order (search guide, R-3): the document whose key the query is, then the
    documents whose text matches, without the keyed one again."""
    register = await make_corpus(search_module, _KEYED_RECORDS, _KEYED)

    async def found(query: str) -> list[tuple[str, bool]]:
        result = await search_module.corpus_search.search(
            [register], query, segment_type=None, limit=10
        )
        return [(hit.document_key, hit.by_key) for hit in result.hits]

    assert await found("10300058") == [("10300058", True), ("10300059", False)]
    # MongoDB Search also finds "letter" in this document's text; light mode refuses the fuzzy
    # word but keeps the key. Either way it is listed once.
    assert await found("Letter~1") == [("Letter~1", True)]


async def test_hits_and_lists_carry_each_key_in_its_corpus_short_form(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    """F136 (Johannes, 2 Nov: "the short form and long form toggle ... for viewing the numbers of
    any corpus"): each hit and each listed document carries its key as its corpus version's first
    key form writes it, read when asked, so a corpus that declares a form shows it without any
    stored change; a key no form writes, or a corpus without forms, has none."""
    numbered = await make_corpus(search_module, _KEYED_RECORDS, _KEYED)
    for query, written in (("benefice", ("10300058", "3/58")), ("3/59", ("10300059", "3/59"))):
        found = await search_module.corpus_search.search(
            [numbered], query, segment_type=None, limit=10
        )
        assert (found.hits[0].document_key, found.hits[0].short_key) == written
    expected = {("10300058", "3/58"), ("10300059", "3/59"), ("Letter~1", None)}
    for order in (EntryOrder.CREATION, EntryOrder.KEY):
        page = await search_module.document_attachments.list_documents(
            numbered, query="", attached=None, order=order, offset=0, limit=10
        )
        assert {(entry.key, entry.short_key) for entry in page.listing.documents} == expected
    plain = await search_module.document_attachments.list_documents(
        register, query="", attached=None, order=EntryOrder.KEY, offset=0, limit=10
    )
    assert {entry.short_key for entry in plain.listing.documents} == {None}


async def test_a_corpus_imported_without_key_forms_shows_them_once_an_import_declares_them(
    search_module: ContentModule,
) -> None:
    """F136 (Johannes, 2 Nov: "we need to retrospectively do that now", "styles that might be
    defined at import"): a corpus imported before it declared its key forms gets them by an
    import with no documents and the new segmentation, the import's own way to change it. Its
    documents stay as they were, and its new version shows their keys short."""
    corpus = await search_module.corpora.create_corpus(
        project_id=ProjectId.generate(),
        name="Fictional",
        segmentation=REGISTER_SEGMENTATION,
        actor=ACTOR,
    )
    corpus_id = corpus.record.collection_id
    before = await search_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(
            records=_KEYED_RECORDS, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )
    after = await search_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(records=(), mode=ImportMode.UPSERT, segmentation=_KEYED),
        expected_version=before.version.commit,
        actor=ACTOR,
    )
    await search_module.search_preparation.until_prepared()
    assert after.created_version
    assert len(after.unchanged_item_ids) == len(_KEYED_RECORDS)

    async def written(version: CollectionVersionRef) -> set[tuple[str, str | None]]:
        page = await search_module.document_attachments.list_documents(
            version, query="", attached=None, order=EntryOrder.KEY, offset=0, limit=10
        )
        return {(entry.key, entry.short_key) for entry in page.listing.documents}

    assert {short for _, short in await written(before.version)} == {None}
    assert await written(after.version) == {
        ("10300058", "3/58"),
        ("10300059", "3/59"),
        ("Letter~1", None),
    }


async def test_a_citation_finds_its_document_first_and_opens_the_part_it_counts(
    search_module: ContentModule,
) -> None:
    """Johannes, 26 Nov 13:28 ("search for for example 1/234/5 for the subentries", "or with
    10100234-5") and 13:40 (count as the edition does): a whole query in one of the corpus's
    citation forms finds the document its key names, first, at the part its number counts; a
    number no part has finds nothing by key."""
    cited = _KEYED.model_copy(
        update={
            "citation_forms": (
                CitationForm(short="{document}/{segment}", first=0),
                CitationForm(short="{document}-{segment}", first=0),
            )
        }
    )
    register = await make_corpus(search_module, _KEYED_RECORDS, cited)

    async def first(query: str) -> tuple[str, str | None, str, str | None] | None:
        result = await search_module.corpus_search.search(
            [register], query, segment_type=None, limit=10
        )
        hit = next((hit for hit in result.hits if hit.by_key), None)
        if hit is None:
            return None
        part = None if hit.segment is None else str(hit.segment.segment_path)
        unit = None if hit.unit is None else str(hit.unit.segment_path)
        return hit.document_key, part, hit.snippet.text, unit

    for query, part, opening in (
        ("3/58/1", "subentry.1", "1. Asks for a benefice"),
        ("10300058-0", "head", "Hiltrud Ausgedacht"),
        (" 3 / 58 / 0 ", "head", "Hiltrud Ausgedacht"),
    ):
        found = await first(query)
        assert found is not None
        assert found[:2] == ("10300058", part)
        assert found[2].startswith(opening)  # the snippet is the part's own start
        assert found[3] == part  # the part is the hit's unit: it opens that part (F140, #218)
    assert await first("3/58/2") is None
    assert await first("3/99/1") is None
    # The document's own key is still the document, at no part.
    keyed = await first("3/58")
    assert keyed is not None
    assert (keyed[0], keyed[3]) == ("10300058", None)


async def test_a_cited_unit_keeps_a_label_only_on_that_unit_or_its_head(
    search_module: ContentModule, recorded: Recorded
) -> None:
    """#167, #218 (the orchestrator's default, built provisionally, awaiting acceptance; Sol r1
    finding 1 and its re-check): a citation's part is the hit's unit, whether hits are units or
    whole documents, so a label the filter names counts for it as for any unit, on that part
    or its head; a cited sibling without it is no hit. The document's own key still finds the
    document wherever its label lies."""
    cited = _KEYED.model_copy(
        update={"citation_forms": (CitationForm(short="{document}/{segment}", first=0),)}
    )
    entry = CorpusImportRecord(
        key="10300060",
        text="Hugo Erdichtet, cleric.\n1. Asks for a benefice.\n2. Asks for a dispensation.",
    )
    register = await make_corpus(search_module, (entry,), cited)
    listed = await search_module.corpora.list_documents(register, offset=0, limit=1)
    document = listed.documents[0].reference.item_id
    labels = VersionRef(ItemId.generate(), GitObjectId("1" * 40))
    place = LabelRef(labels.item_id, "place")
    recorded.data = [
        AttachedData(
            document=document,
            kind=AttachedKind.ANNOTATION,
            state=AttachedState.ACCEPTED,
            label_list=labels,
            labels=frozenset({place}),
            terms=frozenset(),
            label_marks=frozenset({LabelMark(place, SegmentPath.parse("subentry.1"), "")}),
        )
    ]
    with_place = AttachedWith(
        kinds=frozenset(), labels=frozenset({place}), terms=frozenset(), accepted_only=False
    )

    async def by_key(query: str, unit_type: str | None) -> tuple[list[str | None], int]:
        result = await search_module.corpus_search.search(
            [register],
            query,
            segment_type=None,
            unit_type=unit_type,
            limit=10,
            attached=with_place,
        )
        found = [
            None if hit.unit is None else str(hit.unit.segment_path)
            for hit in result.hits
            if hit.by_key
        ]
        return found, result.total

    for unit_type in ("subentry", None):
        assert (await by_key("3/60/1", unit_type))[0] == ["subentry.1"]
        assert (await by_key("3/60/2", unit_type))[0] == []
    # Units count as listed. A whole-document search still counts the entry where its own
    # text matches the words ("2"), as any document it leaves.
    assert await by_key("3/60/1", "subentry") == (["subentry.1"], 1)
    assert await by_key("3/60/2", "subentry") == ([], 0)
    assert await by_key("3/60", None) == ([None], 1)


async def test_a_cited_unit_in_a_search_of_one_kind_takes_the_label_from_that_kind_only(
    search_module: ContentModule, recorded: Recorded
) -> None:
    """F141 with #167, #218 (Sol review of the merge e2971f7c1): a search limited to a kind of
    segment takes the labels named from that kind only, for the cited part too. A label on the
    head and on subentry 2 leaves subentry 2 cited, never subentry 1 by its head."""
    cited = _KEYED.model_copy(
        update={"citation_forms": (CitationForm(short="{document}/{segment}", first=0),)}
    )
    entry = CorpusImportRecord(
        key="10300061",
        text="Hugo Erdichtet, cleric.\n1. Asks for a benefice.\n2. Asks for a dispensation.",
    )
    register = await make_corpus(search_module, (entry,), cited)
    listed = await search_module.corpora.list_documents(register, offset=0, limit=1)
    document = listed.documents[0].reference.item_id
    labels = VersionRef(ItemId.generate(), GitObjectId("1" * 40))
    place = LabelRef(labels.item_id, "place")
    recorded.data = [
        AttachedData(
            document=document,
            kind=AttachedKind.ANNOTATION,
            state=AttachedState.ACCEPTED,
            label_list=labels,
            labels=frozenset({place}),
            terms=frozenset(),
            label_marks=frozenset(
                {
                    LabelMark(place, SegmentPath.parse("head"), ""),
                    LabelMark(place, SegmentPath.parse("subentry.2"), ""),
                }
            ),
        )
    ]
    with_place = AttachedWith(
        kinds=frozenset(), labels=frozenset({place}), terms=frozenset(), accepted_only=False
    )

    async def by_key(query: str, unit_type: str | None) -> list[str | None]:
        result = await search_module.corpus_search.search(
            [register],
            query,
            segment_type="subentry",
            unit_type=unit_type,
            limit=10,
            attached=with_place,
        )
        return [
            None if hit.unit is None else str(hit.unit.segment_path)
            for hit in result.hits
            if hit.by_key
        ]

    for unit_type in ("subentry", None):
        assert await by_key("3/61/2", unit_type) == ["subentry.2"]
        assert await by_key("3/61/1", unit_type) == []
