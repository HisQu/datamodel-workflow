"""Small service guards independent of Mongo or provider execution."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationEntity,
    SourceSection,
)
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.repository import ThreadConflict
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.models import Draft
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.threads.queue import now_utc, queued_work
from datamodel_workflow.threads.service import ThreadService
from tests.support.annotation import prepared_annotation
from tests.support.threads import thread_record


SCOPE = ThreadScope(project_id="rg", owner_id="reviewer")
AT = datetime(2026, 9, 29, tzinfo=UTC)


def _document(name: str):
    return document_reference(
        project_id="rg", corpus_id="rg", document_id=name, revision="1", text="Test"
    )


def _thread(*, prepared=None, with_work: bool = True, **changes):
    work = (
        queued_work(prepared, WorkerPolicy(), now_utc())
        if prepared and with_work
        else None
    )
    if work is not None:
        work.pop("prepared")
        work["attempt_item_id"] = "attempt-1"
    return thread_record(
        thread_id="thread",
        owner_id=SCOPE.owner_id,
        task="annotation",
        branch="main",
        documents=(prepared.document,) if prepared else (_document("original"),),
        work=work,
        **changes,
    )


def _item(thread_id: str, item_id: str, sequence: int, kind: str, body: dict):
    return stored_item(
        ThreadRepository.item_document(
            thread_id,
            item_id,
            sequence,
            kind,
            body,
            AT,
        )
    )


@pytest.mark.asyncio
async def test_new_run_rejects_prepared_document_outside_exact_thread():
    thread = _thread(status="failed", revision=3)
    repository = SimpleNamespace(get=AsyncMock(return_value=thread))
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    service.queue.enqueue = AsyncMock()
    with pytest.raises(ThreadConflict) as failure:
        await service.run_prepared(
            "thread", SCOPE, SimpleNamespace(document=_document("other")), 3
        )
    assert failure.value.current is thread
    service.queue.enqueue.assert_not_awaited()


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
    thread = _thread(prepared=source, with_work=False, status="failed", revision=3)
    repository = SimpleNamespace(
        get=AsyncMock(side_effect=[thread, thread]),
        items_for=AsyncMock(
            return_value=[
                _item(
                    "thread",
                    "thread:initial",
                    1,
                    "user_message",
                    {"text": "Fixture instruction."},
                )
            ]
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
    prepared = prepared_annotation()
    source = _thread(
        prepared=prepared,
        status="needs_input",
        revision=3,
        current_draft={"item_id": "draft-1", "revision": 1},
        current_attempt_id="attempt-1",
    )
    copied_work = queued_work(prepared, WorkerPolicy(), now_utc(), ready=False)
    copied_work.pop("prepared")
    copied_work["attempt_item_id"] = "attempt-2"
    copied = thread_record(
        thread_id="copy",
        owner_id=SCOPE.owner_id,
        task="annotation",
        branch="other",
        documents=(prepared.document,),
        status="queued",
        revision=2,
        current_attempt_id="attempt-2",
        work=copied_work,
    )
    original_content = {
        "draft": {"header": [], "subentries": []},
        "report": {"valid": False, "issues": []},
        "section_spans": [[0, 4]],
    }
    original = _item(
        "thread",
        "draft-1",
        2,
        "draft",
        Draft(
            attempt_id="attempt-1",
            revision=1,
            content=original_content,
        ).model_dump(mode="json"),
    )
    repository = SimpleNamespace(
        get=AsyncMock(),
        prepared_for=AsyncMock(return_value=prepared),
        item_for=AsyncMock(return_value=original),
        add_draft=AsyncMock(),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    repository.get.side_effect = [source, copied]
    service.start = AsyncMock(return_value=copied)
    await service.copy("thread", SCOPE, new_thread_id="copy", branch="other")
    assert repository.add_draft.await_args.kwargs["review_status"] == "needs_input"
    draft = repository.add_draft.await_args.args[2]
    assert draft.content["copied_from"] == "thread"


@pytest.mark.asyncio
async def test_service_edit_derives_review_state_from_pinned_source(monkeypatch):
    prepared = prepared_annotation()
    parent_content = {
        "draft": {"header": [{"type": "Person", "value": "Test"}], "subentries": []},
        "report": {"valid": True, "issues": []},
        "section_spans": [[0, 4]],
    }
    thread = _thread(
        prepared=prepared,
        status="needs_review",
        revision=2,
        current_draft={"item_id": "draft-1", "revision": 1},
        current_attempt_id="attempt-1",
    )
    parent = _item(
        "thread",
        "draft-1",
        2,
        "draft",
        Draft(
            attempt_id="attempt-1",
            revision=1,
            content=parent_content,
        ).model_dump(mode="json"),
    )
    repository = SimpleNamespace(
        get=AsyncMock(side_effect=[thread, thread]),
        prepared_for=AsyncMock(
            return_value=prepared.model_copy(
                update={
                    "header": SourceSection(text="Real", start=0, end=4),
                    "subentries": (),
                    "allowed_labels": ("Person",),
                }
            )
        ),
        item_for=AsyncMock(return_value=parent),
        add_draft=AsyncMock(),
    )
    service = ThreadService(repository, object(), policy=WorkerPolicy())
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
    human_edit = repository.add_draft.await_args.args[2].human_annotation_edit
    assert human_edit.parent_draft_item_id == "draft-1"
    assert human_edit.parent_draft_revision == 1
    assert human_edit.parent_output_sha256 == json_sha256(parent_content)
    assert human_edit.editor_id == SCOPE.owner_id
    assert human_edit.evidence_documents == (prepared.document,)
