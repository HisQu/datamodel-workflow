"""Standalone-Mongo corpus journal and exact reference acceptance tests."""

from __future__ import annotations

import asyncio

import pytest

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.revision_encoding import history_cursor
from datamodel_workflow.corpus.sources import SourceRecord

pytest_plugins = ("tests.support.mongo",)


def test_validation_rejects_oversized_or_invalid_exact_text():
    from datamodel_workflow.corpus.revision_encoding import validate_source_sections

    assert validate_source_sections(("A\r\n", "ä"), 2, 5) == ("A\r\n", "ä")
    for parts, code in (
        ((), "corpus.source.section_limit"),
        (("",), "corpus.source.text_limit"),
        (("abc", "def"), "corpus.source.text_limit"),
        (("\ud800",), "corpus.source.text_encoding"),
    ):
        with pytest.raises(InvalidRequest) as failure:
            validate_source_sections(parts, 2, 5)
        assert failure.value.code == code


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bootstrap_edit_history_exact_text_and_scope(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    original_text = "Petcr\r\nä\nSecond"
    record = SourceRecord("doc", utf8_sha256(original_text), ("Petcr\r\nä", "Second"))
    baseline = await repo.bootstrap(scope, record)
    assert baseline.document.revision == record.revision
    assert baseline.document.text_sha256 == record.revision
    assert baseline.text == original_text
    edited = await repo.save(
        scope,
        "doc",
        sections=("Peter\r\nä", "Second"),
        expected_revision=record.revision,
        operation_id="op1",
        author_id="editor",
        reason="OCR correction",
    )
    assert edited.parent == baseline.document
    assert edited.text == "Peter\r\nä\nSecond"
    assert (await repo.source_view(scope, "doc"))[2] == baseline.document
    assert (await repo.current(scope, "doc")).document == edited.document
    assert (
        await repo.read_revision(scope, "doc", record.revision)
    ).text == original_text
    assert await repo.current(other, "doc") is None
    assert await repo.read_revision(other, "doc", edited.document.revision) is None
    assert await repo.is_activated(scope, "doc", edited.document.revision)
    assert not await repo.is_activated(other, "doc", edited.document.revision)
    summaries = await repo.history(scope, "doc", limit=1)
    assert summaries[0].document == edited.document
    assert not hasattr(summaries[0], "sections")
    older = await repo.history(scope, "doc", before=history_cursor(summaries[0]))
    assert [row.document for row in older] == [baseline.document]
    assert await repo.bootstrap(scope, record) == edited


@pytest.mark.integration
@pytest.mark.asyncio
async def test_crash_recovery_and_lost_response_replay(disposable_mongo):
    injected_failure = RuntimeError("simulated lost response")
    scope = CorpusScope("p", "c")
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    baseline = await repo.bootstrap(scope, SourceRecord("d", "base", ("old",)))
    for index, crash in enumerate(("candidate", "head", "activated", "cleared")):
        operation = f"op-{index}"
        text = f"new-{index}"
        expected = (await repo.current(scope, "d")).document.revision

        def stop(step, at=crash):
            if step == at:
                raise injected_failure

        failing = CorpusRepository(disposable_mongo, after_step=stop)
        with pytest.raises(RuntimeError) as failure:
            await failing.save(
                scope,
                "d",
                sections=(text,),
                expected_revision=expected,
                operation_id=operation,
                author_id="a",
                reason="fix",
            )
        assert failure.value is injected_failure
        replay = await repo.save(
            scope,
            "d",
            sections=(text,),
            expected_revision=expected,
            operation_id=operation,
            author_id="a",
            reason="fix",
        )
        assert replay.text == text
        assert (await repo.current(scope, "d")).document == replay.document
        assert await repo.is_activated(scope, "d", replay.document.revision)
    first_replay = await repo.save(
        scope,
        "d",
        sections=("new-0",),
        expected_revision=baseline.document.revision,
        operation_id="op-0",
        author_id="a",
        reason="fix",
    )
    assert first_replay.parent == baseline.document
    with pytest.raises(InvalidRequest) as failure:
        await repo.save(
            scope,
            "d",
            sections=("different",),
            expected_revision=baseline.document.revision,
            operation_id="op-0",
            author_id="a",
            reason="fix",
        )
    assert failure.value.code == "corpus.source.operation_reuse"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_competing_edits_preserve_loser_and_bounded_many(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("p", "c")
    original = await repo.bootstrap(scope, SourceRecord("same", "v0", ("a", "b")))

    async def edit(operation, text):
        return await repo.save(
            scope,
            "same",
            sections=(text, "b"),
            expected_revision="v0",
            operation_id=operation,
            author_id=operation,
            reason="edit",
        )

    results = await asyncio.gather(
        edit("a", "A"), edit("b", "B"), return_exceptions=True
    )
    winner = next(value for value in results if not isinstance(value, Exception))
    conflict = next(value for value in results if isinstance(value, SourceConflict))
    assert conflict.current == winner.document
    loser = await repo.read_revision(scope, "same", conflict.candidate.revision)
    assert loser is not None and loser.parent == original.document
    assert not await repo.is_activated(scope, "same", loser.document.revision)
    assert [row.document for row in await repo.history(scope, "same")] == [
        winner.document,
        original.document,
    ]
    second = await repo.bootstrap(scope, SourceRecord("other", "v1", ("text",)))
    many = await repo.current_many(scope, ["missing", "other", "same"])
    assert list(many) == ["other", "same"]
    assert many == {"other": second, "same": winner}
    with pytest.raises(InvalidRequest) as failure:
        await repo.save(
            scope,
            "same",
            sections=winner.sections,
            expected_revision=winner.document.revision,
            operation_id="same",
            author_id="a",
            reason="unchanged",
        )
    assert failure.value.code == "corpus.source.unchanged"
    with pytest.raises(InvalidRequest) as failure:
        await repo.current_many(scope, ["same", "same"])
    assert failure.value.code == "corpus.source.duplicate_ids"
    with pytest.raises(InvalidRequest) as failure:
        await repo.current_many(scope, ["same"] * 10_001)
    assert failure.value.code == "corpus.source.batch_limit"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_replay_after_other_writer_finishes_pending_and_advances(
    disposable_mongo,
):
    injected_failure = RuntimeError("lost response")
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("p", "c")
    await repo.bootstrap(scope, SourceRecord("d", "base", ("old",)))

    def fail_after_head(step):
        if step == "head":
            raise injected_failure

    with pytest.raises(RuntimeError) as failure:
        await CorpusRepository(disposable_mongo, after_step=fail_after_head).save(
            scope,
            "d",
            sections=("first",),
            expected_revision="base",
            operation_id="first",
            author_id="a",
            reason="fix",
        )
    assert failure.value is injected_failure
    first = await repo.current(scope, "d")  # Recover the pending receipt.
    later = await repo.save(
        scope,
        "d",
        sections=("later",),
        expected_revision=first.document.revision,
        operation_id="later",
        author_id="b",
        reason="fix",
    )
    replay = await repo.save(
        scope,
        "d",
        sections=("first",),
        expected_revision="base",
        operation_id="first",
        author_id="a",
        reason="fix",
    )
    assert replay.document == first.document
    assert (await repo.current(scope, "d")).document == later.document
    assert await repo.read_operation_revision(scope, "d", "first") == first
    assert await repo.read_operation_revision(scope, "d", "missing") is None
    assert await repo.read_operation_revision(scope, "other", "first") is None
    assert (
        await repo.read_operation_revision(CorpusScope("other", "c"), "d", "first")
        is None
    )

    def fail_after_candidate(step):
        if step == "candidate":
            raise injected_failure

    with pytest.raises(RuntimeError):
        await CorpusRepository(disposable_mongo, after_step=fail_after_candidate).save(
            scope,
            "d",
            sections=("uncommitted",),
            expected_revision=later.document.revision,
            operation_id="staged",
            author_id="a",
            reason="fix",
        )
    assert await repo.read_operation_revision(scope, "d", "staged") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_corrupted_stored_text_fails_exact_reference_check(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    await repo.ensure_indexes()
    scope = CorpusScope("p", "c")
    original = await repo.bootstrap(scope, SourceRecord("d", "base", ("exact",)))
    await repo.revisions.update_one(
        {"document.revision": original.document.revision},
        {"$set": {"sections": ["changed"]}},
    )
    with pytest.raises(IntegrityViolation) as corrupted:
        await repo.current(scope, "d")
    assert corrupted.value.code == "integrity_violation"
