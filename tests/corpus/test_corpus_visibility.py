"""Publication version fences for existing bounded corpus writes."""

from datamodel_workflow.corpus.imports.commands import (
    ImportCapture,
    ImportPageIdentity,
    ImportPayload,
)

import asyncio
import json

import pytest
from datamodel_workflow.core.errors import InvalidRequest
from pymongo.errors import OperationFailure

from datamodel_workflow.corpus.models import CorpusScope, SourceConflict
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.imports.inputs import (
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
)
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusUnavailable
from datamodel_workflow.corpus.sources import SourceRecord

pytest_plugins = ("tests.support.mongo",)


async def _stage(imports, scope, operation, rows):
    raw = json.dumps(rows).encode()
    recipe = ImportRecipe(
        version=1, format="json", id_field="id", text_fields=("text",)
    )
    page = await imports.stage(
        scope=scope,
        owner_id="owner",
        page=ImportPageIdentity(operation_id=operation),
        capture=ImportCapture(
            source={
                "kind": "upload",
                "connection_id": "upload-1",
                "locator": "records.json",
            }
        ),
        payload=ImportPayload(
            raw=raw,
            recipe=recipe,
            parsed=parse_import_bytes(raw, recipe, ImportLimits(max_bytes=4_000_000)),
        ),
    )
    return await imports.assemble_generation(
        scope,
        "owner",
        operation_id=f"{operation}-generation",
        page_import_ids=(page["import_id"],),
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bootstrap_and_save_advance_only_their_corpus(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    assert await repo.visibility_version(scope) == 0
    assert await repo.visibility_version(other) == 0

    original = await repo.bootstrap(scope, SourceRecord("a", "seed", ("old",)))
    assert await repo.visibility_version(scope) == 1
    assert await repo.visibility_version(other) == 0
    assert await repo.bootstrap(scope, SourceRecord("a", "seed", ("old",))) == original
    assert await repo.visibility_version(scope) == 1

    edited = await repo.save(
        scope,
        "a",
        sections=("new",),
        expected_revision=original.document.revision,
        operation_id="edit-a",
        author_id="editor",
        reason="correction",
    )
    assert await repo.visibility_version(scope) == 2
    assert await repo.visibility_version(other) == 0
    assert (
        await repo.save(
            scope,
            "a",
            sections=("new",),
            expected_revision=original.document.revision,
            operation_id="edit-a",
            author_id="editor",
            reason="correction",
        )
        == edited
    )
    assert await repo.visibility_version(scope) == 2

    await repo.save(
        other,
        "a",
        sections=("other",),
        expected_revision=None,
        operation_id="other-a",
        author_id="editor",
        reason="new",
    )
    assert await repo.visibility_version(scope) == 2
    assert await repo.visibility_version(other) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_losing_save_does_not_advance_version(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    original = await repo.save(
        scope,
        "a",
        sections=("old",),
        expected_revision=None,
        operation_id="create",
        author_id="editor",
        reason="new",
    )
    await repo.save(
        scope,
        "a",
        sections=("winner",),
        expected_revision=original.document.revision,
        operation_id="winner",
        author_id="editor",
        reason="correction",
    )
    before = await repo.visibility_version(scope)
    with pytest.raises(SourceConflict):
        await repo.save(
            scope,
            "a",
            sections=("loser",),
            expected_revision=original.document.revision,
            operation_id="loser",
            author_id="editor",
            reason="correction",
        )
    assert await repo.visibility_version(scope) == before
    assert (await repo.current(scope, "a")).text == "winner"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_listing_cursor_fences_edits_and_scope(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    for identifier in ("a", "b"):
        await repo.save(
            scope,
            identifier,
            sections=(identifier,),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )
    page, cursor = await repo.list_current(scope, limit=1)
    assert [row.document.document_id for row in page] == ["a"]
    assert cursor is not None
    with pytest.raises(InvalidRequest) as failure:
        await repo.list_current(other, limit=1, after=cursor)
    assert failure.value.code == "corpus.source.cursor"

    await repo.save(
        other,
        "unrelated",
        sections=("other",),
        expected_revision=None,
        operation_id="other",
        author_id="editor",
        reason="new",
    )
    unaffected, end = await repo.list_current(scope, limit=1, after=cursor)
    assert [row.document.document_id for row in unaffected] == ["b"]
    assert end is None

    current = await repo.current(scope, "b")
    await repo.save(
        scope,
        "b",
        sections=("updated",),
        expected_revision=current.document.revision,
        operation_id="update-b",
        author_id="editor",
        reason="correction",
    )
    with pytest.raises(SourceConflict) as failure:
        await repo.list_current(scope, limit=1, after=cursor)
    assert failure.value.current is None and failure.value.candidate is None

    restarted, new_cursor = await repo.list_current(scope, limit=1)
    assert [row.document.document_id for row in restarted] == ["a"]
    assert new_cursor is not None and new_cursor != cursor
    final, end = await repo.list_current(scope, limit=1, after=new_cursor)
    assert [row.text for row in final] == ["updated"]
    assert end is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_prefix_listing_filters_before_paging_and_binds_query(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    other = CorpusScope("project", "other")
    for identifier in ("a", "ab.1", "ab.2", "abx", "ac"):
        await repo.save(
            scope,
            identifier,
            sections=(identifier,),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )
    await repo.save(
        other,
        "ab.foreign",
        sections=("other",),
        expected_revision=None,
        operation_id="foreign",
        author_id="editor",
        reason="new",
    )

    first, cursor = await repo.list_current(scope, limit=1, query_prefix="ab.")
    assert [row.document.document_id for row in first] == ["ab.1"]
    assert cursor is not None
    with pytest.raises(InvalidRequest) as failure:
        await repo.list_current(scope, limit=1, after=cursor, query_prefix="ab")
    assert failure.value.code == "corpus.source.cursor"
    with pytest.raises(InvalidRequest) as failure:
        await repo.list_current(scope, limit=1, after=cursor)
    assert failure.value.code == "corpus.source.cursor"
    second, end = await repo.list_current(
        scope, limit=1, after=cursor, query_prefix="ab."
    )
    assert [row.document.document_id for row in second] == ["ab.2"]
    assert end is None

    await repo.save(
        scope,
        "other",
        sections=("new",),
        expected_revision=None,
        operation_id="other",
        author_id="editor",
        reason="new",
    )
    with pytest.raises(SourceConflict) as failure:
        await repo.list_current(scope, limit=1, after=cursor, query_prefix="ab.")
    assert failure.value.current is None and failure.value.candidate is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_bases_pair_heads_with_visibility_version(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    version, heads = await repo.read_heads_with_version(scope, ("a",))
    assert version == 0 and heads == {}
    original = await repo.bootstrap(scope, SourceRecord("a", "seed", ("old",)))
    version, heads = await repo.read_heads_with_version(scope, ("a", "missing"))
    assert version == 1
    assert set(heads) == {"a"}
    assert heads["a"]["current_revision"] == original.document.revision

    edited = await repo.save(
        scope,
        "a",
        sections=("new",),
        expected_revision=original.document.revision,
        operation_id="edit",
        author_id="editor",
        reason="correction",
    )
    version, heads = await repo.read_heads_with_version(scope, ("a",))
    assert version == 2
    assert heads["a"]["current_revision"] == edited.document.revision


@pytest.mark.integration
@pytest.mark.asyncio
async def test_pending_repair_does_not_publish_again(disposable_mongo):
    injected_failure = RuntimeError("response lost after head commit")
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    original = await repo.save(
        scope,
        "a",
        sections=("old",),
        expected_revision=None,
        operation_id="create",
        author_id="editor",
        reason="new",
    )

    def interrupt(step):
        if step == "head":
            raise injected_failure

    with pytest.raises(RuntimeError) as failure:
        await CorpusRepository(disposable_mongo, after_step=interrupt).save(
            scope,
            "a",
            sections=("new",),
            expected_revision=original.document.revision,
            operation_id="edit",
            author_id="editor",
            reason="correction",
        )
    assert failure.value is injected_failure
    assert await repo.visibility_version(scope) == 2
    repaired = await repo.current(scope, "a")
    assert repaired.text == "new"
    assert await repo.visibility_version(scope) == 2
    replay = await repo.save(
        scope,
        "a",
        sections=("new",),
        expected_revision=original.document.revision,
        operation_id="edit",
        author_id="editor",
        reason="correction",
    )
    assert replay.document == repaired.document
    assert await repo.visibility_version(scope) == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_bounded_import_advances_once_and_replay_does_not(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    imports = ImportService(repo, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    for identifier in ("a", "b"):
        await repo.save(
            scope,
            identifier,
            sections=(identifier,),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )
    page, cursor = await repo.list_current(scope, limit=1)
    assert len(page) == 1 and cursor is not None
    before = await repo.visibility_version(scope)
    preview = await _stage(imports, scope, "first", [{"id": "c", "text": "imported"}])
    assert await repo.visibility_version(scope) == before
    activated = await imports.activate(
        scope, "owner", preview["import_id"], preview["preview_sha256"]
    )
    assert activated["state"] == "activated"
    assert await repo.visibility_version(scope) == before + 1
    with pytest.raises(SourceConflict) as failure:
        await repo.list_current(scope, limit=1, after=cursor)
    assert failure.value.current is None and failure.value.candidate is None
    await imports.activate(
        scope, "owner", preview["import_id"], preview["preview_sha256"]
    )
    assert await repo.visibility_version(scope) == before + 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unrelated_edit_after_import_review_blocks_activation(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    imports = ImportService(repo, ImportLimits())
    await imports.ensure_indexes()
    scope = CorpusScope("project", "corpus")
    preview = await _stage(imports, scope, "first", [{"id": "a", "text": "A"}])
    await repo.save(
        scope,
        "unrelated",
        sections=("local",),
        expected_revision=None,
        operation_id="local",
        author_id="editor",
        reason="new",
    )
    before = await repo.visibility_version(scope)
    with pytest.raises(SourceConflict) as failure:
        await imports.activate(
            scope, "owner", preview["import_id"], preview["preview_sha256"]
        )
    assert failure.value.current is None and failure.value.candidate is None
    assert await repo.visibility_version(scope) == before
    assert await repo.current(scope, "a") is None
    assert await imports.receipts.find_one({"_id": preview["import_id"]}) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_parallel_independent_saves_both_publish(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")

    async def create(identifier):
        return await repo.save(
            scope,
            identifier,
            sections=(identifier,),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )

    results = await asyncio.gather(*(create(f"d{index:02d}") for index in range(12)))
    assert len(results) == 12
    assert await repo.visibility_version(scope) == 12
    assert (
        len(await repo.current_many(scope, [f"d{index:02d}" for index in range(12)]))
        == 12
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_publication_requires_transaction_capable_mongo(
    disposable_mongo, monkeypatch
):
    injected_failure = CorpusUnavailable(
        "corpus publication requires a MongoDB 5+ replica set"
    )
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")

    async def standalone():
        raise injected_failure

    monkeypatch.setattr(repo.visibility, "require_transactions", standalone)
    with pytest.raises(CorpusUnavailable) as failure:
        await repo.save(
            scope,
            "a",
            sections=("text",),
            expected_revision=None,
            operation_id="create",
            author_id="editor",
            reason="new",
        )
    assert failure.value is injected_failure
    assert await repo.visibility_version(scope) == 0
    with pytest.raises(CorpusUnavailable) as failure:
        await repo.current(scope, "a")
    assert failure.value is injected_failure
    assert (
        await repo.heads.count_documents(
            {"project_id": "project", "corpus_id": "corpus"}
        )
        == 0
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_visibility_write_failure_rolls_back_manual_head(
    disposable_mongo, monkeypatch
):
    injected_failure = RuntimeError("visibility write failed")
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")

    async def fail_visibility(*args, **kwargs):
        raise injected_failure

    monkeypatch.setattr(repo.visibility, "advance", fail_visibility)
    with pytest.raises(RuntimeError) as failure:
        await repo.save(
            scope,
            "a",
            sections=("text",),
            expected_revision=None,
            operation_id="create",
            author_id="editor",
            reason="new",
        )
    assert failure.value is injected_failure
    assert await repo.visibility_version(scope) == 0
    assert (
        await repo.heads.count_documents(
            {"project_id": "project", "corpus_id": "corpus"}
        )
        == 0
    )
    assert await repo.current(scope, "a") is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_listing_cursor_roundtrips_maximum_unicode_ids(disposable_mongo):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("界" * 200, "域" * 200)
    other = CorpusScope("界" * 199 + "異", "域" * 200)
    for identifier in ("界" * 200, "龟" * 200):
        await repo.save(
            scope,
            identifier,
            sections=("text",),
            expected_revision=None,
            operation_id=identifier,
            author_id="editor",
            reason="new",
        )
    page, cursor = await repo.list_current(scope, limit=1)
    assert page[0].document.document_id == "界" * 200
    assert cursor is not None
    assert len(cursor) <= 2048
    with pytest.raises(InvalidRequest) as failure:
        await repo.list_current(other, limit=1, after=cursor)
    assert failure.value.code == "corpus.source.cursor"
    next_page, end = await repo.list_current(scope, limit=1, after=cursor)
    assert next_page[0].document.document_id == "龟" * 200
    assert end is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unknown_commit_reply_retries_commit_without_second_bump(
    disposable_mongo, monkeypatch
):
    repo = CorpusRepository(disposable_mongo)
    scope = CorpusScope("project", "corpus")
    async with disposable_mongo.client.start_session() as probe:
        session_class = type(probe)
    actual_commit = session_class.commit_transaction
    injected = False

    async def commit_then_lose_reply(session):
        nonlocal injected
        result = await actual_commit(session)
        if not injected:
            injected = True
            raise OperationFailure(
                "simulated unknown commit result",
                91,
                {"errorLabels": ["UnknownTransactionCommitResult"]},
            )
        return result

    monkeypatch.setattr(session_class, "commit_transaction", commit_then_lose_reply)
    created = await repo.save(
        scope,
        "a",
        sections=("text",),
        expected_revision=None,
        operation_id="create",
        author_id="editor",
        reason="new",
    )
    assert injected
    assert created.text == "text"
    assert await repo.visibility_version(scope) == 1
    assert len(await repo.history(scope, "a")) == 1
    replay = await repo.save(
        scope,
        "a",
        sections=("text",),
        expected_revision=None,
        operation_id="create",
        author_id="editor",
        reason="new",
    )
    assert replay.document == created.document
    assert await repo.visibility_version(scope) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_unsettled_pending_head_reports_retryable_unavailable(
    disposable_mongo, monkeypatch
):
    injected_failure = RuntimeError("pause pending repair")
    scope = CorpusScope("project", "corpus")

    def interrupt(step):
        if step == "head":
            raise injected_failure

    with pytest.raises(RuntimeError) as failure:
        await CorpusRepository(disposable_mongo, after_step=interrupt).save(
            scope,
            "a",
            sections=("text",),
            expected_revision=None,
            operation_id="create",
            author_id="editor",
            reason="new",
        )
    assert failure.value is injected_failure
    repo = CorpusRepository(disposable_mongo)
    before = await repo.heads.find_one(
        {"project_id": "project", "corpus_id": "corpus", "document_id": "a"}
    )
    repairs = []

    async def still_pending(head):
        repairs.append(head)
        return None

    monkeypatch.setattr(repo, "_flush_pending", still_pending)
    with pytest.raises(CorpusUnavailable):
        await repo.list_current(scope)
    assert repairs and all(head == before for head in repairs)
    assert await repo.heads.find_one({"_id": before["_id"]}) == before
