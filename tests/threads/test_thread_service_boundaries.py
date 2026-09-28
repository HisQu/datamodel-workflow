"""Small service guards independent of Mongo or provider execution."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationEntity,
    SourceSection,
)
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.models import ThreadScope
from src.datamodel_workflow.threads.config import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadConflict
from src.datamodel_workflow.threads.service import ThreadService
from tests.support.annotation import prepared_annotation


SCOPE = ThreadScope(project_id="rg", owner_id="reviewer")


def _document(name: str):
    return document_reference(
        project_id="rg", corpus_id="rg", document_id=name, revision="1", text="Test"
    )


@pytest.mark.asyncio
async def test_new_run_rejects_prepared_document_outside_exact_thread():
    thread = {
        "_id": "thread",
        "task": "annotation",
        "documents": [_document("original").model_dump(mode="json")],
        "status": "failed",
        "revision": 3,
    }
    repository = SimpleNamespace(get=AsyncMock(return_value=thread))
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    with pytest.raises(ThreadConflict, match="prepared input does not match"):
        await service.run_prepared(
            "thread", SCOPE, SimpleNamespace(document=_document("other")), 3
        )


@pytest.mark.asyncio
async def test_new_run_freezes_context_and_selected_examples_into_attempt():
    source = prepared_annotation()
    example = _document("reviewed")
    source = source.model_copy(
        update={
            "context_identity_sha256": "d" * 64,
            "example_documents": (example,),
            "example_selection_reason": None,
        }
    )
    thread = {
        "_id": "thread",
        "task": "annotation",
        "documents": [source.document.model_dump(mode="json")],
        "status": "failed",
        "revision": 3,
    }
    repository = SimpleNamespace(
        get=AsyncMock(side_effect=[thread, thread]),
        items_for=AsyncMock(
            return_value=[{"type": "user_message", "item_id": "thread:initial"}]
        ),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    service.queue.enqueue = AsyncMock()
    await service.run_prepared("thread", SCOPE, source, expected_revision=3)
    attempt = service.queue.enqueue.await_args.args[2]
    assert attempt.context_identity_sha256 == "d" * 64
    assert attempt.example_documents == (example,)
    assert attempt.snapshot == source.snapshot


@pytest.mark.asyncio
async def test_copy_keeps_invalid_draft_in_needs_input(monkeypatch):
    source = {
        "current_draft": {"item_id": "draft-1"},
        "work": {"prepared": {}},
        "status": "failed",
    }
    copied = {"current_draft": None, "current_attempt_id": "attempt-2", "revision": 2}
    original = {"body": {"content": {"draft": {}, "report": {"valid": False}}}}
    repository = SimpleNamespace(
        get=AsyncMock(side_effect=[source, {"status": "needs_input"}]),
        items=SimpleNamespace(find_one=AsyncMock(return_value=original)),
        add_draft=AsyncMock(),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    monkeypatch.setattr(
        "src.datamodel_workflow.threads.service.prepared_run",
        lambda _: prepared_annotation(),
    )
    service.start = AsyncMock(return_value=copied)
    await service.copy("thread", SCOPE, new_thread_id="copy", branch="other")
    assert repository.add_draft.await_args.kwargs["review_status"] == "needs_input"
    draft = repository.add_draft.await_args.args[2]
    assert draft.content["copied_from"] == "thread"


@pytest.mark.asyncio
async def test_service_edit_derives_review_state_from_pinned_source(monkeypatch):
    thread = {
        "status": "needs_review",
        "current_draft": {"revision": 1},
        "current_attempt_id": "attempt-1",
        "work": {"prepared": {}},
    }
    repository = SimpleNamespace(
        get=AsyncMock(side_effect=[thread, {"status": "needs_input"}]),
        add_draft=AsyncMock(),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    monkeypatch.setattr(
        "src.datamodel_workflow.threads.service.prepared_run",
        lambda _: prepared_annotation().model_copy(update={
            "header": SourceSection(text="Real", start=0, end=4),
            "subentries": (),
            "allowed_labels": ("Person",),
        }),
    )
    await service.edit(
        "thread",
        SCOPE,
        draft=AnnotationDraft(
            header=(AnnotationEntity(type="Person", value="Forged"),),
            subentries=(),
        ),
        expected_revision=2,
    )
    assert repository.add_draft.await_args.kwargs["review_status"] == "needs_input"
    stored = repository.add_draft.await_args.args[2].content
    assert stored["report"]["valid"] is False
    assert stored["section_spans"] == [[0, 4]]
