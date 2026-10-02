"""Current URL aliases submit the same prepared recipe to one service."""

from types import SimpleNamespace

from pydantic import BaseModel
from fastapi import FastAPI
from fastapi.testclient import TestClient
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.threads.pipeline import RecipeThread, PipelineConflict
import pytest
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.annotation.models import AnnotationDraft, AnnotationEntity
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.registry import ResultCodec, StepRegistry
from datamodel_workflow.pipeline.models import Checkpoint
from datamodel_workflow.threads.pipeline import (
    CheckpointBody,
    PipelineItem,
    PreparedBody,
)
from datamodel_workflow.routes.pipeline_views import displayed_items
from tests.pipeline.fixtures import prepared


class Service:
    def __init__(self):
        self.store = self
        self.thread = RecipeThread(
            thread_id="thread",
            owner_id="owner",
            project_id="project",
            branch="main",
            recipe_id="ner_opa",
            revision=1,
            status="draft",
            document_ids=("doc",),
            items=(),
        )
        self.commands = []

    async def get(self, thread_id, scope):
        assert scope.owner_id == "owner"
        return self.thread

    async def prepare(self, thread_id, scope, command):
        self.commands.append(command)
        return command

    async def submit(self, thread_id, scope, revision, prepared):
        if revision != self.thread.revision:
            raise PipelineConflict()
        return self.thread.model_copy(update={"status": "queued", "revision": 2})


def client(service):
    app = FastAPI()

    async def factory():
        return service

    async def branch(name):
        assert name == service.thread.branch

    app.include_router(
        create_thread_router(
            project_id="project", service_factory=factory, check_branch=branch
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    return TestClient(app)


def test_current_model_url_submits_generic_recipe_command():
    service = Service()
    response = client(service).post(
        "/api/threads/thread/model",
        json={
            "expected_revision": 1,
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["doc"],
            "intent_item_id": "intent",
        },
    )
    assert response.status_code == 202
    assert service.commands[0].recipe_id == "ner_opa"
    assert service.commands[0].document_ids == ("doc",)
    assert response.json()["_id"] == "thread"
    assert response.json()["task"] == "datamodel"


def test_revision_conflict_has_stable_rule_code():
    response = client(Service()).post(
        "/api/threads/thread/model",
        json={
            "expected_revision": 2,
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["doc"],
            "intent_item_id": "intent",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "thread.revision_conflict"


async def annotated_thread(status="draft"):
    """A thread whose prepared run saved one annotation checkpoint."""
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate",
        AnnotationDraft(
            header=(AnnotationEntity(type="Person", value="Alice"),), subentries=()
        ),
        StageReport(valid=True),
    )
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:annotate",
        stage_id="annotate",
        sha256=result.reference.sha256,
        draft_revision=1,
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
        actor_id="owner",
        actor_mode="software",
        report=result.report,
        created_at="2026-10-01T00:00:00+00:00",
        calls_used=1,
        estimated_tokens_used=1,
        elapsed_seconds=1,
    )
    thread = Service().thread.model_copy(
        update={
            "prepared": PreparedBody(
                run_id=frozen.run_id,
                payload_sha256="a" * 64,
                input_sha256=frozen.input_sha256,
                closure_sha256=frozen.snapshot.closure_sha256,
            ),
            "items": (
                PipelineItem(
                    sequence=1,
                    created_at=checkpoint.created_at,
                    actor_id="owner",
                    body=CheckpointBody(
                        run_id=frozen.run_id,
                        ordinal=0,
                        item_id=origin.item_id,
                        payload_sha256="b" * 64,
                    ),
                ),
            ),
            "status": status,
        }
    )

    class DisplayService(Service):
        registry = REGISTRY

        def __init__(self):
            super().__init__()
            self.thread = thread

        async def prepared_for(self, thread):
            return frozen

        async def checkpoints(self, thread):
            return (checkpoint,)

        async def submit(self, thread_id, scope, revision, prepared):
            raise AssertionError("reading a thread never starts a run")

    return DisplayService(), origin


@pytest.mark.asyncio
async def test_checkpoint_result_is_visible_as_typed_harness_draft():
    service, origin = await annotated_thread()
    items = await displayed_items(service, service.thread)
    assert items[0].root.type == "draft"
    assert items[0].root.body.content.draft.header[0].value == "Alice"
    assert items[0].root.item_id == origin.item_id


@pytest.mark.asyncio
async def test_polling_and_events_report_the_same_finished_result():
    service, origin = await annotated_thread(status="complete")
    http = client(service)
    polled = http.get("/api/threads/thread").json()
    events = http.get("/api/threads/thread/events").json()
    assert polled == events["thread"]
    assert polled["status"] == "accepted"  # the harness name for a complete run
    assert polled["current_draft"]["item_id"] == origin.item_id
    assert [item["item_id"] for item in events["items"]] == [origin.item_id]
    assert events["next_sequence"] == 1
    later = http.get("/api/threads/thread/events", params={"after_sequence": 1})
    assert later.json()["items"] == []
    assert later.json()["thread"] == polled
    assert service.commands == []


@pytest.mark.parametrize("kind", ["extraction", "new_result"])
def test_saved_result_catalogue_accepts_registered_types(kind):
    class Payload(BaseModel):
        content: str

    service = Service()
    service.registry = StepRegistry(
        specs=REGISTRY.specs,
        external_codecs={kind: ResultCodec(kind, Payload, "urn:test:Result")}
        if kind == "new_result"
        else REGISTRY.external_codecs,
    )
    value = (
        ExtractionProposal(summary="saved", abox="", evidence=())
        if kind == "extraction"
        else Payload(content="saved")
    )
    result = service.registry.codec(kind).encode(
        "producer", value, StageReport(valid=True)
    )
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id="run",
        item_id="item",
        stage_id="producer",
        sha256=result.reference.sha256,
        draft_revision=1,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    service.thread = service.thread.model_copy(update={"prepared": True})

    async def checkpoints(thread):
        return (SimpleNamespace(result=result, ordinal=0, step_id="producer"),)

    service.checkpoints = checkpoints
    response = client(service).get(
        "/api/threads/thread/saved-artifacts", params={"kind": kind}
    )
    assert response.status_code == 200
    candidate = response.json()["items"][0]
    assert candidate["kind"] == kind
    assert candidate["selector"] == {
        "thread_id": "thread",
        "item_id": "item",
        "stage_id": "producer",
        "sha256": result.reference.sha256,
    }


def test_saved_result_catalogue_rejects_unknown_type_with_rule_code():
    service = Service()
    service.registry = REGISTRY
    response = client(service).get(
        "/api/threads/thread/saved-artifacts", params={"kind": "unknown"}
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "pipeline.unknown_result"
