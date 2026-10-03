"""Durable thread operations, exact continuation and bounded queue selection."""

from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.pipeline.models import Checkpoint
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.pipeline import (
    CheckpointBody,
    HumanBody,
    PipelineConflict,
    PipelineService,
    StatusBody,
    continuation_context,
)
from datamodel_workflow.threads.preparation import preparation_context
from datamodel_workflow.threads.thread_queries import ThreadListQuery
from tests.pipeline.fixtures import Collection, Database, prepared, source_document


SCOPE = ThreadScope(project_id="project", owner_id="owner")
pytest_plugins = ("tests.support.mongo",)


@pytest.mark.asyncio
@pytest.mark.parametrize("compact", (False, True))
async def test_same_thread_continue_keeps_frozen_override_instead_of_initial_choice(
    compact,
):
    store = PipelineStore(Database())
    service = PipelineService(store)
    initial = WorkflowContextChoice(materials={"initial": source_document().document})
    thread = await service.create(
        "thread",
        SCOPE,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="",
        context_choice=initial,
    )
    frozen = await prepared(REGISTRY)
    override = WorkflowContextChoice(materials={})
    context = continuation_context(
        thread, frozen.model_copy(update={"context_choice": override}), compact=compact
    )
    from datamodel_workflow.threads.pipeline import ContinuedBody, linked_thread

    body = ContinuedBody(
        source_thread_id=thread.thread_id,
        source_revision=thread.revision,
        context=context,
        compact=compact,
    )
    child = linked_thread(
        thread,
        body.model_copy(update={"new_thread_id": "child"}),
        thread.recipe_id,
        context.intent,
        "2026-10-03T00:00:00Z",
    )
    assert child.context_choice == override
    continued = await store.continue_thread(thread, body, None)
    assert continued.context_choice == override
    assert (await store.get(thread.thread_id, SCOPE)).context_choice == override
    assert context.context_choice != initial


@pytest.mark.asyncio
async def test_note_retry_returns_original_outcome_and_preserves_newer_state():
    store = PipelineStore(Database())
    service = PipelineService(store)
    await service.create(
        "thread",
        SCOPE,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="Original",
    )
    first = await service.add_message("thread", SCOPE, 1, "note", "Keep q1 open")
    newer = await service.add_message("thread", SCOPE, 2, "later", "Newer decision")
    assert (
        await service.add_message("thread", SCOPE, 1, "note", "Keep q1 open") == first
    )
    assert await store.get("thread", SCOPE) == newer
    with pytest.raises(PipelineConflict) as failure:
        await service.add_message("thread", SCOPE, 1, "note", "Approve q1")
    assert failure.value.code == "thread.operation_conflict"
    assert await store.get("thread", SCOPE) == newer


@pytest.mark.asyncio
async def test_append_race_replays_identity_without_overwriting_newer_events():
    store = PipelineStore(Database())
    service = PipelineService(store)
    original = await service.create(
        "thread",
        SCOPE,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="Original",
    )
    arguments = {
        "actor_id": SCOPE.owner_id,
        "operation_id": "same",
        "operation_payload": {"reason": "Stop"},
        "changes": {"status": "cancelled"},
    }
    saved = await store.append(original, StatusBody(status="cancelled"), **arguments)
    current = await store.append(
        saved,
        StatusBody(status="draft"),
        actor_id=SCOPE.owner_id,
        changes={"status": "draft"},
    )
    assert (
        await store.append(original, StatusBody(status="cancelled"), **arguments)
        == saved
    )
    assert await store.get("thread", SCOPE) == current


