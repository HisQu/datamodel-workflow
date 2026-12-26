"""Invitations: issue, list, revoke and accept.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from http import HTTPStatus

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    AccountState,
    InvitationId,
    InvitationPreview,
    InvitationState,
)
from dmw.api.problem_responses import problem_response_documentation, storage_low_documentation
from dmw.api.process_term_words import ProcessTermsBody
from dmw.api.routes.accounts.access.bodies import GroupNameBody
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.offered_holding import OfferedHoldingBody, kind_words_for
from dmw.api.routes.accounts.requests import (
    InvitationAcceptanceBody,
    InvitationBody,
    InvitationPreviewBody,
    display_name_of,
    password_of,
    token_of,
)
from dmw.api.routes.accounts.responses import (
    AcceptedInvitationBody,
    InvitationOfferBody,
    InvitationResponseBody,
    IssuedInvitationBody,
    ListedInvitationBody,
    ResponseBody,
)
from dmw.kernel.ids import ProjectId

invitations_router = APIRouter(prefix="/accounts/invitations", tags=["accounts"])


class PreviewedInvitationBody(InvitationOfferBody):
    """A pending invitation as its link's holder sees it before accepting: what they get once
    active."""

    holding: OfferedHoldingBody | None = Field(description="None: the invitation names no project.")
    joins: list[str] = Field(description="Every group they join, the default ones included.")
    kind_words: ProcessTermsBody = Field(
        description="The process ontology's words for the kinds they will curate, and only those: "
        "the holder isn't signed in, so their app has no words yet (F133)."
    )

    @classmethod
    def of_preview(cls, preview: InvitationPreview, *, now: datetime) -> "PreviewedInvitationBody":
        offer = InvitationOfferBody.of_offer(preview.offer, now=now)
        holding = preview.holding
        return cls(
            **offer.model_dump(),
            holding=None if holding is None else OfferedHoldingBody.of(holding, preview.names),
            joins=list(preview.joins),
            kind_words=kind_words_for(holding),
        )


class InvitationLinkBody(ResponseBody):
    """What an invitation's link says to whoever holds it: its state, and while it is pending,
    what they get (F133). A finished invitation shows nothing it offered."""

    state: InvitationState
    preview: PreviewedInvitationBody | None = Field(description="None once it is finished.")

    @classmethod
    def of(
        cls, preview: InvitationPreview | InvitationState, *, now: datetime
    ) -> "InvitationLinkBody":
        if isinstance(preview, InvitationState):
            return cls(state=preview, preview=None)
        return cls(
            state=InvitationState.PENDING,
            preview=PreviewedInvitationBody.of_preview(preview, now=now),
        )


@invitations_router.post(
    "",
    summary="Invite someone by email; the acceptance token comes back once",
    status_code=HTTPStatus.CREATED,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        409: problem_response_documentation(
            "`resource_already_exists`: the email has an account or a pending invitation; "
            "`account_limit_reached`: the installation holds as many accounts as it allows."
        ),
        507: storage_low_documentation(),
    },
)
async def invite(
    body: InvitationBody, principal: CurrentPrincipal, accounts: Accounts
) -> IssuedInvitationBody:
    issued = await accounts.invitations.invite(principal, body.terms())
    return IssuedInvitationBody.of(issued, now=accounts.clock.now())


@invitations_router.get(
    "",
    summary="The open invitations into a project, or all invitations (administrators)",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_invitations(
    principal: CurrentPrincipal, accounts: Accounts, project_id: str | None = None
) -> list[ListedInvitationBody]:
    invitations = await accounts.invitations.list_invitations(
        principal, ProjectId.parse(project_id) if project_id is not None else None
    )
    now = accounts.clock.now()
    return [ListedInvitationBody.of_listed(listed, now=now) for listed in invitations]


@invitations_router.get(
    "/groups",
    summary="The groups the caller may name in an invitation, into a project or none (F133)",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_invitation_groups(
    principal: CurrentPrincipal, accounts: Accounts, project_id: str | None = None
) -> list[GroupNameBody]:
    groups = await accounts.invitations.offerable_groups(
        principal, ProjectId.parse(project_id) if project_id is not None else None
    )
    return [GroupNameBody.of(group) for group in groups]


@invitations_router.get(
    "/givers",
    summary="Who else may add people to one of the project's groups, by name (walk 6)",
    description="For someone who may give none of the project's groups (`/groups` is empty): "
    "the people Add people names instead, the project's own first, else the administrators.",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_givers(
    principal: CurrentPrincipal, accounts: Accounts, project_id: str
) -> list[str]:
    return await accounts.invitations.givers(principal, ProjectId.parse(project_id))


@invitations_router.post(
    "/preview",
    summary="What an invitation offers, for whoever holds its token, before accepting",
    responses={404: problem_response_documentation("`resource_not_found`: unknown token.")},
)
async def preview_invitation(body: InvitationPreviewBody, accounts: Accounts) -> InvitationLinkBody:
    preview = await accounts.invitations.preview(token_of(body.acceptance_token))
    return InvitationLinkBody.of(preview, now=accounts.clock.now())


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
            "`illegal_state_transition`: accepted, revoked or expired already; "
            "`account_limit_reached`: the installation holds as many accounts as it allows."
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
    pending = accepted.user.state is not AccountState.ACTIVE
    return AcceptedInvitationBody.of(
        accepted, waits_for=await accounts.onboarding.waits_for(accepted.user) if pending else None
    )
