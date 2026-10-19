"""The FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import TYPE_CHECKING, Final

from fastapi import FastAPI

from dmw.api.health import health_router
from dmw.api.problem_responses import (
    problem_response_documentation,
    register_framework_error_handlers,
)
from dmw.api.request_context import RequestContextMiddleware
from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.kernel.persistence.mongo import open_mongo_database_connection

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.kernel.config import DmwSettings

API_TITLE: Final = "DMW server"
DISTRIBUTION_NAME: Final = "dmw"


def create_app(settings: DmwSettings) -> FastAPI:
    """Build the application. Resources are opened by its lifespan, not here."""

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[dict[str, ApplicationResources]]:
        async with open_mongo_database_connection(settings.mongo) as connection:
            yield {APPLICATION_RESOURCES_STATE_KEY: ApplicationResources(connection)}

    application = FastAPI(
        title=API_TITLE,
        version=version(DISTRIBUTION_NAME),
        lifespan=lifespan,
        responses={500: problem_response_documentation("Unexpected server error.")},
    )
    application.add_middleware(RequestContextMiddleware)
    register_framework_error_handlers(application)
    application.include_router(health_router)
    return application
