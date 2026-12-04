"""The library search (F38): items in DMW's one search syntax, artifacts by their content
and content type; the process items unless other kinds are named. All items are fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.discovery.library_search import search_items
from dmw.content.process.discovery.ranking import DiscoverableItem, rank_items
from dmw.content.public.process import ArtifactContent, ArtifactMediaType
from dmw.content.public.project import CompetencyQuestionContent, CreateItem, ProjectItemKind
from dmw.content.search.query import parse_search_query
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.process.test_project_libraries import fictional_library, pinning_project
from tests.content.search.corpus_search_support import marked
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.search.query import SearchQuery


def _artifact(name: str, text: str, description: str = "") -> DiscoverableItem:
    return DiscoverableItem(
        VersionRef(ItemId.generate(), GitObjectId("1" * 40)),
        ProjectItemKind.ARTIFACT,
        name,
        description,
        {"schema": "markdown"},
        "digest",
        None,
        text,
    )


def _query(text: str) -> SearchQuery:
    query = parse_search_query(text)
    assert query is not None
    return query


def test_items_match_by_name_description_or_body_in_the_one_syntax() -> None:
    glossary = _artifact("Glossary", "Abbreviations of the invented chancery: cler., dioc.")
    named = _artifact("Abbreviations", "A list.")
    described = _artifact("Notes", "Nothing here.", "Expands abbreviations")
    unrelated = _artifact("Harbour map", "Fictional quays.")
    items = [unrelated, glossary, described, named]

    found = search_items(_query("abbreviations"), "abbreviations", items, limit=10)

    assert [hit.item for hit in found] == [named, described, glossary]
    assert found[2].snippet is not None
    assert "[Abbreviations]" in (marked(found[2].snippet) or "")
    phrase = search_items(_query('"invented chancery" OR quays'), "", items, limit=10)
    assert [hit.item for hit in phrase] == [glossary, unrelated]
    assert [hit.item for hit in search_items(_query("chancry~1"), "", items, limit=10)] == [
        glossary
    ]
    assert [hit.item for hit in search_items(_query("cahncery~1"), "", items, limit=10)] == [
        glossary  # one transposition is one edit
    ]
    assert search_items(_query("cahncry~1"), "", items, limit=10) == ()
    assert search_items(_query("chancery harbour"), "", items, limit=10) == ()
    # One scoring owner: a repeated word counts once, as in the similarity ranking.
    (repeated,) = search_items(
        _query("Glossary glossary"), "Glossary glossary", [glossary], limit=1
    )
    (similar,) = rank_items("Glossary glossary", [glossary], limit=1)
    assert repeated.score == similar.score


@pytest.mark.asyncio
async def test_the_library_search_filters_by_kind_and_content_type(
    content_module: ContentModule,
) -> None:
    def artifact(name: str, schema: str, content: str) -> CreateItem:
        return CreateItem(
            ArtifactContent(
                kind="artifact",
                name=name,
                media_type=ArtifactMediaType.MARKDOWN,
                schema=schema,
                derived_from=(),
                content=content,
            )
        )

    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add fictional artifacts",
        edits=[
            artifact("Harbour guide", "markdown", "Quays of the invented harbour."),
            artifact("Harbour terms", "fictional-glossary", "Quay: a fictional landing."),
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which harbours does the fictional register list?",
                    sparql="SELECT ?harbour WHERE { ?harbour a <urn:fictional:Harbour> }",
                    example_answer=None,
                    expected_result=None,
                    tags=(),
                )
            ),
        ],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    discovery = content_module.process_discovery

    every = await discovery.search(version, "quay*", kinds=[ProjectItemKind.ARTIFACT])
    whole = await discovery.search(version, '"quay"', kinds=[ProjectItemKind.ARTIFACT])
    glossaries = await discovery.search(version, "harbour", schemas=["fictional-glossary"])
    steps = await discovery.search(version, "harbour", kinds=[ProjectItemKind.STEP])

    # The one search syntax: `*` is no operator, and a bare word matches the words it starts
    # ("Quays"); a phrase is whole words.
    assert sorted(hit.item.name for hit in every) == ["Harbour guide", "Harbour terms"]
    assert [hit.item.name for hit in whole] == ["Harbour terms"]
    assert [hit.item.name for hit in glossaries] == ["Harbour terms"]
    assert steps == ()
    listed = await discovery.search(version, "  ", kinds=[ProjectItemKind.ARTIFACT])
    typed = await discovery.search(version, "", schemas=["markdown"])
    assert [(hit.item.name, hit.item.details["schema"]) for hit in listed] == [
        ("Harbour guide", "markdown"),
        ("Harbour terms", "fictional-glossary"),
    ]
    assert [hit.item.name for hit in typed] == ["Harbour guide"]
    # An item selector may read any kind, so a kind named is searched though not a process item.
    questions = await discovery.search(version, "", kinds=[ProjectItemKind.COMPETENCY_QUESTION])
    assert [hit.item.kind for hit in questions] == [ProjectItemKind.COMPETENCY_QUESTION]
    unnamed = await discovery.search(version, "harbours")
    assert ProjectItemKind.COMPETENCY_QUESTION not in {hit.item.kind for hit in unnamed}
    with pytest.raises(DmwError) as no_word:
        await discovery.search(version, '""')
    assert no_word.value.code is ErrorCode.INVALID_VALUE


@pytest.mark.asyncio
async def test_the_library_search_finds_the_items_of_the_libraries_a_project_pins(
    content_module: ContentModule,
) -> None:
    """A project uses its pinned libraries' steps and tools (PG-5), so its search finds them
    beside its own items, with or without words (F67: "Show: Tool" found nothing in RG)."""
    library, version, step, _flow = await fictional_library(content_module)
    project, labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)
    discovery = content_module.process_discovery

    listed = await discovery.search(latest, "", kinds=[ProjectItemKind.STEP])
    found = await discovery.search(latest, "annotate", kinds=[ProjectItemKind.STEP])
    similar = await discovery.find(latest, "Annotate entities", kinds=[ProjectItemKind.STEP])
    own = await discovery.search(latest, "", kinds=[ProjectItemKind.LABEL_LIST])

    assert step in {str(hit.item.reference) for hit in listed}
    assert [str(hit.item.reference) for hit in found] == [step]
    assert step in {str(hit.item.reference) for hit in similar}
    assert [str(hit.item.reference) for hit in own] == [labels]
