"""The thread and batch HTTP boundary rejects revoked corpus readers first."""

from __future__ import annotations

from datamodel_workflow.routes.thread_dependencies import ThreadPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadServices

from typing import Any, Literal

import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.runtime.corpus.sources import reprocessing_source_references
from datamodel_workflow.routes.thread_batches import create_batch_router
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.config import WorkflowConfig
from tests.support.threads import thread_record


@pytest.mark.asyncio
async def test_revoked_reader_cannot_replay_thread_or_batch_before_service_io():
    calls: list[str] = []

    async def service_factory() -> Any:
        calls.append("service")
        raise AssertionError("denied requests must not reach the service")

    async def prepare(*_args: Any) -> Any:
        calls.append("prepare")
        raise AssertionError("denied requests must not prepare work")

    async def check_branch(_branch: str) -> None:
        calls.append("branch")
        raise AssertionError("denied requests must not inspect branches")

    async def identity(x_owner: str = Header("revoked")) -> dict[str, Any]:
        return {"_id": x_owner}

    policy = CorpusPolicy(read_user_ids=("allowed",), edit_user_ids=("allowed",))
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = identity
    app.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(
                service_factory=service_factory,
                check_branch=check_branch,
                corpus_policy=policy,
            ),
            preparations=ThreadPreparations(annotation=prepare),
        )
    )
    app.include_router(
        create_batch_router(
            source_references=reprocessing_source_references,
            project_id="rg",
            max_batch_documents=WorkflowConfig().max_batch_documents,
            services=ThreadServices(
                service_factory=service_factory,
                check_branch=check_branch,
                corpus_policy=policy,
                check_frozen_sources=prepare,
            ),
            preparations=ThreadPreparations(annotation=prepare),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        requests = (
            ("get", "/api/threads", None),
            ("get", "/api/threads/t/items", None),
            ("get", "/api/threads/t/events", None),
            ("get", "/api/threads/t/continuation-preview", None),
            ("post", "/api/threads/t/retry", {"expected_revision": 1}),
            ("get", "/api/thread-batches?branch=main", None),
            ("get", "/api/thread-batches/b", None),
        )
        for method, path, body in requests:
            response = await client.request(method, path, json=body)
            assert response.status_code == 403, (path, response.text)
        assert calls == []
        unauthenticated = await client.get(
            "/api/threads/t/items", headers={"x-owner": ""}
        )
        assert unauthenticated.status_code == 401


@pytest.mark.asyncio
async def test_granted_owner_reaches_thread_service_and_default_policy_preserves_access():
    seen: list[ThreadScope] = []
    seen_types: list[Literal["cq_decision"] | None] = []

    class Repository:
        async def get(self, thread_id: str, owner: ThreadScope):
            return thread_record(
                thread_id=thread_id,
                project_id=owner.project_id,
                owner_id=owner.owner_id,
            )

        async def items_for(
            self,
            _thread_id: str,
            owner: ThreadScope,
            *,
            after_sequence: int,
            limit: int,
            item_type: Literal["cq_decision"] | None = None,
        ) -> list[dict[str, Any]]:
            assert after_sequence == 0 and limit == 100
            seen.append(owner)
            seen_types.append(item_type)
            return []

    class Service:
        repository = Repository()

    async def service_factory() -> Any:
        return Service()

    async def prepare(*_args: Any) -> Any:
        raise AssertionError("not used")

    async def check_branch(_branch: str) -> None:
        raise AssertionError("not used")

    async def identity(x_owner: str = Header("allowed")) -> dict[str, Any]:
        return {"_id": x_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = identity
    app.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(
                service_factory=service_factory,
                check_branch=check_branch,
                corpus_policy=CorpusPolicy(read_user_ids=("allowed",)),
            ),
            preparations=ThreadPreparations(annotation=prepare),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/threads/t/items")
        assert response.status_code == 200 and response.json() == []
        filtered = await client.get("/api/threads/t/items?type=cq_decision")
        assert filtered.status_code == 200 and filtered.json() == []
        assert seen == [ThreadScope(project_id="rg", owner_id="allowed")] * 2
        assert seen_types == [None, "cq_decision"]

    app_without_policy = FastAPI()
    app_without_policy.dependency_overrides[get_authorized_user] = identity
    app_without_policy.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(
                service_factory=service_factory, check_branch=check_branch
            ),
            preparations=ThreadPreparations(annotation=prepare),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app_without_policy), base_url="http://test"
    ) as client:
        response = await client.get(
            "/api/threads/t/items", headers={"x-owner": "other"}
        )
        assert response.status_code == 200
        assert seen[-1] == ThreadScope(project_id="rg", owner_id="other")
        assert seen_types[-1] is None
