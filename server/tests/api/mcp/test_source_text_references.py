"""Spec: threads.md T-3a, "A document key is a key" (users' Runs, 30 Nov: files named with "@"
answered `resource_not_found` to `read_source_text`). An exact version or segment reference is
read as one; any other text, a file name with "@" in it included, is a document key, looked up
in the Run's corpus, or in the project's where the Run binds none. Pure, over in-memory fakes."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.api.mcp.tools.corpus import _resolve, exact_reference
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext

BLOB = "a" * 40


def test_an_exact_version_or_segment_reference_is_read_as_one() -> None:
    document = f"{ItemId.generate()}@{BLOB}"

    assert exact_reference(document) == VersionRef.parse(document)
    found = exact_reference(f"{document}#page.1")
    assert isinstance(found, SegmentRef)
    assert found.document == VersionRef.parse(document)


def test_a_file_name_with_an_at_sign_is_a_document_key() -> None:
    for key in ("brief@1520.txt", "urkunde@kloster.xml", "@notes.md", "a@b@c.txt"):
        assert exact_reference(key) is None


@dataclass(frozen=True)
class _Document:
    reference: VersionRef


@dataclass(frozen=True)
class _Corpus:
    collection_id: str
    archived_at: object = None


@dataclass
class _Corpora:
    """The corpus service as `read_source_text` uses it, in memory: keys by corpus."""

    keys: dict[str, dict[str, _Document]]
    archived: frozenset[str] = frozenset()

    async def list_corpora(self, _project_id: object) -> list[_Corpus]:
        return [
            _Corpus(corpus, "then" if corpus in self.archived else None) for corpus in self.keys
        ]

    async def latest_version(self, corpus: str) -> str:
        return corpus

    async def find_document_by_key(self, version: str, key: str) -> _Document | None:
        return self.keys[version].get(key)


def _context(corpora: _Corpora) -> ToolContext:
    loaded = SimpleNamespace(
        thread=SimpleNamespace(project_id="project"),
        view=SimpleNamespace(bindings=SimpleNamespace(corpus_version=None)),
    )
    return cast(
        "ToolContext", SimpleNamespace(content=SimpleNamespace(corpora=corpora), loaded=loaded)
    )


@pytest.mark.asyncio
async def test_a_run_without_a_corpus_reads_a_key_from_the_projects_corpora() -> None:
    """T-3a, Sol r1 P2-5: an authoring Run binds no corpus, yet its person may open the file
    in Documents; the agent reads it by its name too, unless two corpora hold that name."""
    letter = _Document(VersionRef.parse(f"{ItemId.generate()}@{BLOB}"))
    other = _Document(VersionRef.parse(f"{ItemId.generate()}@{'b' * 40}"))

    found, segment = await _resolve(
        _context(_Corpora({"letters": {"brief@1520.txt": letter}, "notes": {}})), "brief@1520.txt"
    )
    assert found is cast("object", letter)
    assert segment is None

    with pytest.raises(DmwError) as missing:
        await _resolve(_context(_Corpora({"letters": {}})), "brief@1520.txt")
    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND

    both = _Corpora({"letters": {"brief.txt": letter}, "copies": {"brief.txt": other}})
    with pytest.raises(DmwError) as ambiguous:
        await _resolve(_context(both), "brief.txt")
    assert ambiguous.value.details["references"] == [str(letter.reference), str(other.reference)]

    archived = _Corpora(both.keys, archived=frozenset({"copies"}))
    assert (await _resolve(_context(archived), "brief.txt"))[0] is cast("object", letter)
