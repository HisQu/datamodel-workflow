"""One bounded raw read preserves exact accepted text revisions."""

from __future__ import annotations

import pytest

from src.datamodel_workflow.generation.source_texts import current_rg_texts
from src.datamodel_workflow.text_references import document_reference


class Cursor:
    def __init__(self, rows):
        self.rows = rows
        self.bound = None

    def limit(self, bound):
        self.bound = bound
        return self

    async def to_list(self, bound):
        assert self.bound == bound
        return self.rows


class Collection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def find(self, query, projection):
        self.calls.append((query, projection))
        return Cursor(self.rows)


def _doc(identifier, text):
    from src.datamodel_workflow.content_hash import utf8_sha256

    return document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=identifier,
        revision=utf8_sha256(text),
        text=text,
    )


@pytest.mark.asyncio
async def test_only_current_eligible_revisions_are_returned_in_one_read():
    first, stale, foreign = (
        _doc("a", "Head\nPart"),
        _doc("b", "old"),
        document_reference(
            project_id="other",
            corpus_id="rg",
            document_id="c",
            revision="r",
            text="secret",
        ),
    )
    collection = Collection(
        [
            {"id": "a", "header": "Head", "subentries": ["Part"]},
            {"id": "b", "header": "new", "subentries": []},
        ]
    )
    loaded = await current_rg_texts(
        collection, (first, stale, foreign), project_id="rg", corpus_id="rg"
    )
    assert loaded == {first: "Head\nPart"}
    assert len(collection.calls) == 1
    assert collection.calls[0][0] == {"id": {"$in": ["a", "b"]}}


@pytest.mark.asyncio
async def test_duplicate_or_unrequested_raw_source_fails_closed():
    collection = Collection([{"id": "outside", "header": "x", "subentries": []}])
    with pytest.raises(ValueError, match="invalid"):
        await current_rg_texts(
            collection, (_doc("a", "x"),), project_id="rg", corpus_id="rg"
        )
