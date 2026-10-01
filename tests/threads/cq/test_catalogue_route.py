"""The catalogue menu uses the existing owner and thread-branch boundary."""

from types import SimpleNamespace

import pytest
import requests
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient
from pymongo.errors import ServerSelectionTimeoutError

from datamodel_workflow.datamodel_snapshots.content_cache import SnapshotIntegrityError
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
import datamodel_workflow.routes.thread_modelling as modelling_routes
from datamodel_workflow.routes.thread_modelling import create_modelling_router
from datamodel_workflow.threads.cq.catalogue import PinnedCQCatalogue
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.threads import thread_record


@pytest.mark.asyncio
async def test_catalogue_menu_checks_owner_branch_and_task_before_source_io(
    monkeypatch,
):
    thread = {"branch": "main", "task": "datamodel"}
    reads = []
    failure = None

    async def get(_thread_id, owner):
        if owner.owner_id != "alice":
            raise ResourceNotFound("thread not found")
        return thread_record(
            thread_id=_thread_id, project_id=owner.project_id, owner_id=owner.owner_id
        ).model_copy(update=thread)

    async def service_factory():
        return SimpleNamespace(repository=SimpleNamespace(get=get))

    async def check_branch(branch):
        if branch != "main":
            raise InvalidRequest(
                "branch is not available", code="ontology.branch.invalid"
            )

    async def catalogue_reader(closure_sha256, module_ids):
        reads.append((closure_sha256, module_ids))
        if failure is not None:
            raise failure
        return PinnedCQCatalogue("a" * 64, ())

    def scope(x_owner: str = Header()):
        if not x_owner:
            raise HTTPException(401)
        return ThreadScope(project_id="rg", owner_id=x_owner)

    app = FastAPI()
    app.include_router(
        create_modelling_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
            prepare=None,
            catalogue_reader=catalogue_reader,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        url = "/api/threads/t1/cq-catalogue"
        denied = await client.get(url, headers={"x-owner": "bob"})
        assert denied.status_code == 404
        assert reads == []

        thread["branch"] = "other"
        wrong_branch = await client.get(url, headers={"x-owner": "alice"})
        assert wrong_branch.status_code == 422
        assert wrong_branch.json()["detail"]["code"] == "ontology.branch.invalid"
        assert reads == []

        thread.update(branch="main", task="annotation")
        wrong_task = await client.get(url, headers={"x-owner": "alice"})
        assert wrong_task.status_code == 422
        assert wrong_task.json()["detail"]["code"] == "thread.modelling.task_required"
        assert reads == []

        thread["task"] = "datamodel"
        response = await client.get(url, headers={"x-owner": "alice"})
        assert response.status_code == 200
        assert response.json() == {"closure_sha256": "a" * 64, "modules": []}
        assert reads == [(None, None)]

        for error, status, detail in (
            (
                requests.ConnectionError("private upstream URL"),
                502,
                {
                    "code": "snapshot.source.unavailable",
                    "message": "CQ catalogue source could not be verified",
                },
            ),
            (
                ServerSelectionTimeoutError("private database detail"),
                503,
                "CQ catalogue source is unavailable",
            ),
        ):
            failure = error
            unavailable = await client.get(url, headers={"x-owner": "alice"})
            assert unavailable.status_code == status
            assert unavailable.json() == {"detail": detail}

        failure = SnapshotIntegrityError("private cache detail")
        corrupt = await client.get(url, headers={"x-owner": "alice"})
        assert corrupt.status_code == 500
        assert corrupt.json()["detail"]["code"] == "integrity_violation"
        assert "private cache detail" not in corrupt.text

        async def save_cq_decision(*_args, catalogue_reader, **_kwargs):
            await catalogue_reader("a" * 64, ("module",))

        monkeypatch.setattr(modelling_routes, "save_cq_decision", save_cq_decision)
        failure = requests.ConnectionError("private upstream URL")
        decision = await client.post(
            url.replace("cq-catalogue", "cq-decisions"),
            headers={"x-owner": "alice"},
            json={
                "expected_revision": 1,
                "operation_id": "keep-one",
                "source_selections": [
                    {
                        "source": {
                            "kind": "catalogue",
                            "closure_sha256": "a" * 64,
                            "module_id": "module",
                            "cq_id": "one",
                        },
                        "source_question_ids": ["cq-one"],
                    }
                ],
                "action": "keep",
                "reason": "Keep the source question.",
            },
        )
        assert decision.status_code == 502
        assert decision.json() == {
            "detail": {
                "code": "snapshot.source.unavailable",
                "message": "CQ catalogue source could not be verified",
            }
        }
        assert reads[-1] == ("a" * 64, ("module",))


@pytest.mark.asyncio
async def test_catalogue_menu_without_installed_reader_is_unavailable():
    async def get(_thread_id, _owner):
        return thread_record(
            thread_id=_thread_id,
            project_id=_owner.project_id,
            owner_id=_owner.owner_id,
            branch="main",
        )

    async def service_factory():
        return SimpleNamespace(repository=SimpleNamespace(get=get))

    async def check_branch(_branch):
        return None

    def scope():
        return ThreadScope(project_id="rg", owner_id="alice")

    app = FastAPI()
    app.include_router(
        create_modelling_router(
            scope=scope,
            service_factory=service_factory,
            check_branch=check_branch,
            prepare=None,
        ),
        prefix="/api/threads",
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/threads/t1/cq-catalogue")
    assert response.status_code == 503
    assert response.json() == {"detail": "CQ catalogue is not configured"}