@pytest.mark.asyncio
async def test_every_continuation_mode_retains_exact_results_issues_and_decisions():
    frozen = await prepared(REGISTRY)
    report = StageReport(
        valid=False,
        issues=(
            Issue(
                code="source.unresolved",
                location="q1",
                message="The passage remains ambiguous",
            ),
        ),
    )
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), report
    )
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id=frozen.run_id,
        item_id="draft",
        stage_id="annotate",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    checkpoint = Checkpoint(
        run_id=frozen.run_id,
        input_sha256=frozen.input_sha256,
        ordinal=0,
        step_id="annotate",
        result=result,
        report=report,
        actor_id="owner",
        actor_mode="software",
        created_at="2026-10-03T00:00:00Z",
        calls_used=1,
        estimated_tokens_used=1,
        elapsed_seconds=1,
    )
    store = PipelineStore(Database())
    thread = await store.enqueue(frozen, branch="main")
    pointer = await store.blobs.put_blob(checkpoint.model_dump_json().encode())
    thread = await store.append(
        thread,
        CheckpointBody(
            run_id=frozen.run_id, ordinal=0, item_id="draft", payload_sha256=pointer
        ),
        actor_id="dmw",
    )
    decision = HumanInput(
        step_id="review",
        actor_id="owner",
        reason="Do not infer identity",
        payload={"decision": "change"},
    )
    thread = await store.append(
        thread,
        HumanBody(run_id=frozen.run_id, input=decision),
        actor_id="owner",
        changes={"status": "paused"},
    )
    carried = [
        continuation_context(thread, frozen, checkpoints=(checkpoint,), compact=mode)
        for mode in (False, True)
    ]
    assert carried[0] == carried[1]
    assert carried[0].results == {"annotate": result.reference}
    assert carried[0].reports == {"annotate": report}
    assert carried[0].decisions == (decision,)
    service = PipelineService(store)
    continued = await service.continue_run(thread.thread_id, thread, thread.revision)
    context = preparation_context(continued, {}, {}, intent=None)
    assert (
        context.results == carried[0].results and context.reports == carried[0].reports
    )
    assert context.input_references == {}  # No invented recipe input aliases.
    assert "Do not infer identity" in context.intent


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, name, direction):
        self.rows.sort(key=lambda row: row[name], reverse=direction < 0)
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    async def to_list(self, length):
        return self.rows[:length]


def matches(row, query):
    for name, expected in query.items():
        actual = row.get(name)
        if isinstance(expected, dict):
            operation, value = next(iter(expected.items()))
            if operation == "$exists" and (name in row) != value:
                return False
            if operation == "$lt" and not actual < value:
                return False
            if operation == "$ne" and actual == value:
                return False
            if operation == "$in" and actual not in value:
                return False
        elif expected not in actual if isinstance(actual, list) else actual != expected:
            return False
    return True


class QueryCollection(Collection):
    def find(self, query, projection=None):
        rows = [deepcopy(row) for row in self.rows.values() if matches(row, query)]
        if projection is not None:
            for row in rows:
                row["items"] = row["items"][: projection["items"]["$slice"]]
        return Cursor(rows)

    async def find_one(self, query, projection=None, **kwargs):
        rows = [deepcopy(row) for row in self.rows.values() if matches(row, query)]
        for name, direction in reversed(kwargs.get("sort", ())):
            rows.sort(key=lambda row: row[name], reverse=direction < 0)
        if not rows:
            return None
        row = rows[0]
        if projection is not None:
            offset, count = projection["items"]["$slice"]
            row["items"] = row["items"][offset : offset + count]
        return row


@pytest.mark.asyncio
@pytest.mark.integration
async def test_store_filters_before_limit_and_history_is_scoped_and_bounded(
    disposable_mongo,
):
    database = disposable_mongo
    store = PipelineStore(database)
    service = PipelineService(store)
    for identity, owner, branch in (
        ("a", "owner", "chosen"),
        ("z", "owner", "other"),
        ("zz", "other", "chosen"),
    ):
        scope = SCOPE.model_copy(update={"owner_id": owner})
        await service.create(
            identity,
            scope,
            branch=branch,
            recipe_id="recipe",
            document_ids=("doc",),
            intent="Original",
        )
    assert [
        entry.thread.thread_id
        for entry in (
            await store.list_page(SCOPE, ThreadListQuery(branch="chosen", limit=1))
        ).entries
    ] == ["a"]
    assert not (
        await store.list_page(
            SCOPE, ThreadListQuery(branch="chosen", limit=1), before="a"
        )
    ).entries
    for revision in range(1, 5):
        await service.add_message(
            "a", SCOPE, revision, f"note-{revision}", "More context"
        )
    page = await store.history("a", SCOPE, after_sequence=2, limit=2)
    assert [item.sequence for item in page.items] == [3, 4]
    assert page.revision == 5
    inbox = await store.list_page(SCOPE, ThreadListQuery(branch="chosen", limit=1))
    assert [item.sequence for item in inbox.entries[0].thread.items] == [1]
    assert inbox.entries[0].thread.revision == 5
    assert [
        entry.thread.thread_id
        for entry in (
            await store.list_page(
                SCOPE, ThreadListQuery(status="needs_input", branch="chosen", limit=1)
            )
        ).entries
    ] == ["a"]
    current = await store.get("a", SCOPE)
    await store.append(
        current,
        StatusBody(status="complete"),
        actor_id="dmw",
        changes={"status": "complete", "terminal_outcome": "rejected"},
    )
    assert [
        entry.thread.thread_id
        for entry in (
            await store.list_page(SCOPE, ThreadListQuery(status="rejected", limit=1))
        ).entries
    ] == ["a"]
    assert not (
        await store.list_page(SCOPE, ThreadListQuery(status="accepted", limit=1))
    ).entries
    with pytest.raises(ResourceNotFound):
        await store.history(
            "a", SCOPE.model_copy(update={"owner_id": "other"}), limit=1
        )


