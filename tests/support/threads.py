"""Small audited thread and acceptance builders shared by workflow tests."""

from __future__ import annotations

from datamodel_workflow.threads.queue import QueueSchedule
from datamodel_workflow.threads.repository import DraftCompletion

from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.text_references import DocumentRef, document_reference
from datamodel_workflow.threads.models import AcceptCommand, Draft, ThreadCreate
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.records import ThreadItemRecord, stored_item
from datamodel_workflow.threads.queue import ThreadQueue
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.prepared import (
    PreparedWork,
    make_attempt,
    prepared_payload,
)
from datamodel_workflow.threads.preparation_storage import (
    PreparationStorage,
    STORED_PREPARATION,
    StoredPreparedWork,
)
from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.generation.context import (
    AnnotationInput,
    AnnotationDraft,
    AnnotationEntity,
    SourceSection,
)
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.examples import Example
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from tests.support.annotation import annotation_inputs, SOURCE


async def hydrated_item_document(repository: ThreadRepository, raw: dict) -> dict:
    """Expand one saved audit for existing JSON-style fixture assertions."""
    return (await repository.decode_item(raw)).model_dump(
        mode="json",
        by_alias=True,
        exclude_unset=True,
    )


async def decode_fixture_item(raw: dict) -> ThreadItemRecord:
    """Validate expanded records supplied by an injected fixture repository."""
    return stored_item(raw)


def stored_preparation(prepared: PreparedWork) -> StoredPreparedWork:
    """Compact metadata for injected repositories that return this exact typed run.

    Real repository fixtures use store_prepared; this reference identifies the
    supplied preparation while the injected prepared_for owns its bytes.
    """
    import json

    payload = prepared_payload(prepared)
    return STORED_PREPARATION.validate_json(
        json.dumps(
            {
                **PreparationStorage.identity(prepared, payload),
                "payload": {
                    "path": "@frozen/preparation.json",
                    "sha256": json_sha256(payload),
                },
            }
        )
    )


def sample_refs():
    first = document_reference(
        project_id="rg", corpus_id="rg", document_id="1", revision="v1", text="one"
    )
    second = document_reference(
        project_id="rg", corpus_id="rg", document_id="2", revision="v1", text="two"
    )
    scope = ThreadScope(project_id="rg", owner_id="alice")
    snapshot = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
    return first, second, scope, snapshot


async def create_reviewable(
    repository: ThreadRepository,
    *,
    thread_id: str = "t1",
    docs: tuple[DocumentRef, ...] | None = None,
    attempt_metadata: dict[str, object] | None = None,
):
    first, _second, scope, snapshot = sample_refs()
    documents = docs or (first,)
    await repository.create(
        ThreadCreate(
            thread_id=thread_id,
            project_id="rg",
            owner_id="alice",
            task="annotation",
            branch="main",
            documents=documents,
            initial_message="Please annotate the source",
        )
    )
    thread = await repository.get(thread_id, scope)
    text = next(
        value
        for value in ("one", "two")
        if utf8_sha256(value) == documents[0].text_sha256
    )
    inputs = AnnotationInput.model_validate(
        {
            **annotation_inputs().model_dump(),
            "document": documents[0],
            "document_text": text,
            "header": SourceSection(text=text, start=0, end=len(text)),
            "subentries": (),
            "intent": "Please annotate the source",
            "snapshot": snapshot,
            "examples": tuple(
                Example(
                    document=ref,
                    source_text=next(
                        value
                        for value in ("one", "two")
                        if utf8_sha256(value) == ref.text_sha256
                    ),
                    accepted_output={
                        "draft": {"header": [], "subentries": []},
                        "report": {"valid": True, "issues": []},
                        "section_spans": [[0, 3]],
                    },
                    snapshot_sha256=snapshot.closure_sha256,
                    score=1.0,
                )
                for ref in (attempt_metadata or {}).get("example_documents", ())
            ),
            **{
                key: value
                for key, value in (attempt_metadata or {}).items()
                if key in AnnotationInput.model_fields
            },
        }
    )
    prepared = prepare_annotation(
        inputs, prompt_yaml=bundled_annotation_prompt(), source=SOURCE
    )
    attempt = make_attempt(prepared, (f"{thread_id}:initial",)).model_copy(
        update={
            "attempt_id": f"{thread_id}:attempt",
            "documents": documents,
        }
    )
    queue = ThreadQueue(repository)
    await queue.enqueue(
        thread_id,
        scope,
        attempt,
        prepared,
        thread.revision,
        schedule=QueueSchedule(policy=WorkerPolicy()),
    )
    claimed = await queue.claim()
    assert claimed is not None and claimed.thread_id == thread_id
    draft = Draft(
        attempt_id=attempt.attempt_id,
        revision=1,
        content={
            "draft": AnnotationDraft(
                header=(
                    AnnotationEntity(type="Person", value=text, start=0, end=len(text)),
                ),
                subentries=(),
            ).model_dump(mode="json"),
            "report": {"valid": True, "issues": []},
            "section_spans": [[0, len(text)]],
        },
        annotation_links=("annotation-a",),
        ontology_links=("ontology-a",),
    )
    draft_item = await repository.add_draft(
        thread_id,
        scope,
        draft,
        claimed.revision,
        item_id=f"{thread_id}:draft:1",
        completion=DraftCompletion(
            token=claimed.require_claim_token(), status="needs_review"
        ),
    )
    return scope, documents[0], draft_item


def command(
    thread_id: str,
    document: DocumentRef,
    *,
    operation_id: str,
    expected: int = 0,
    draft_revision: int = 1,
    draft_item_id: str | None = None,
) -> AcceptCommand:
    return AcceptCommand(
        project_id="rg",
        owner_id="alice",
        thread_id=thread_id,
        operation_id=operation_id,
        draft_item_id=draft_item_id or f"{thread_id}:draft:1",
        draft_revision=draft_revision,
        expected_accepted_revision=expected,
        document=document,
    )


def accepted_scope(document: DocumentRef, *, snapshot: str = "b" * 64) -> AcceptedScope:
    return AcceptedScope(
        project_id="rg",
        branch="main",
        task="annotation",
        snapshot_sha256=snapshot,
        document=document,
    )


def thread_record(
    *,
    thread_id="thread",
    project_id="rg",
    owner_id="owner",
    task="datamodel",
    branch="proposal",
    documents=(),
    **changes,
):
    """Build a real stored envelope for injected repositories, then validate it once."""
    from datetime import UTC, datetime
    from datamodel_workflow.threads.records import stored_thread

    raw, _first = ThreadRepository.initial_documents(
        ThreadCreate(
            thread_id=thread_id,
            project_id=project_id,
            owner_id=owner_id,
            task=task,
            branch=branch,
            documents=documents,
            initial_message="Fixture instruction.",
        ),
        datetime(2026, 9, 29, tzinfo=UTC),
    )
    raw.update({"pending_item": None, **changes})
    return stored_thread(raw)
