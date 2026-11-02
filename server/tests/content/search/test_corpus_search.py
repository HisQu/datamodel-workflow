"""DMW's one corpus search (content.md D-16), the same cases for both engines: light mode
(SQLite FTS5) and MongoDB Search, which needs `mongot` beside the test MongoDB. All data
is fictional."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.content import build_content_module_from_parts, light_search_adapters
from dmw.content.public.corpus import (
    AttachedData,
    AttachedKind,
    AttachedState,
    AttachedWith,
    CorpusImportRecord,
    CorpusImportRequest,
    EntryOrder,
    ImportMode,
    KeyForm,
    LabelPlace,
    LabelRef,
    NothingAttached,
)
from dmw.content.search.mongo_corpus_search import (
    DOCUMENTS_COLLECTION,
    VERSIONS_COLLECTION,
    MongoCorpusSearch,
)
from dmw.data import build_check_engine
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.documents import SearchIndexDefinition
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef
from dmw.threads import ThreadsStepCatalogue
from tests.content.conftest import settings_for
from tests.content.fictional_corpora import (
    FLAT_RECORDS,
    FLAT_SEGMENTATION,
    REGISTER_RECORDS,
    REGISTER_SEGMENTATION,
)
from tests.content.in_memory_records import InMemoryContentRecords
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.content.support import FixedProjectCurators, version_store_provider
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.content import ContentModule
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.public.corpus import AttachedFilter, CorpusSearchResult
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.refs import CollectionVersionRef

ACTOR: Final = UserId.generate()
LIGHT: Final = "sqlite_fts5"
MONGODB_SEARCH: Final = "mongodb_search"

pytestmark = [pytest.mark.asyncio(loop_scope="module"), pytest.mark.xdist_group("corpus_search")]


@pytest_asyncio.fixture(
    scope="module",
    loop_scope="module",
    params=[
        LIGHT,
        pytest.param(MONGODB_SEARCH, marks=pytest.mark.mongo_integration),
    ],
)
async def search_module(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory, recorded: Recorded
) -> AsyncIterator[ContentModule]:
    tmp_path = tmp_path_factory.mktemp("corpus-search")
    with pytest.MonkeyPatch.context() as patch:
        clear_dmw_environment(patch)
        settings = (
            settings_for(tmp_path) if request.param == LIGHT else mongo_test_settings(tmp_path)
        )
    if request.param == LIGHT:
        async with _module(settings, connection=None, recorded=recorded) as module:
            yield module
        return
    async with mongo_test_connection(settings) as connection:
        await _require_mongot(connection)
        async with _module(settings, connection=connection, recorded=recorded) as module:
            yield module


class Recorded:
    """Module D's port: the results a test records on documents."""

    def __init__(self) -> None:
        self.data: list[AttachedData] = []

    async def attached_to_documents(self, project_id: ProjectId) -> list[AttachedData]:  # noqa: ARG002 - one project per test
        return self.data


@pytest.fixture(scope="module")
def recorded() -> Recorded:
    return Recorded()


@pytest.fixture(autouse=True)
def isolated_attached_data(recorded: Recorded) -> None:
    recorded.data = []


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def register(search_module: ContentModule) -> CollectionVersionRef:
    return await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)


async def _require_mongot(connection: DatabaseConnection) -> None:
    probe = SearchIndexDefinition(name="probe", definition={"mappings": {"dynamic": True}})
    try:
        await connection.document_collection("content_search_probe").ensure_search_index(probe)
    except DmwError as error:
        if error.details.get("dependency") != "mongot":
            raise
        pytest.skip(f"The test MongoDB serves no MongoDB Search: mongot is missing ({error})")


def _adapters(settings: DmwSettings, connection: DatabaseConnection | None) -> dict[str, object]:
    light = light_search_adapters(settings.content.search_index_directory)
    if connection is None:
        return dict(light)
    return {
        "corpus_search": MongoCorpusSearch(
            connection.document_collection(DOCUMENTS_COLLECTION),
            connection.document_collection(VERSIONS_COLLECTION),
            ready_timeout_seconds=60,
        ),
        "corpus_entry_index": light["corpus_entry_index"],
    }