@pytest.mark.asyncio
async def test_existing_claim_bounds_interactive_priority_without_batch_starvation():
    database = Database()
    database["threads"] = QueryCollection()
    store = PipelineStore(database, worker_policy=WorkerPolicy(interactive_burst=2))
    frozen = await prepared(REGISTRY)
    for index in range(6):
        await store.enqueue(
            frozen.model_copy(update={"run_id": f"interactive-{index}"}), branch="main"
        )
    await store.enqueue(
        frozen.model_copy(update={"run_id": "batch"}), branch="main", batch_id="cohort"
    )
    claimed = [await store.claim() for _ in range(4)]
    assert [thread.thread_id for thread in claimed] == [
        "interactive-0",
        "interactive-1",
        "batch",
        "interactive-2",
    ]
    assert all(thread.status == "running" and thread.claim_token for thread in claimed)


@pytest.mark.asyncio
async def test_document_link_retry_preserves_selected_revisions_and_newer_links(
    monkeypatch,
):
    from datamodel_workflow.runtime.pipeline import PipelineRuntime

    store = PipelineStore(Database())
    service = PipelineService(store)
    await service.create(
        "thread",
        SCOPE,
        branch="main",
        recipe_id="recipe",
        document_ids=(),
        intent="Original",
    )
    runtime = object.__new__(PipelineRuntime)
    runtime.store, runtime.settings, runtime.authorize = store, SimpleNamespace(), None
    calls = []
    source = source_document().document

    async def load(identifiers, scope, settings):
        calls.append(identifiers)
        return tuple(
            (source.model_copy(update={"document_id": identifier}), ())
            for identifier in identifiers
        )

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_thread_documents", load
    )
    first = await runtime.replace_documents(
        "thread", SCOPE, 1, ("doc",), operation_id="link"
    )
    later = await runtime.replace_documents(
        "thread", SCOPE, 2, ("doc", "other"), operation_id="later"
    )
    assert calls == [("doc",), ("other",)]
    assert (
        await runtime.replace_documents(
            "thread", SCOPE, 1, ("doc",), operation_id="link"
        )
        == first
    )
    assert await store.get("thread", SCOPE) == later
    assert calls == [("doc",), ("other",)]
    with pytest.raises(PipelineConflict) as conflict:
        await runtime.replace_documents("thread", SCOPE, 1, (), operation_id="link")
    assert conflict.value.code == "thread.operation_conflict"


@pytest.mark.asyncio
async def test_http_note_replays_use_the_durable_store():
    database = Database()
    database["threads"] = QueryCollection()
    store = PipelineStore(database)
    service = PipelineService(store)
    service.registry = REGISTRY
    for identity, owner, branch in (
        ("a", "owner", "chosen"),
        ("z", "owner", "other"),
        ("zz", "other", "chosen"),
    ):
        await service.create(
            identity,
            SCOPE.model_copy(update={"owner_id": owner}),
            branch=branch,
            recipe_id="recipe",
            document_ids=(),
            intent="Original",
        )

    async def factory():
        return service

    async def branch(_name):
        pass

    app = FastAPI()
    app.include_router(
        create_thread_router(
            project_id="project", service_factory=factory, check_branch=branch
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    with TestClient(app) as http:
        body = {"expected_revision": 1, "message_id": "note", "text": "Keep q1 open"}
        first = http.post("/api/threads/a/messages", json=body)
        assert first.status_code == 200, first.text
        http.post(
            "/api/threads/a/messages",
            json={
                "expected_revision": 2,
                "message_id": "newer",
                "text": "Keep q2 open",
            },
        )
        replay = http.post("/api/threads/a/messages", json=body)
        assert replay.json() == first.json()
        conflict = http.post(
            "/api/threads/a/messages", json={**body, "text": "Approve q1"}
        )
        assert conflict.status_code == 409
        assert conflict.json()["detail"]["code"] == "thread.operation_conflict"
        page = http.get(
            "/api/threads/a/items", params={"after_sequence": 2, "limit": 1}
        )
        assert page.status_code == 200, page.text
        assert [value["sequence"] for value in page.json()] == [3]
        assert http.get("/api/threads/zz/items").status_code == 404
    assert (await store.get("a", SCOPE)).revision == 3
