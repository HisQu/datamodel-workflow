"""Share state keeps model eligibility separate from acceptance and publication."""

from fastapi import FastAPI
import json
from fastapi.testclient import TestClient
import pytest

from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.steps.kinds.human import AcceptedRecord
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import StatusBody
from tests.pipeline.fixtures import model_response, prepared
from tests.support.pipeline_recording import checkpoint, stored_run


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "accepted,shared", [(False, False), (True, False), (True, True)]
)
async def test_share_state_reads_scoped_accepted_evidence_not_completion(
    accepted, shared
):
    frozen = await prepared(REGISTRY)
    result = REGISTRY.codec("model").encode(
        "model",
        ModelProposal.model_validate_json(json.dumps(model_response())),
        StageReport(valid=True),
    )
    runtime, thread = await stored_run(
        frozen, checkpoint=checkpoint(frozen, result=result)
    )
    thread = await runtime.store.append(
        thread,
        StatusBody(status="complete"),
        actor_id="dmw",
        changes={"status": "complete"},
    )
    receipt = AcceptedRecord(
        target=result.reference, actor_id="owner", operation_id="accepted-op"
    )
    row = {
        "_id": "accepted-model",
        "project_id": "project",
        "owner_id": "owner",
        "branch": "main",
        "thread_id": thread.thread_id,
        "run_id": frozen.run_id,
        "result_type": "model",
        "reference": result.reference.model_dump(mode="json"),
        "receipt": receipt.model_dump(mode="json"),
        "revision": 7,
        "shared": shared,
    }
    await runtime.store.database["accepted_results"].insert_one(
        {**row, "_id": "foreign", "owner_id": "someone-else", "shared": True}
    )
    if accepted:
        await runtime.store.database["accepted_results"].insert_one(row)

    async def latest(current):
        values = await runtime.store.checkpoints(current)
        return values[-1] if values else None

    runtime.store.latest_checkpoint = latest

    async def factory():
        return runtime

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
        response = http.get(f"/api/threads/{thread.thread_id}/share-example")
        assert response.status_code == 200, response.text
        assert response.json() == {
            # A passing model draft remains eligible for the preaccept action.
            "eligible": True,
            "shared": shared if accepted else False,
            "accepted_revision": 7 if accepted else 0,
        }
        assert http.get("/api/threads/missing/share-example").status_code == 404
    assert thread.revision != 7
