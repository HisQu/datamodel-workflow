"""Resources that live as long as the application, and their FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from fastapi import Request  # noqa: TC002 - FastAPI reads the dependency signature at runtime

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.kernel.persistence.ports import DatabaseConnection

APPLICATION_RESOURCES_STATE_KEY: Final = "application_resources"


@dataclass(frozen=True, slots=True)
class ApplicationResources:
    """Opened by the lifespan at startup and closed at shutdown. Routes see only ports."""

    database_connection: DatabaseConnection
    accounts: AccountsModule
    content: ContentModule


def application_resources(request: Request) -> ApplicationResources:
    resources: object = getattr(request.state, APPLICATION_RESOURCES_STATE_KEY, None)
    if not isinstance(resources, ApplicationResources):
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            "The server's application resources are missing; its startup did not complete.",
        )
    return resources


def database_connection(request: Request) -> DatabaseConnection:
    """FastAPI dependency: the app-record database connection."""
    return application_resources(request).database_connection
