"""Spec: mcp-endpoint.md, `describe_corpus`. An agent learns what the corpus it will work on
holds, in counts and kinds only: the Run's corpus version, or, for a Run that binds none such
as an authoring Run, each of the project's corpora at its latest version, archived ones left
out. No text, key or title reaches it. Pure, over in-memory fakes."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import Action
from dmw.api.mcp.tools.corpus import DescribeCorpus, DescribeCorpusInput
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext

LETTERS = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'a' * 40}")
NOTES = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'b' * 40}")
ELSEWHERE = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'d' * 40}")
OLD = CollectionVersionRef.parse(f"{CollectionId.generate()}@{'c' * 40}")


def _letter(paragraphs: int, metadata: dict[str, str]) -> SimpleNamespace:
    """A document whose root is a letter with a heading and `paragraphs` paragraphs."""
    children = (
        SimpleNamespace(segment_type="heading", children=()),
        *(SimpleNamespace(segment_type="paragraph", children=()) for _ in range(paragraphs)),
    )
    root = SimpleNamespace(segment_type="letter", children=children)
    return SimpleNamespace(
        document=SimpleNamespace(
            key="secret-key", metadata=metadata, root_segment=root, text="Dear Ortwin"
        )
    )


@dataclass
class _Corpora:
    """The corpus service as `describe_corpus` reads it, in memory."""

    documents: dict[CollectionVersionRef, list[SimpleNamespace]]
    archived: frozenset[CollectionVersionRef] = field(default_factory=frozenset)
    foreign: frozenset[CollectionVersionRef] = field(default_factory=frozenset)
    """Corpora of another project."""
    read: list[CollectionVersionRef] = field(default_factory=list)

    async def list_corpora(self, project_id: object) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(collection_id=v, archived_at="then" if v in self.archived else None)
            for v in self.documents
            if (v in self.foreign) == (project_id != "project")
        ]

    async def latest_version(self, version: CollectionVersionRef) -> CollectionVersionRef:
        return version

    async def list_documents(
        self, version: CollectionVersionRef, *, offset: int, limit: int
    ) -> SimpleNamespace:
        del offset, limit
        return SimpleNamespace(total_document_count=len(self.documents[version]))

    async def iter_documents(self, version: CollectionVersionRef) -> AsyncIterator[SimpleNamespace]:
        self.read.append(version)
        for document in self.documents[version]:
            yield document


def _context(corpora: _Corpora, bound: CollectionVersionRef | None) -> ToolContext:
    loaded = SimpleNamespace(
        thread=SimpleNamespace(project_id="project"),
        view=SimpleNamespace(
            bindings=SimpleNamespace(corpus_version=None if bound is None else str(bound))
        ),
    )
    return cast(
        "ToolContext", SimpleNamespace(content=SimpleNamespace(corpora=corpora), loaded=loaded)
    )


async def _described(corpora: _Corpora, bound: CollectionVersionRef | None) -> JsonValue:
    result = await DescribeCorpus().run(_context(corpora, bound), DescribeCorpusInput())
    return result.output.model_dump(mode="json")


CORPORA = _Corpora(
    {
        LETTERS: [_letter(2, {"date": "1520", "place": "Sonstwo"}), _letter(1, {"date": "1521"})],
        NOTES: [_letter(0, {})],
        OLD: [_letter(5, {"archive": "x"})],
        ELSEWHERE: [_letter(3, {"owner": "y"})],
    },
    archived=frozenset({OLD}),
    foreign=frozenset({ELSEWHERE}),
)


@pytest.mark.asyncio
async def test_the_runs_corpus_version_is_described_in_counts_and_kinds() -> None:
    described = await _described(CORPORA, LETTERS)

    assert described == {
        "corpora": [
            {
                "corpus_version": str(LETTERS),
                "documents": 2,
                "described_documents": 2,
                "segment_types": {"heading": 2, "letter": 2, "paragraph": 3},
                "metadata_keys": ["date", "place"],
            }
        ]
    }, "counts and kinds only: no text, key or title"


@pytest.mark.asyncio
async def test_a_run_without_a_corpus_gets_each_of_the_projects_corpora_but_archived_ones() -> None:
    described = await _described(CORPORA, None)

    corpora = cast("dict[str, list[dict[str, JsonValue]]]", described)["corpora"]
    assert [(c["corpus_version"], c["documents"]) for c in corpora] == [
        (str(LETTERS), 2),
        (str(NOTES), 1),
    ]


@pytest.mark.asyncio
async def test_it_reads_only_what_the_run_may_read() -> None:
    """The bound version alone where the Run binds one; else only its own project's corpora
    that are not archived. The host's right to read that project is the tool's action, which
    the MCP endpoint checks before the call."""
    bound = _Corpora(CORPORA.documents, CORPORA.archived, CORPORA.foreign)
    await _described(bound, NOTES)
    unbound = _Corpora(CORPORA.documents, CORPORA.archived, CORPORA.foreign)
    await _described(unbound, None)

    assert bound.read == [NOTES]
    assert unbound.read == [LETTERS, NOTES]
    assert DescribeCorpus.action is Action.READ_PROJECT
