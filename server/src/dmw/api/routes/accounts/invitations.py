"""Invitations: issue, list, revoke and accept.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus

from fastapi import APIRouter

from dmw.accounts import InvitationId
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.requests import (
    InvitationAcceptanceBody,
    InvitationBody,
    display_name_of,
    password_of,
    token_of,
)
from dmw.api.routes.accounts.responses import (
    AcceptedInvitationBody,
    InvitationResponseBody,
    IssuedInvitationBody,
)
from dmw.kernel.ids import ProjectId

invitations_router = APIRouter(prefix="/accounts/invitations", tags=["accounts"])


@invitations_router.post(
    "",
    summary="Invite someone by email; the acceptance token comes back once",
    status_code=HTTPStatus.CREATED,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        409: problem_response_documentation(
            "`resource_already_exists`: the email has an account or a pending invitation."
        ),
    },
)
async def invite(
    body: InvitationBody, principal: CurrentPrincipal, accounts: Accounts
) -> IssuedInvitationBody:
    issued = await accounts.invitations.invite(principal, body.terms())
    return IssuedInvitationBody.of(issued, now=accounts.clock.now())


@invitations_router.get(
    "",
    summary="Invitations into a project, or all invitations (administrators)",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_invitations(
    principal: CurrentPrincipal, accounts: Accounts, project_id: str | None = None
) -> list[InvitationResponseBody]:
    invitations = await accounts.invitations.list_invitations(
        principal, ProjectId.parse(project_id) if project_id is not None else None
    )
    now = accounts.clock.now()
    return [InvitationResponseBody.of(invitation, now=now) for invitation in invitations]


@invitations_router.post(
    "/{invitation_id}/revoke",
    summary="Revoke a pending invitation",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        409: problem_response_documentation("`illegal_state_transition`: not pending any more."),
    },
)
async def revoke_invitation(
    invitation_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> InvitationResponseBody:
    invitation = await accounts.invitations.revoke(principal, InvitationId.parse(invitation_id))
    return InvitationResponseBody.of(invitation, now=accounts.clock.now())


@invitations_router.post(
    "/acceptance",
    summary="Accept an invitation: create the account, and join its project",
    status_code=HTTPStatus.CREATED,
    responses={
        404: problem_response_documentation("`resource_not_found`: unknown token."),
        409: problem_response_documentation(
            "`illegal_state_transition`: accepted, revoked or expired already."
        ),
    },
)
async def accept_invitation(
    body: InvitationAcceptanceBody, accounts: Accounts
) -> AcceptedInvitationBody:
    accepted = await accounts.invitations.accept(
        token_of(body.acceptance_token),
        password=password_of(body.password),
        display_name=display_name_of(body.display_name),
    )
    return AcceptedInvitationBody.of(accepted)
