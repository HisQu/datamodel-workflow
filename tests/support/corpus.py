"""HTTP corpus test client with injected identity and installed source."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.routes.corpus import create_corpus_router


def corpus_client(
    database: Any,
    config: ProjectConfig,
    *,
    customize: Callable[[Any], None] | None = None,
    calls: list[str] | None = None,
) -> AsyncClient:
    async def factory():
        if calls is not None:
            calls.append("source")
        service = installed_corpus_source(config, database)
        if customize:
            customize(service)
        return service

    async def identity(
        x_owner: str = Header("reader"),
        x_level: int = Header(0),
    ) -> dict[str, Any]:
        return {"_id": x_owner, "permission_level": x_level}

    app = FastAPI()
    app.dependency_overrides[get_current_user] = identity
    app.include_router(
        create_corpus_router(
            service_factory=factory,
            policy=config.corpus_policy,
            imports=config.corpus_imports,
        )
    )
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )
