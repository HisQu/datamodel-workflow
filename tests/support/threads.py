"""Small audited thread and acceptance builders shared by workflow tests."""

from __future__ import annotations

from datamodel_workflow.projects.context import DatamodelSnapshotRef
from datamodel_workflow.text_references import DocumentRef, document_reference
from datamodel_workflow.threads.models import (
    AcceptCommand,
    AcceptedScope,
    ArtifactRevision,
    Attempt,
    Draft,
    ThreadCreate,
    ThreadScope,
)
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.queue import ThreadQueue
from datamodel_workflow.threads.config import WorkerPolicy


def sample_refs():
    first = document_reference(project_id="rg", corpus_id="rg", document_id="1",
                               revision="v1", text="one")
    second = document_reference(project_id="rg", corpus_id="rg", document_id="2",
                                revision="v1", text="two")
    scope = ThreadScope(project_id="rg", owner_id="alice")
    snapshot = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
    return first, second, scope, snapshot


async def create_reviewable(
    repository: ThreadRepository, *, thread_id: str = "t1",
    docs: tuple[DocumentRef, ...] | None = None,
    attempt_metadata: dict[str, object] | None = None,
):
    first, _second, scope, snapshot = sample_refs()
    documents = docs or (first,)
    await repository.create(ThreadCreate(
        thread_id=thread_id, project_id="rg", owner_id="alice",
        task="annotation", branch="main", documents=documents,
        initial_message="Please annotate the source",
    ))
    thread = await repository.get(thread_id, scope)
    attempt = Attempt(
        attempt_id=f"{thread_id}:attempt", intent_item_ids=(f"{thread_id}:initial",),
        documents=documents, snapshot=snapshot,
        prompt=ArtifactRevision(artifact_id="prompt", revision="v1"),
        cqs=(ArtifactRevision(artifact_id="cq", revision="v1"),),
        shapes=(ArtifactRevision(artifact_id="shape", revision="v1"),),
        connection_id="mock", model_id="mock",
        **(attempt_metadata or {}),
    )
    queue = ThreadQueue(repository)
    await queue.enqueue(thread_id, scope, attempt, {"kind": "annotation"},
                        thread.revision, policy=WorkerPolicy())
    claimed = await queue.claim()
    assert claimed is not None and claimed.thread_id == thread_id
    draft = Draft(attempt_id=attempt.attempt_id, revision=1,
                  content={"labels": ["Person"]}, annotation_links=("annotation-a",),
                  ontology_links=("ontology-a",))
    draft_item = await repository.add_draft(
        thread_id, scope, draft, claimed.revision, item_id=f"{thread_id}:draft:1",
        completion_token=claimed.require_claim_token(), completion_status="needs_review",
    )
    return scope, documents[0], draft_item


def command(
    thread_id: str, document: DocumentRef, *, operation_id: str,
    expected: int = 0, draft_revision: int = 1, draft_item_id: str | None = None,
) -> AcceptCommand:
    return AcceptCommand(
        project_id="rg", owner_id="alice", thread_id=thread_id,
        operation_id=operation_id,
        draft_item_id=draft_item_id or f"{thread_id}:draft:1",
        draft_revision=draft_revision, expected_accepted_revision=expected,
        document=document,
    )


def accepted_scope(document: DocumentRef, *, snapshot: str = "b" * 64) -> AcceptedScope:
    return AcceptedScope(project_id="rg", branch="main", task="annotation",
                         snapshot_sha256=snapshot, document=document)


def thread_record(*, thread_id="thread", project_id="rg", owner_id="owner",
                  task="datamodel", branch="proposal", documents=(), **changes):
    """Build a real stored envelope for injected repositories, then validate it once."""
    from datetime import UTC, datetime
    from datamodel_workflow.threads.records import stored_thread

    raw, _first = ThreadRepository.initial_documents(ThreadCreate(
        thread_id=thread_id, project_id=project_id, owner_id=owner_id, task=task,
        branch=branch, documents=documents, initial_message="Fixture instruction.",
    ), datetime(2026, 9, 29, tzinfo=UTC))
    raw.update({"pending_item": None, **changes})
    return stored_thread(raw)
