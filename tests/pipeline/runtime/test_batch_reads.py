"""Batch resources read complete cohorts independently of bounded inbox pages."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.projects.user_preferences import UserWorkspacePreferencesPolicy
from datamodel_workflow.routes.thread_batches import create_batch_router
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.threads.pipeline import CreatedBody, new_thread
from datamodel_workflow.threads.thread_queries import ThreadListQuery

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
SCOPE = ThreadScope(project_id="project", owner_id="owner")


def row(identity, *, batch=None, scope=SCOPE, branch="main", old=False, status="draft"):
    created = "2025-01-01T00:00:00Z" if old else "2026-10-03T00:00:00Z"
    thread = new_thread(
        scope,
        identity,
        CreatedBody(
            recipe_id="annotation", branch=branch, documents=(), intent=identity
        ),
        (identity,),
        created,
    ).model_copy(
        update={
            "batch_id": batch,
            "status": status,
            "terminal_outcome": "accepted" if status == "complete" else None,
        }
    )
    return {"_id": identity, **thread.model_dump(mode="json")}


async def test_batch_reads_filter_before_retrieval_and_preserve_entire_old_cohort(
    disposable_mongo, monkeypatch
):
    store = PipelineStore(disposable_mongo)
    await store.ensure_indexes()
    settings = ApplicationSettings(
        project={"project_id": SCOPE.project_id}, workflow={"max_batch_documents": 200}
    )
    member_count = settings.workflow.max_batch_documents
    inbox_policy = UserWorkspacePreferencesPolicy()
    groups_count = inbox_policy.max_page_size + 5
    rows = [row(f"unrelated-{index}") for index in range(1001)]
    for index in range(member_count):
        status = (
            "complete"
            if index < 170
            else "invalid"
            if index < 185
            else "failed"
            if index < 195
            else "paused"
        )
        rows.append(
            row(f"old-{index:03d}", batch="old-cohort", old=True, status=status)
        )
    rows.extend(
        row(f"new-{index}", batch=f"new-cohort-{index}")
        for index in range(groups_count)
    )
    rows.extend(
        [
            row("other-branch", batch="other-branch", branch="other"),
            row(
                "private",
                batch="old-cohort",
                scope=SCOPE.model_copy(update={"owner_id": "another"}),
            ),
            row(
                "other-project",
                batch="old-cohort",
                scope=SCOPE.model_copy(update={"project_id": "another"}),
            ),
        ]
    )
    await store.threads.insert_many(rows)
    page = await store.list_page(SCOPE, ThreadListQuery())
    assert len(page.entries) == ThreadListQuery().limit
    assert not any(entry.thread.batch_id == "old-cohort" for entry in page.entries)
    assert member_count > len(page.entries)
    # A later reduced creation limit must not hide an already recorded cohort.
    settings = ApplicationSettings(
        project={"project_id": SCOPE.project_id}, workflow={"max_batch_documents": 1}
    )
    service = SimpleNamespace(store=store, settings=settings)
    monkeypatch.setattr(
        store,
        "list_page",
        AsyncMock(side_effect=AssertionError("Batch reads must not use inbox pages")),
    )
    monkeypatch.setattr(
        store.blobs,
        "get_blob",
        AsyncMock(side_effect=AssertionError("Batch metadata must not load run blobs")),
    )
    branch_port = AsyncMock()

    async def factory():
        return service

    app = FastAPI()
    app.include_router(
        create_batch_router(
            project_id=SCOPE.project_id,
            service_factory=factory,
            check_branch=branch_port,
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": SCOPE.owner_id}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for suffix in (
            "",
            "?branch=main",
            "/old-cohort",
            "/old-cohort/usage",
            "/missing",
            "/missing/usage",
        ):
            canonical = await client.get(f"/api/batches{suffix}")
            legacy = await client.get(f"/api/thread-batches{suffix}")
            assert (
                canonical.status_code
                == legacy.status_code
                == (404 if "missing" in suffix else 200)
            ), canonical.text
            assert canonical.json() == legacy.json()
            if suffix in ("", "?branch=main"):
                batches = canonical.json()
                assert len(batches) == groups_count + (2 if suffix == "" else 1)
                cohort = next(
                    batch for batch in batches if batch["batch_id"] == "old-cohort"
                )
                assert cohort["total"] == member_count and cohort["finished"] == 195
            elif suffix == "/old-cohort":
                cohort = canonical.json()
                assert cohort["total"] == member_count and cohort["finished"] == 195
                assert len(cohort["items"]) == member_count
                assert {item["thread_id"] for item in cohort["items"]} == {
                    f"old-{index:03d}" for index in range(member_count)
                }
                assert cohort["items"][0]["status"] == "accepted"
                assert cohort["items"][-1]["status"] == "needs_review"
        assert (await client.get("/api/batches?branch=absent")).json() == []
    assert all(call.args == ("main",) for call in branch_port.call_args_list)
    with pytest.raises(ResourceNotFound):
        await store.batch_members(
            SCOPE.model_copy(update={"owner_id": "stranger"}), "old-cohort"
        )
    with pytest.raises(ResourceNotFound):
        await store.batch_members(
            SCOPE.model_copy(update={"project_id": "stranger"}), "old-cohort"
        )
