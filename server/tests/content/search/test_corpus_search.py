"""DMW's one corpus search (content.md D-16), the same cases for both engines: light mode
(SQLite FTS5) and MongoDB Search, which needs `mongot` beside the test MongoDB (`conftest.py`).
The search by documents' keys is in `test_corpus_search_keys.py`. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.corpus import (
    AttachedData,
    AttachedKind,
    AttachedState,
    AttachedWith,
    CorpusImportRecord,
    CorpusImportRequest,
    EntryOrder,
    ImportMode,
    LabelMark,
    LabelPlace,
    LabelRef,
    NothingAttached,
    SearchTarget,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef
from tests.content.fictional_corpora import (
    FLAT_RECORDS,
    FLAT_SEGMENTATION,
    REGISTER_RECORDS,
    REGISTER_SEGMENTATION,
)
from tests.content.search.corpus_search_support import ACTOR, LIGHT, make_corpus, marked

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import AttachedFilter, CorpusSearchResult
    from dmw.kernel.refs import CollectionVersionRef
    from tests.content.search.corpus_search_support import Recorded

pytestmark = [pytest.mark.asyncio(loop_scope="module"), pytest.mark.xdist_group("corpus_search")]


async def _keys(
    module: ContentModule,
    versions: list[CollectionVersionRef],
    query: str,
    *,
    segment_type: str | None = None,
) -> list[str]:
    result = await module.corpus_search.search(versions, query, segment_type=segment_type, limit=10)
    return [hit.document_key for hit in result.hits]


async def test_words_are_required_in_the_document_not_in_one_segment(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    result: CorpusSearchResult = await search_module.corpus_search.search(
        [register], "cleric AND benefice", segment_type=None, limit=10
    )

    (hit,) = result.hits  # head and first subentry: v1's document-level AND
    assert hit.document_key == "1/1"
    assert hit.corpus_version == register
    phrase = await search_module.corpus_search.search(
        [register], '"benefice in Sonstwo"', segment_type=None, limit=10
    )
    (located,) = phrase.hits
    assert located.segment is not None
    assert located.segment.segment_path == SegmentPath.parse("subentry.1")
    assert "[benefice in Sonstwo]" in (marked(located.snippet) or "")
    # A phrase stands within one segment: "granted." ends one subentry, "Asks" starts the next.
    assert await _keys(search_module, [register], '"granted Asks"') == []


async def test_or_alternatives_segment_types_and_folded_accents(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    assert sorted(await _keys(search_module, [register], "abbess OR layman")) == ["1/2", "1/3"]
    assert sorted(await _keys(search_module, [register], "cleric dispensation OR layman")) == [
        "1/1",
        "1/3",
    ]
    assert await _keys(search_module, [register], "Asks", segment_type="head") == []
    assert sorted(await _keys(search_module, [register], "Asks", segment_type="subentry")) == [
        "1/1",
        "1/2",
    ]
    assert await _keys(search_module, [register], "Nirgéndwo") == ["1/1"]
    # Words the parser doesn't read as syntax are words, never the engine's operators.
    assert await _keys(search_module, [register], "cleric* benefice:") == ["1/1"]


async def test_a_search_sees_only_the_versions_it_names(search_module: ContentModule) -> None:
    first = await make_corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
    second = await search_module.corpora.import_documents(
        corpus_id=first.collection_id,
        request=CorpusImportRequest(
            records=(CorpusImportRecord(key="1/4", text="Hildebrand Ausgedacht, a scribe."),),
            mode=ImportMode.UPSERT,
            segmentation=None,
        ),
        expected_version=first.commit,
        actor=ACTOR,
    )
    await search_module.search_preparation.until_prepared()

    assert await _keys(search_module, [first], "scribe") == []
    assert await _keys(search_module, [second.version], "scribe") == ["1/4"]
    assert await _keys(search_module, [first], "scribe") == []
    assert await _keys(search_module, [second.version], "cleric") == ["1/1"]


async def test_one_search_over_several_corpora_names_each_hits_corpus(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    notes = await make_corpus(search_module, FLAT_RECORDS, FLAT_SEGMENTATION)

    result = await search_module.corpus_search.search(
        [register, notes, register], "invented", segment_type=None, limit=10
    )

    assert result.corpus_versions == (register, notes)
    assert sorted((hit.document_key, hit.corpus_version == notes) for hit in result.hits) == [
        ("1/1", False),
        ("note-b", True),
    ]


async def test_fuzzy_words_need_mongodb_search(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    if search_module.corpus_search.engine.engine.value == LIGHT:
        with pytest.raises(DmwError) as refused:
            await _keys(search_module, [register], "Fabelman~1")
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert refused.value.details["search_feature"] == "fuzzy"
    else:
        assert await _keys(search_module, [register], "Fabelman~1") == ["1/1"]
        assert await _keys(search_module, [register], "Fabelman~1 dispensaton~2") == ["1/1"]


async def test_queries_without_a_word_or_corpus_are_refused(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    for query in ("  ", '""', "x" * 501):
        with pytest.raises(DmwError) as empty:
            await _keys(search_module, [register], query)
        assert empty.value.code is ErrorCode.INVALID_VALUE
        # Sol N2: only a query too long to look up says its limit; a syntax refusal comes after
        # the key lookup found no such key.
        assert ("maximum_characters" in empty.value.details) is (len(query) > 500)
    with pytest.raises(DmwError) as no_corpus:
        await _keys(search_module, [], "cleric")
    assert no_corpus.value.code is ErrorCode.INVALID_VALUE


_MODEL: Final = "https://dmw.example.org/model#"


async def test_the_search_and_the_lists_filter_by_the_data_attached(
    search_module: ContentModule, recorded: Recorded, register: CollectionVersionRef
) -> None:
    """F88, F91 and Simeon's search (CO-12): every kind, label and term named is required;
    `NothingAttached` is v1's raw regests; each hit and entry shows its most developed form
    first, as the process ontology orders the kinds."""
    listed = await search_module.corpora.list_documents(register, offset=0, limit=10)
    ids = {entry.key: entry.reference.item_id for entry in listed.documents}
    labels = ItemId.generate()
    person, place = LabelRef(labels, "person"), LabelRef(labels, "place")
    recorded.data = [
        _data(ids["1/1"], AttachedKind.ANNOTATION, AttachedState.ACCEPTED, {person, place}),
        _data(ids["1/1"], AttachedKind.EXTRACTION_RESULT, AttachedState.PROPOSED, terms={"holds"}),
        _data(ids["1/2"], AttachedKind.ANNOTATION, AttachedState.PROPOSED, {person}),
    ]

    async def keys(query: str, attached: AttachedFilter) -> list[str]:
        result = await search_module.corpus_search.search(
            [register], query, segment_type=None, limit=10, attached=attached
        )
        return sorted(hit.document_key for hit in result.hits)

    assert await keys("Asks", _with(kinds={AttachedKind.ANNOTATION})) == ["1/1", "1/2"]
    assert await keys("Asks", _with(labels={person, place})) == ["1/1"]
    assert await keys("Asks", _with(kinds={AttachedKind.ANNOTATION}, accepted_only=True)) == ["1/1"]
    assert await keys("Asks", _with(terms={f"{_MODEL}holds"})) == ["1/1"]
    assert (
        await keys("Asks", _with(kinds={AttachedKind.EXTRACTION_RESULT}, accepted_only=True)) == []
    )
    assert await keys("cleric OR abbess OR layman", NothingAttached(accepted_only=False)) == ["1/3"]
    found = await search_module.corpus_search.search(
        [register], "Ortwin", segment_type=None, limit=10
    )
    assert found.attachments[ids["1/1"]].forms == (
        (AttachedKind.EXTRACTION_RESULT, AttachedState.PROPOSED),
        (AttachedKind.ANNOTATION, AttachedState.ACCEPTED),
    )

    page = await search_module.document_attachments.list_documents(
        register,
        query="",
        attached=_with(kinds={AttachedKind.ANNOTATION}),
        order=EntryOrder.KEY,
        offset=0,
        limit=10,
    )
    assert [entry.key for entry in page.listing.documents] == ["1/1", "1/2"]
    assert page.listing.total_document_count == 2
    assert set(page.attachments) == {ids["1/1"], ids["1/2"]}
    raw = await search_module.document_attachments.list_documents(
        register,
        query="",
        attached=NothingAttached(accepted_only=True),
        order=EntryOrder.CREATION,
        offset=0,
        limit=10,
    )
    assert [entry.key for entry in raw.listing.documents] == ["1/2", "1/3"]


async def test_a_search_in_one_kind_of_segment_takes_its_labels_from_that_kind_too(
    search_module: ContentModule, recorded: Recorded, register: CollectionVersionRef
) -> None:
    """F141 (Johannes, 2 Nov: "an option for segements to be searched for, so if we for example
    wnat to search in head") with Simeon's header and subentry labels (CO-12, amended 2 Nov): a
    search limited to a kind of segment matches its words there and keeps only the documents
    whose named labels lie in that kind of segment; the lists take the same scope, and the
    choices count each label's documents per kind of segment. Without a scope, a label counts
    wherever it lies."""
    listed = await search_module.corpora.list_documents(register, offset=0, limit=10)
    ids = {entry.key: entry.reference.item_id for entry in listed.documents}
    person = LabelRef(ItemId.generate(), "person")
    recorded.data = [
        _data(
            ids["1/1"],
            AttachedKind.ANNOTATION,
            AttachedState.ACCEPTED,
            {person},
            in_segments={(person, "head")},
        ),
        _data(
            ids["1/2"],
            AttachedKind.ANNOTATION,
            AttachedState.ACCEPTED,
            {person},
            in_segments={(person, "subentry")},
        ),
    ]

    async def keys(query: str, segment_type: str | None) -> list[str]:
        result = await search_module.corpus_search.search(
            [register], query, segment_type=segment_type, limit=10, attached=_with(labels={person})
        )
        return sorted(hit.document_key for hit in result.hits)

    assert await keys("Asks", None) == ["1/1", "1/2"]
    assert await keys("Asks", "subentry") == ["1/2"]
    assert await keys("cleric OR abbess", "head") == ["1/1"]
    page = await search_module.document_attachments.list_documents(
        register,
        query="",
        attached=_with(labels={person}),
        segment_type="head",
        order=EntryOrder.KEY,
        offset=0,
        limit=10,
    )
    assert [entry.key for entry in page.listing.documents] == ["1/1"]
    choices = await search_module.document_attachments.choices(ProjectId.generate())
    assert choices.labels == {person: 2}
    assert choices.label_segments == {person: {"head": 1, "subentry": 1}}


async def test_the_total_counts_every_match_beyond_the_page(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    """v1's total (`$count` after `$search`): how many documents match, the page aside."""
    every = await search_module.corpus_search.search(
        [register], "Asks", segment_type=None, limit=10
    )
    page = await search_module.corpus_search.search([register], "Asks", segment_type=None, limit=1)
    assert len(every.hits) > 1
    assert (len(page.hits), page.total, every.total) == (1, len(every.hits), len(every.hits))


async def test_the_total_counts_the_hits_listed_over_two_versions_of_one_corpus(
    search_module: ContentModule,
) -> None:
    """Two versions of a corpus hold the same unchanged entry: the total counts it as often as
    the hits list it, found by key, by words, or both (Sol r2). `1/3`'s text holds no word of
    its key, so only the key finds it."""
    first = await make_corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
    second = await search_module.corpora.import_documents(
        corpus_id=first.collection_id,
        request=CorpusImportRequest(
            records=(CorpusImportRecord(key="1/4", text="Hildebrand Ausgedacht, a scribe."),),
            mode=ImportMode.UPSERT,
            segmentation=None,
        ),
        expected_version=first.commit,
        actor=ACTOR,
    )
    await search_module.search_preparation.until_prepared()
    searches = [(query, SearchTarget.TEXT) for query in ("1/3", "1/1", "cleric", "1/3 OR scribe")]
    for query, target in [*searches, ("1/3", SearchTarget.STATEMENTS)]:
        result = await search_module.corpus_search.search(
            [first, second.version], query, segment_type=None, limit=10, target=target
        )
        assert result.hits, (query, target)
        assert result.total == len(result.hits), (query, target)


async def test_header_and_subentry_labels_side_by_side_each_lie_where_named(
    search_module: ContentModule, recorded: Recorded, register: CollectionVersionRef
) -> None:
    """Simeon's header labels and subentry labels in one search (v1's two lists, generic): each
    label named with a kind of segment must lie there, whatever the search is limited to."""
    listed = await search_module.corpora.list_documents(register, offset=0, limit=10)
    ids = {entry.key: entry.reference.item_id for entry in listed.documents}
    labels = ItemId.generate()
    person, place = LabelRef(labels, "person"), LabelRef(labels, "place")
    recorded.data = [
        _data(
            ids[key],
            AttachedKind.ANNOTATION,
            AttachedState.ACCEPTED,
            {person, place},
            in_segments={(person, person_in), (place, place_in)},
        )
        for key, person_in, place_in in (("1/1", "head", "subentry"), ("1/2", "subentry", "head"))
    ]
    placed = AttachedWith(
        frozenset(),
        frozenset(),
        frozenset(),
        accepted_only=False,
        placed=frozenset({LabelPlace(person, "head"), LabelPlace(place, "subentry")}),
    )
    for segment_type in (None, "subentry"):
        result = await search_module.corpus_search.search(
            [register], "Asks", segment_type=segment_type, limit=10, attached=placed
        )
        assert [hit.document_key for hit in result.hits] == ["1/1"]


async def test_a_search_in_attached_statements_finds_documents_by_what_their_statements_say(
    search_module: ContentModule, recorded: Recorded, register: CollectionVersionRef
) -> None:
    """F141 (Johannes, 2 Nov: "Compared to what simeon has in the branch we are far behind")
    with Simeon's "Search T-/A-boxes" (CO-12, amended 2 Nov): searched in attached statements,
    the words are matched in the texts the documents' statements say, not in the documents'
    own text, the best matching first; each hit's snippet is the statement that matches, and
    the filters still apply, and a key still finds its document first. The choices count the
    documents there is such a text for, so the search is offered only where it can find one."""
    listed = await search_module.corpora.list_documents(register, offset=0, limit=10)
    ids = {entry.key: entry.reference.item_id for entry in listed.documents}
    recorded.data = [
        _data(
            ids["1/2"],
            AttachedKind.EXTRACTION_RESULT,
            AttachedState.ACCEPTED,
            texts={"Imma Erfunden", "abbess of a convent in Sonstwo"},
        ),
        _data(
            ids["1/2"],
            AttachedKind.EXTRACTION_RESULT,
            AttachedState.PROPOSED,
            texts={"Fridolin Ausgedacht, her brother"},
        ),
        _data(
            ids["1/3"],
            AttachedKind.EXTRACTION_RESULT,
            AttachedState.PROPOSED,
            texts={"Konrad, a layman of Sonstwo near Nirgendwo"},
        ),
    ]

    async def found(query: str, *, accepted_only: bool = False) -> list[tuple[str, str]]:
        result = await search_module.corpus_search.search(
            [register],
            query,
            segment_type=None,
            limit=10,
            attached=_with(accepted_only=accepted_only),
            target=SearchTarget.STATEMENTS,
        )
        return [(hit.document_key, marked(hit.snippet) or "") for hit in result.hits]

    # The document's own text holds "Sonstwo" in 1/1 only; the statements hold it for 1/2 and 1/3.
    assert await _keys(search_module, [register], "Sonstwo") == ["1/1"]
    assert await found("Sonstwo Nirgendwo") == [("1/3", "…a layman of [Sonstwo] near [Nirgendwo]")]
    assert [key for key, _ in await found("Sonstwo OR Nirgendwo")] == ["1/3", "1/2"]
    assert await found("abbess") == [("1/2", "[abbess] of a convent in Sonstwo")]
    assert [key for key, _ in await found("Sonstwo", accepted_only=True)] == ["1/2"]
    # Sol r1 S2: accepted data only matches what accepted statements say, even on a document
    # that has accepted ones too.
    assert [key for key, _ in await found("Fridolin")] == ["1/2"]
    assert await found("Fridolin", accepted_only=True) == []
    # F135: a key finds its document wherever the words are matched; no statement says "1/3".
    assert [key for key, _ in await found("1/3")] == ["1/3"]
    choices = await search_module.document_attachments.choices(ProjectId.generate())
    assert choices.stated_documents == 2


async def test_a_unit_hit_keeps_a_label_only_on_the_unit_or_its_head(
    search_module: ContentModule, register: CollectionVersionRef, recorded: Recorded
) -> None:
    """#167, #218 (the orchestrator's default, built provisionally, awaiting acceptance): with
    a hit unit, a label the filter names counts where it lies on that unit or on the head that
    leads it, never on a sibling subentry; the total counts the same hits."""
    listed = await search_module.corpora.list_documents(register, offset=0, limit=10)
    ids = {entry.key: entry.reference.item_id for entry in listed.documents}
    labels = ItemId.generate()
    person, place = LabelRef(labels, "person"), LabelRef(labels, "place")
    recorded.data = [
        _data(
            ids["1/1"],
            AttachedKind.ANNOTATION,
            AttachedState.ACCEPTED,
            {person, place},
            in_segments={(person, "head"), (place, "subentry.1")},
        )
    ]

    async def units(attached: AttachedWith) -> tuple[list[str], int]:
        result = await search_module.corpus_search.search(
            [register], "Asks", segment_type=None, unit_type="subentry", limit=10, attached=attached
        )
        found = [f"{hit.document_key}#{hit.unit.segment_path}" for hit in result.hits if hit.unit]
        return sorted(found), result.total

    assert await units(_with(labels={place})) == (["1/1#subentry.1"], 1)
    assert await units(_with(labels={person})) == (["1/1#subentry.1", "1/1#subentry.2"], 2)
    in_subentry = AttachedWith(
        kinds=frozenset(),
        labels=frozenset(),
        terms=frozenset(),
        accepted_only=False,
        placed=frozenset({LabelPlace(place, "subentry")}),
    )
    assert await units(in_subentry) == (["1/1#subentry.1"], 1)


def _data(
    document: ItemId,
    kind: AttachedKind,
    state: AttachedState,
    labels: set[LabelRef] | None = None,
    *,
    terms: set[str] | None = None,
    in_segments: set[tuple[LabelRef, str]] | None = None,
    texts: set[str] | None = None,
) -> AttachedData:
    label_lists = {label.label_list for label in labels or ()}
    return AttachedData(
        document=document,
        kind=kind,
        state=state,
        label_list=next(
            (VersionRef(item_id, GitObjectId("1" * 40)) for item_id in label_lists), None
        ),
        labels=frozenset(labels or ()),
        terms=frozenset(f"{_MODEL}{term}" for term in terms or ()),
        label_marks=frozenset(
            LabelMark(label, SegmentPath.parse(segment_type), "")
            for label, segment_type in in_segments or ()
        ),
        texts=frozenset(texts or ()),
    )


def _with(
    *,
    kinds: set[AttachedKind] | None = None,
    labels: set[LabelRef] | None = None,
    terms: set[str] | None = None,
    accepted_only: bool = False,
) -> AttachedWith:
    return AttachedWith(
        kinds=frozenset(kinds or ()),
        labels=frozenset(labels or ()),
        terms=frozenset(terms or ()),
        accepted_only=accepted_only,
    )
