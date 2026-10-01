"""One bounded raw read preserves exact accepted text revisions."""

from __future__ import annotations

import pytest
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.corpus.sources import (
    SourceRecord,
    accepted_current_texts,
    load_current_documents,
)
from datamodel_workflow.runtime.corpus.sources import RgCorpusSource
from datamodel_workflow.core.text_references import document_reference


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
    from datamodel_workflow.core.content_hash import utf8_sha256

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
    loaded = await accepted_current_texts(
        RgCorpusSource(collection),
        (first, stale, foreign),
        project_id="rg",
        corpus_id="rg",
    )
    assert loaded == {first: "Head\nPart"}
    assert len(collection.calls) == 1
    assert collection.calls[0][0] == {"id": {"$in": ["a", "b"]}}


@pytest.mark.asyncio
async def test_duplicate_or_unrequested_raw_source_fails_closed():
    collection = Collection([{"id": "outside", "header": "x", "subentries": []}])
    with pytest.raises(IntegrityViolation) as failure:
        await accepted_current_texts(
            RgCorpusSource(collection),
            (_doc("a", "x"),),
            project_id="rg",
            corpus_id="rg",
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_rg_batch_rejects_duplicate_and_null_fields():
    duplicate = Collection(
        [
            {"id": "a", "header": "x", "subentries": []},
            {"id": "a", "header": "x", "subentries": []},
        ]
    )
    with pytest.raises(IntegrityViolation) as failure:
        await load_current_documents(
            RgCorpusSource(duplicate),
            ["a"],
            project_id="rg",
            corpus_id="rg",
            max_characters=1000,
        )
    assert failure.value.code == "integrity_violation"
    malformed = Collection([{"id": "a", "header": None, "subentries": None}])
    with pytest.raises(IntegrityViolation) as failure:
        await load_current_documents(
            RgCorpusSource(malformed),
            ["a"],
            project_id="rg",
            corpus_id="rg",
            max_characters=1000,
        )
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_non_rg_record_uses_supplied_revision_and_exact_unicode_sections():
    class AnnualReports:
        async def read_current_many(self, identifiers):
            assert identifiers == ["annual/2024:β"]
            return {
                "annual/2024:β": SourceRecord(
                    "annual/2024:β",
                    "upstream-release-7",
                    ("Head\r\n🧾", "e\u0301 value"),
                )
            }

    source = AnnualReports()
    loaded = await load_current_documents(
        source,
        ["annual/2024:β"],
        project_id="finance",
        corpus_id="reports",
        max_characters=1000,
    )
    reference, parts = loaded["annual/2024:β"]
    assert reference.revision == "upstream-release-7"
    assert reference.text_sha256 == _hash("Head\r\n🧾\ne\u0301 value")
    assert parts == ("Head\r\n🧾", "e\u0301 value")
    assert await accepted_current_texts(
        source,
        (reference,),
        project_id="finance",
        corpus_id="reports",
    ) == {reference: "Head\r\n🧾\ne\u0301 value"}
    old = reference.model_copy(update={"revision": "upstream-release-6"})
    assert (
        await accepted_current_texts(
            source,
            (old,),
            project_id="finance",
            corpus_id="reports",
        )
        == {}
    )


@pytest.mark.asyncio
async def test_source_ids_and_revisions_are_not_silently_trimmed():
    class InvalidSource:
        async def read_current_many(self, identifiers):
            return {
                identifiers[0]: SourceRecord(identifiers[0], " version ", ("text",))
            }

    with pytest.raises(IntegrityViolation) as failure:
        await load_current_documents(
            InvalidSource(),
            ["annual/1"],
            project_id="finance",
            corpus_id="reports",
            max_characters=100,
        )
    assert failure.value.code == "integrity_violation"
    with pytest.raises(InvalidRequest) as failure:
        await load_current_documents(
            InvalidSource(),
            [" annual/1"],
            project_id="finance",
            corpus_id="reports",
            max_characters=100,
        )
    assert failure.value.code == "corpus.source.invalid_id"


def _hash(text):
    from datamodel_workflow.core.content_hash import utf8_sha256

    return utf8_sha256(text)