class _module:  # noqa: N801 - used as `async with _module(...)`
    def __init__(
        self, settings: DmwSettings, *, connection: DatabaseConnection | None, recorded: Recorded
    ) -> None:
        self._settings = settings
        self._connection = connection
        self._recorded = recorded
        self._engine = build_check_engine(settings.data.checks)

    async def __aenter__(self) -> ContentModule:
        self._engine.start()
        return build_content_module_from_parts(
            self._settings.content,
            provider=version_store_provider(self._settings.content.repositories_root_directory),
            records=InMemoryContentRecords(),
            check_engine=self._engine,
            step_catalogue=ThreadsStepCatalogue(),
            iri_base=self._settings.data.identifiers.iri_base,
            project_curators=FixedProjectCurators(),
            now=lambda: datetime.now(UTC),
            recorded_results=self._recorded,
            **_adapters(self._settings, self._connection),  # type: ignore[arg-type]
        )

    async def __aexit__(self, *_: object) -> None:
        await self._engine.stop()


async def _corpus(
    module: ContentModule,
    records: tuple[CorpusImportRecord, ...],
    segmentation: SegmentationConfiguration,
) -> CollectionVersionRef:
    corpus = await module.corpora.create_corpus(
        project_id=ProjectId.generate(), name="Fictional", segmentation=segmentation, actor=ACTOR
    )
    result = await module.corpora.import_documents(
        corpus_id=corpus.record.collection_id,
        request=CorpusImportRequest(
            records=records, mode=ImportMode.REPLACE_ALL, segmentation=None
        ),
        expected_version=None,
        actor=ACTOR,
    )
    return result.version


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
    assert "[benefice in Sonstwo]" in located.snippet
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
    first = await _corpus(search_module, REGISTER_RECORDS, REGISTER_SEGMENTATION)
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

    assert await _keys(search_module, [first], "scribe") == []
    assert await _keys(search_module, [second.version], "scribe") == ["1/4"]
    assert await _keys(search_module, [first], "scribe") == []
    assert await _keys(search_module, [second.version], "cleric") == ["1/1"]


async def test_one_search_over_several_corpora_names_each_hits_corpus(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    notes = await _corpus(search_module, FLAT_RECORDS, FLAT_SEGMENTATION)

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


def _data(
    document: ItemId,
    kind: AttachedKind,
    state: AttachedState,
    labels: set[LabelRef] | None = None,
    *,
    terms: set[str] | None = None,
    in_segments: set[tuple[LabelRef, str]] | None = None,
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
        label_places=frozenset(
            LabelPlace(label, segment_type) for label, segment_type in in_segments or ()
        ),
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


_KEYED_RECORDS: Final = (
    CorpusImportRecord(key="10300058", text="Hiltrud Ausgedacht, nun.\n1. Asks for a benefice."),
    CorpusImportRecord(
        key="10300059", text="Gerold Erdacht, cleric. Mentions 10300058 in passing."
    ),
    CorpusImportRecord(key="Letter~1", text="A fictional letter whose key is no search syntax."),
)


async def test_a_document_is_found_by_its_key_in_full_or_in_its_corpus_short_form(
    search_module: ContentModule,
) -> None:
    """TR-B5-02, TR-B4-03; v1 accepted both (`regestIdFormatter.ts`): the whole query names a
    document's key, in full or in a short form its corpus declares, and that document comes first;
    a key the corpus lacks finds no document by key."""
    keyed = REGISTER_SEGMENTATION.model_copy(
        update={"key_forms": (KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}"),)}
    )
    register = await _corpus(search_module, _KEYED_RECORDS, keyed)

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


async def test_hits_and_lists_carry_each_key_in_its_corpus_short_form(
    search_module: ContentModule, register: CollectionVersionRef
) -> None:
    """F136 (Johannes, 2 Nov: "the short form and long form toggle ... for viewing the numbers of
    any corpus"): each hit and each listed document carries its key as its corpus version's first
    key form writes it, read when asked, so a corpus that declares a form shows it without any
    stored change; a key no form writes, or a corpus without forms, has none."""
    keyed = REGISTER_SEGMENTATION.model_copy(
        update={"key_forms": (KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}"),)}
    )
    numbered = await _corpus(search_module, _KEYED_RECORDS, keyed)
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
    keyed = REGISTER_SEGMENTATION.model_copy(
        update={"key_forms": (KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}"),)}
    )
    after = await search_module.corpora.import_documents(
        corpus_id=corpus_id,
        request=CorpusImportRequest(records=(), mode=ImportMode.UPSERT, segmentation=keyed),
        expected_version=before.version.commit,
        actor=ACTOR,
    )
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
