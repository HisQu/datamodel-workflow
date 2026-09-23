from __future__ import annotations

import pytest

from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.models import (
    ArtifactRevision, Attempt, Draft, ThreadCreate, ThreadScope, transition_status,
)
from src.datamodel_workflow.threads.repository import ThreadConflict

pytest_plugins = ("tests.wp5_fixtures",)


def test_terminal_transitions_and_late_completion():
    assert transition_status("running", "cancelled") == "cancelled"
    with pytest.raises(ValueError):
        transition_status("cancelled", "needs_review")
    with pytest.raises(ValueError):
        transition_status("accepted", "running")


def test_project_boundary_and_exact_document_identity():
    document = document_reference(
        project_id="rg", corpus_id="rg", document_id="10100014",
        revision="v1", text="first text",
    )
    with pytest.raises(ValueError):
        ThreadCreate(thread_id="t", project_id="other", owner_id="alice",
                     task="annotation", branch="main", documents=(document,),
                     initial_message="Annotate")


def sample_refs():
    first = document_reference(project_id="rg", corpus_id="rg", document_id="1",
                               revision="v1", text="one")
    second = document_reference(project_id="rg", corpus_id="rg", document_id="2",
                                revision="v1", text="two")
    scope = ThreadScope(project_id="rg", owner_id="alice")
    snapshot = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
    return first, second, scope, snapshot


async def create_reviewable(repository, *, thread_id="t1", docs=None,
                            attempt_metadata=None):
    first, second, scope, snapshot = sample_refs()
    docs = docs or (first,)
    await repository.create(ThreadCreate(
        thread_id=thread_id, project_id="rg", owner_id="alice",
        task="annotation", branch="main", documents=docs,
        initial_message="Please annotate the source",
    ))
    thread = await repository.get(thread_id, scope)
    attempt = Attempt(
        attempt_id=f"{thread_id}:attempt", intent_item_ids=(f"{thread_id}:initial",),
        documents=docs, snapshot=snapshot,
        prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
        cqs=(ArtifactRevision(artifact_id="cq", revision="v1"),),
        shapes=(ArtifactRevision(artifact_id="shape", revision="v1"),),
        connection_id="mock", model_id="mock",
        **(attempt_metadata or {}),
    )
    await repository.add_attempt(thread_id, scope, attempt, thread["revision"])
    thread = await repository.get(thread_id, scope)
    await repository.transition(thread_id, scope, "running", thread["revision"])
    thread = await repository.get(thread_id, scope)
    draft = Draft(attempt_id=attempt.attempt_id, revision=1,
                  content={"labels": ["Person"]}, annotation_links=("annotation-a",),
                  ontology_links=("ontology-a",))
    draft_item = await repository.add_draft(thread_id, scope, draft, thread["revision"],
                                            item_id=f"{thread_id}:draft:1")
    thread = await repository.get(thread_id, scope)
    await repository.transition(thread_id, scope, "needs_review", thread["revision"])
    return scope, docs[0], draft_item


