"""The FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import TYPE_CHECKING, Final

from fastapi import FastAPI

from dmw.accounts import SystemClock, build_accounts_module
from dmw.api.health import health_router
from dmw.api.problem_responses import (
    problem_response_documentation,
    register_framework_error_handlers,
)
from dmw.api.request_context import RequestContextMiddleware
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.api.routes.accounts import ACCOUNTS_ROUTERS
from dmw.api.routes.connectors import CONNECTORS_ROUTERS
from dmw.api.routes.content import CONTENT_ROUTERS
from dmw.content import build_content_module
from dmw.data import open_data_module
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.threads import M3StepCatalogue

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.kernel.config import DmwSettings

API_TITLE: Final = "DMW server"
DISTRIBUTION_NAME: Final = "dmw"


def create_app(settings: DmwSettings) -> FastAPI:
    """Build the application. Resources are opened by its lifespan, not here."""

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[dict[str, ApplicationResources]]:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            # The check engine's threads run until shutdown (docs/components/checks.md).
            open_data_module(settings.data) as data,
        ):
            accounts = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=SystemClock(),
            )
            # Module D's check engine reaches B through the kernel's check contract (§4.3).
            content = build_content_module(
                settings.content,
                connection,
                check_engine=data.check_engine,
                step_catalogue=M3StepCatalogue(),
            )
            yield {
                APPLICATION_RESOURCES_STATE_KEY: ApplicationResources(
                    database_connection=connection, accounts=accounts, content=content
                )
            }

    application = FastAPI(
        title=API_TITLE,
        version=version(DISTRIBUTION_NAME),
        lifespan=lifespan,
        responses={500: problem_response_documentation("Unexpected server error.")},
    )
    application.add_middleware(RequestContextMiddleware)
    register_framework_error_handlers(application)
    application.include_router(health_router)
    for accounts_router in ACCOUNTS_ROUTERS:
        application.include_router(accounts_router)
    for content_router in CONTENT_ROUTERS:
        application.include_router(content_router)
    for connectors_router in CONNECTORS_ROUTERS:
        application.include_router(connectors_router)
    return application
