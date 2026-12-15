"""Spec: threads.md T-3a ("Reading is not a choice") and mcp-endpoint.md, `search_corpus`. An
agent searches the corpus it may read: the Run's corpus version alone where the Run binds one,
else, as in an authoring Run, each of the project's corpora at its latest version, archived
ones and other projects' left out. It is told which versions it searched; each hit names its
exact document version. Pure, over in-memory fakes."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.mcp.tools.corpus import SearchCorpus, SearchCorpusInput
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext

LETTERS = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'a' * 40}")
NOTES = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'b' * 40}")
OLD = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'c' * 40}")
ELSEWHERE = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'d' * 40}")
LETTER = f"{ItemId.generate()}@{'e' * 40}"


@dataclass
class _Corpora:
    """The project's corpora as the tool lists them, in memory."""

    versions: tuple[CollectionVersionRef, ...] = (LETTERS, NOTES, OLD, ELSEWHERE)
    archived: frozenset[CollectionVersionRef] = frozenset({OLD})
    foreign: frozenset[CollectionVersionRef] = frozenset({ELSEWHERE})

    async def list_corpora(self, project_id: object) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(collection_id=v, archived_at="then" if v in self.archived else None)
            for v in self.versions
            if (v in self.foreign) == (project_id != "project")
        ]

    async def latest_version(self, version: CollectionVersionRef) -> CollectionVersionRef:
        return version


@dataclass
class _Search:
    """The corpus search, in memory: one hit in the letter, and which versions it searched."""

    searched: list[list[CollectionVersionRef]] = field(default_factory=list)

    async def search(
        self,
        versions: Sequence[CollectionVersionRef],
        query: str,
        *,
        segment_type: str | None,
        limit: int,
    ) -> SimpleNamespace:
        del query, segment_type, limit
        self.searched.append(list(versions))
        hit = SimpleNamespace(
            segment=None,
            document=LETTER,
            document_key="wendelin.txt",
            snippet=SimpleNamespace(text="Lieber Wendelin"),
            score=1.0,
        )
        return SimpleNamespace(hits=[hit], index=SimpleNamespace(value="ready"))


def _context(search: _Search, bound: CollectionVersionRef | None) -> ToolContext:
    loaded = SimpleNamespace(
        thread=SimpleNamespace(project_id="project"),
        view=SimpleNamespace(
            bindings=SimpleNamespace(corpus_version=None if bound is None else str(bound))
        ),
    )
    content = SimpleNamespace(corpora=_Corpora(), corpus_search=search)
    settings = SimpleNamespace(maximum_search_results=50)
    return cast("ToolContext", SimpleNamespace(content=content, loaded=loaded, settings=settings))


async def _searched(
    bound: CollectionVersionRef | None,
) -> tuple[list[list[CollectionVersionRef]], dict[str, JsonValue], tuple[str, ...]]:
    search = _Search()
    result = await SearchCorpus().run(_context(search, bound), SearchCorpusInput(query="Wendelin"))
    output = cast("dict[str, JsonValue]", result.output.model_dump(mode="json"))
    return search.searched, output, result.references_read


@pytest.mark.asyncio
async def test_a_run_without_a_corpus_searches_each_of_the_projects_corpora() -> None:
    searched, output, read = await _searched(None)

    assert searched == [[LETTERS, NOTES]], "not the archived one, not another project's"
    assert output["corpus_versions"] == [str(LETTERS), str(NOTES)]
    assert read == (str(LETTERS), str(NOTES))
    hits = cast("list[dict[str, JsonValue]]", output["hits"])
    assert [hit["document"] for hit in hits] == [LETTER], "each hit names its exact version"


@pytest.mark.asyncio
async def test_a_run_that_binds_a_corpus_version_searches_only_that_one() -> None:
    searched, output, read = await _searched(NOTES)

    assert searched == [[NOTES]]
    assert output["corpus_versions"] == [str(NOTES)]
    assert read == (str(NOTES),)