@pytest.mark.integration
@pytest.mark.asyncio
async def test_many_to_many_scope_and_legacy_selection(disposable_wp5_db):
    from src.datamodel_workflow.threads.repository import ThreadRepository
    from src.datamodel_workflow.threads.acceptance import AcceptanceService
    from src.datamodel_workflow.threads.models import AcceptedScope

    repository = ThreadRepository(disposable_wp5_db)
    await repository.ensure_indexes()
    first, second, scope, _ = sample_refs()
    for invalid_limit in (0, 201):
        with pytest.raises(ValueError, match="listing limit"):
            await repository.list_for(scope, corpus_id="rg", limit=invalid_limit)
    await create_reviewable(repository, thread_id="t1", docs=(first, second))
    await create_reviewable(repository, thread_id="t2", docs=(first,))
    assert await AcceptanceService(disposable_wp5_db).accepted_only(AcceptedScope(
        project_id="rg", branch="main", task="annotation",
        snapshot_sha256="b" * 64, document=first,
    )) is None
    assert len(await repository.items_for("t1", scope)) == 5
    with pytest.raises(LookupError):
        await repository.get("t1", ThreadScope(project_id="rg", owner_id="bob"))
    with pytest.raises(LookupError):
        await repository.get("t1", ThreadScope(project_id="other", owner_id="alice"))
    with pytest.raises(ThreadConflict) as error:
        await repository.select_legacy_draft(scope, first,
                                             task="annotation", branch="main")
    assert set(error.value.current["matching_threads"]) == {"t1", "t2"}
    selected = await repository.select_legacy_draft(
        scope, second, task="annotation", branch="main")
    assert selected["_id"] == "t1"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_item_replay_and_draft_revision_guards(disposable_wp5_db):
    from src.datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_wp5_db)
    scope, first, _ = await create_reviewable(repository)
    thread = await repository.get("t1", scope)
    with pytest.raises(ValueError):
        await repository.add_draft("t1", scope,
            Draft(attempt_id="t1:attempt", revision=3, content={}), thread["revision"])
    with pytest.raises(ValueError):
        await repository.add_attempt("t1", scope,
            Attempt(attempt_id="bad", intent_item_ids=("missing",), documents=(first,),
                    snapshot=DatamodelSnapshotRef(commit_sha="a" * 40,
                                                  closure_sha256="b" * 64),
                    prompt=ArtifactRevision(artifact_id="p", revision="v1"),
                    connection_id="mock", model_id="mock"), thread["revision"])
    await repository.transition("t1", scope, "cancelled", thread["revision"],
                                reason="reviewer cancelled")
    thread = await repository.get("t1", scope)
    with pytest.raises(ThreadConflict):
        await repository.add_message("t1", scope, "too late", thread["revision"])


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_retries_pending_initial_item_after_crash(
    disposable_wp5_db, monkeypatch,
):
    from src.datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_wp5_db)
    first, _, scope, _ = sample_refs()
    request = ThreadCreate(thread_id="create-retry", project_id="rg", owner_id="alice",
                           task="annotation", branch="main", documents=(first,),
                           initial_message="Annotate this")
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
        await repository.create(request.model_copy(update={"initial_message": "Different"}))

    thread = await repository.get("create-retry", scope)
    monkeypatch.setattr(repository, "recover_item", crash)
    with pytest.raises(RuntimeError):
        await repository.add_message("create-retry", scope, "Later message",
                                     thread["revision"], item_id="later")
    monkeypatch.setattr(repository, "recover_item", original)
    await repository.create(request)
    assert [item["item_id"] for item in await repository.items_for("create-retry", scope)] == [
        "create-retry:initial", "later",
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repeated_item_id_never_mutates_thread_and_other_thread_can_use_it(
    disposable_wp5_db,
):
    from src.datamodel_workflow.threads.repository import ThreadRepository

    repository = ThreadRepository(disposable_wp5_db)
    await repository.ensure_indexes()
    first, _, scope, snapshot = sample_refs()
    for thread_id in ("first", "second"):
        await repository.create(ThreadCreate(
            thread_id=thread_id, project_id="rg", owner_id="alice",
            task="annotation", branch="main", documents=(first,),
            initial_message="Annotate",
        ))
        thread = await repository.get(thread_id, scope)
        await repository.add_attempt(thread_id, scope, Attempt(
            attempt_id="shared-attempt", intent_item_ids=(f"{thread_id}:initial",),
            documents=(first,), snapshot=snapshot,
            prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
            connection_id="mock", model_id="mock",
        ), thread["revision"])
    before = await repository.get("first", scope)
    with pytest.raises(ThreadConflict, match="item ID already exists"):
        await repository.add_attempt("first", scope, Attempt(
            attempt_id="shared-attempt", intent_item_ids=("first:initial",),
            documents=(first,), snapshot=snapshot,
            prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
            connection_id="mock", model_id="mock",
        ), before["revision"])
    after = await repository.get("first", scope)
    assert after["revision"] == before["revision"]
    assert after["current_attempt_id"] == before["current_attempt_id"]
    assert after["pending_item"] is None
