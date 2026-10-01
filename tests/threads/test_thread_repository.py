from __future__ import annotations
from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.threads.discovery import HistoryPage, HistoryFilters

import pytest

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.models import (
    ArtifactRevision,
    Attempt,
    Draft,
    ThreadCreate,
    transition_status,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.repository import ThreadConflict
from tests.support.threads import create_reviewable, sample_refs

pytest_plugins = ("tests.support.mongo",)


def test_terminal_transitions_and_late_completion():
    assert transition_status("running", "cancelled") == "cancelled"
    with pytest.raises(InvalidRequest) as error:
        transition_status("cancelled", "needs_review")
    assert error.value.code == "thread.transition.invalid"
    with pytest.raises(InvalidRequest) as error:
        transition_status("accepted", "running")
    assert error.value.code == "thread.transition.invalid"


def test_project_boundary_and_exact_document_identity():
    document = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="10100014",
        revision="v1",
        text="first text",
    )
    with pytest.raises(ValueError):
        ThreadCreate(
            thread_id="t",
            project_id="other",
            owner_id="alice",
            task="annotation",
            branch="main",
            documents=(document,),
            initial_message="Annotate",
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_many_to_many_owner_scope_and_explicit_document_selection(
    disposable_mongo,
):
    from datamodel_workflow.threads.acceptance import AcceptanceService
    from datamodel_workflow.core.scopes import AcceptedScope
    from datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_mongo)
    await repository.ensure_indexes()
    first, second, scope, _ = sample_refs()
    for invalid_limit in (0, 201):
        with pytest.raises(InvalidRequest) as rejection:
            await repository.list_for(
                scope, corpus_id="rg", page=HistoryPage(limit=invalid_limit)
            )
        assert rejection.value.code == "thread.history.page_limit"
    await create_reviewable(repository, thread_id="t1", docs=(first, second))
    await create_reviewable(repository, thread_id="t2", docs=(first,))
    assert (
        await AcceptanceService(
            disposable_mongo, bounded_executor=run_bounded
        ).accepted_only(
            AcceptedScope(
                project_id="rg",
                branch="main",
                task="annotation",
                snapshot_sha256="b" * 64,
                document=first,
            )
        )
        is None
    )
    assert [item.type for item in await repository.items_for("t1", scope)] == [
        "user_message",
        "attempt",
        "status",
        "draft",
    ]
    with pytest.raises(ResourceNotFound):
        await repository.get("t1", ThreadScope(project_id="rg", owner_id="bob"))
    with pytest.raises(ResourceNotFound):
        await repository.get("t1", ThreadScope(project_id="other", owner_id="alice"))
    assert {
        thread.thread_id
        for thread in await repository.list_for(
            scope,
            corpus_id="rg",
            filters=HistoryFilters(
                branch="main", task="annotation", document_id=first.document_id
            ),
        )
    } == {"t1", "t2"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_item_replay_and_draft_revision_guards(disposable_mongo):
    from datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_mongo)
    scope, first, _ = await create_reviewable(repository)
    thread = await repository.get("t1", scope)
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.add_draft(
            "t1",
            scope,
            Draft(attempt_id="t1:attempt", revision=3, content={}),
            thread.revision,
        )
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(InvalidRequest) as rejection:
        await repository.add_attempt(
            "t1",
            scope,
            Attempt(
                attempt_id="bad",
                intent_item_ids=("missing",),
                documents=(first,),
                snapshot=DatamodelSnapshotRef(
                    commit_sha="a" * 40, closure_sha256="b" * 64
                ),
                prompt=ArtifactRevision(artifact_id="p", revision="v1"),
                connection_id="mock",
                model_id="mock",
            ),
            thread.revision,
        )
    assert rejection.value.code == "thread.intent.message_invalid"
    await repository.transition(
        "t1", scope, "cancelled", thread.revision, reason="reviewer cancelled"
    )
    thread = await repository.get("t1", scope)
    with pytest.raises(ThreadConflict):
        await repository.add_message("t1", scope, "too late", thread.revision)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_retries_pending_initial_item_after_crash(
    disposable_mongo,
    monkeypatch,
):
    from datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_mongo)
    first, _, scope, _ = sample_refs()
    request = ThreadCreate(
        thread_id="create-retry",
        project_id="rg",
        owner_id="alice",
        task="annotation",
        branch="main",
        documents=(first,),
        initial_message="Annotate this",
    )
    original = repository.recover_item

    async def crash(*args, **kwargs):
        raise RuntimeError("crash after thread insert")

    monkeypatch.setattr(repository, "recover_item", crash)
    with pytest.raises(RuntimeError):
        await repository.create(request)
    monkeypatch.setattr(repository, "recover_item", original)
    await repository.create(request)
    assert len(await repository.items_for("create-retry", scope)) == 1
    with pytest.raises(ThreadConflict):
        await repository.create(
            request.model_copy(update={"initial_message": "Different"})
        )

    thread = await repository.get("create-retry", scope)
    monkeypatch.setattr(repository, "recover_item", crash)
    with pytest.raises(RuntimeError):
        await repository.add_message(
            "create-retry", scope, "Later message", thread.revision, item_id="later"
        )
    monkeypatch.setattr(repository, "recover_item", original)
    await repository.create(request)
    assert [
        item.item_id for item in await repository.items_for("create-retry", scope)
    ] == [
        "create-retry:initial",
        "later",
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repeated_item_id_never_mutates_thread_and_other_thread_can_use_it(
    disposable_mongo,
):
    from datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_mongo)
    await repository.ensure_indexes()
    first, _, scope, snapshot = sample_refs()
    for thread_id in ("first", "second"):
        await repository.create(
            ThreadCreate(
                thread_id=thread_id,
                project_id="rg",
                owner_id="alice",
                task="annotation",
                branch="main",
                documents=(first,),
                initial_message="Annotate",
            )
        )
        thread = await repository.get(thread_id, scope)
        await repository.add_attempt(
            thread_id,
            scope,
            Attempt(
                attempt_id="shared-attempt",
                intent_item_ids=(f"{thread_id}:initial",),
                documents=(first,),
                snapshot=snapshot,
                prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
                connection_id="mock",
                model_id="mock",
            ),
            thread.revision,
        )
    before = await repository.get("first", scope)
    with pytest.raises(ThreadConflict):
        await repository.add_attempt(
            "first",
            scope,
            Attempt(
                attempt_id="shared-attempt",
                intent_item_ids=("first:initial",),
                documents=(first,),
                snapshot=snapshot,
                prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
                connection_id="mock",
                model_id="mock",
            ),
            before.revision,
        )
    after = await repository.get("first", scope)
    assert after.revision == before.revision
    assert after.current_attempt_id == before.current_attempt_id
    assert after.pending_item is None
