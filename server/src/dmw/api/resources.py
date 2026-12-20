"""Resources that live as long as the application, and their FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from fastapi import Request  # noqa: TC002 - FastAPI reads the dependency signature at runtime

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from starlette.requests import HTTPConnection

    from dmw.accounts import AccountsModule
    from dmw.api.companion_proposals import CompanionProposals
    from dmw.api.composition.review_authority import ReviewAuthority
    from dmw.api.dmw_library import PublishedDmwLibrary
    from dmw.api.git_access import AccountsGitAccess
    from dmw.api.threads_ports import AccountsSessionTokens
    from dmw.api.workspace_notifier import WorkspaceNotifier
    from dmw.content import ContentModule
    from dmw.data import KnowledgeData
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads import ServerKeys, ThreadsModule

APPLICATION_RESOURCES_STATE_KEY: Final = "application_resources"


@dataclass(frozen=True, slots=True)
class ApplicationResources:
    """Opened by the lifespan at startup and closed at shutdown. Routes see only ports."""

    database_connection: DatabaseConnection
    accounts: AccountsModule
    content: ContentModule
    threads: ThreadsModule
    knowledge: KnowledgeData
    session_tokens: AccountsSessionTokens
    review_authority: ReviewAuthority
    """Who may decide or merge a change set: the routes' and module C's one answer (SC-2)."""
    server_keys: ServerKeys | None = None
    """Server keys and server hosts (ADR-0023); `None` where the application has none."""
    git_access: AccountsGitAccess | None = None
    """Git tokens and push rights for DMW's Git host (ADR-0022); `None` where there is none."""
    workspace_notifier: WorkspaceNotifier | None = None
    """Tells connectors about hosted workspaces (M3-11); `None` where there is none."""
    companion_proposals: CompanionProposals | None = None
    """Companion saves as proposals (companion-proposals.md); `None` where there is none."""
    dmw_library: PublishedDmwLibrary | None = None
    """The DMW library new projects pin, once loaded (ADR-0037); `None` where there is none."""


def application_resources(request: Request) -> ApplicationResources:
    return resources_of(request)


def resources_of(connection: HTTPConnection) -> ApplicationResources:
    """The resources, for a request or a WebSocket."""
    resources: object = getattr(connection.state, APPLICATION_RESOURCES_STATE_KEY, None)
    if not isinstance(resources, ApplicationResources):
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            "The server's application resources are missing; its startup did not complete.",
        )
    return resources


def git_access_of(connection: HTTPConnection) -> AccountsGitAccess:
    access = resources_of(connection).git_access
    if access is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "This application has no Git host.")
    return access


def workspace_notifier_of(connection: HTTPConnection) -> WorkspaceNotifier:
    notifier = resources_of(connection).workspace_notifier
    if notifier is None:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "This application has no workspace notifier.")
    return notifier


def database_connection(request: Request) -> DatabaseConnection:
    """FastAPI dependency: the app-record database connection."""
    return application_resources(request).database_connection
