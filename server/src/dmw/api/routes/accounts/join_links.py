"""Join links (#192.2): make, list and revoke a project's links, and preview and join through
one. The secret travels in request bodies only, never in an address, so it stays out of logs.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime, timedelta
from http import HTTPStatus

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from dmw.accounts import (
    MAXIMUM_JOIN_LINK_USES,
    GroupId,
    JoinLinkId,
    JoinLinkOffer,
    JoinLinkState,
    JoinLinkTerms,
    ListedJoinLink,
    SecretToken,
    SystemGroup,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.process_term_words import ProcessTermsBody
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    client_address,
)
from dmw.api.routes.accounts.offered_holding import OfferedHoldingBody, kind_words_for
from dmw.kernel.ids import ProjectId

join_links_router = APIRouter(prefix="/accounts/join-links", tags=["accounts"])

_SECRET_RESPONSES: dict[int | str, dict[str, object]] = {
    404: problem_response_documentation("`resource_not_found`: no link has this secret."),
    429: problem_response_documentation("`rate_limited`: too many unknown secrets from here."),
}


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class JoinLinkRequestBody(_Body):
    project_id: str
    group_id: str = Field(description="One of the project's own groups the caller may give.")
    lifetime_hours: int = Field(ge=1, description="Until when it holds, from now (≤ 90 days).")
    maximum_uses: int = Field(ge=1, le=MAXIMUM_JOIN_LINK_USES)


class JoinLinkSecretBody(_Body):
    """In a body, not the URL, so the secret stays out of logs and history."""

    secret: SecretStr


class JoinLinkBody(_Body):
    """A link as the project's Access page lists it."""

    id: str
    project_id: str
    group_id: str
    group_name: str = Field(description="Empty if the group is gone.")
    made_by_name: str = Field(description="Empty if the maker's account is gone.")
    made_at: datetime
    expires_at: datetime
    maximum_uses: int
    uses: int
    state: JoinLinkState
    revoked_at: datetime | None

    @classmethod
    def of(cls, listed: ListedJoinLink, *, now: datetime) -> "JoinLinkBody":
        link = listed.link
        return cls(
            id=str(link.id),
            project_id=str(link.project_id),
            group_id=str(link.group_id),
            group_name=listed.group_name,
            made_by_name=listed.made_by,
            made_at=link.made_at,
            expires_at=link.expires_at,
            maximum_uses=link.maximum_uses,
            uses=link.uses,
            state=link.observed_state(now),
            revoked_at=link.revoked_at,
        )


class IssuedJoinLinkBody(_Body):
    link: JoinLinkBody
    secret: str = Field(description="Shown once; the server keeps only its digest.")


class JoinLinkOfferBody(_Body):
    project_id: str
    project_name: str
    group_name: str
    group_system: SystemGroup | None = Field(description="Which of DMW's own groups it is, if any.")
    made_by_name: str
    expires_at: datetime
    holding: OfferedHoldingBody = Field(description="What joining gives in the project (F133).")
    kind_words: ProcessTermsBody = Field(
        description="The process ontology's words for the kinds joining lets them curate, and "
        "only those: the holder may not be signed in, so their app has no words yet."
    )


class JoinLinkPreviewBody(_Body):
    """What a link says to whoever holds it: its state, and while active what it offers."""

    state: JoinLinkState
    offer: JoinLinkOfferBody | None = Field(description="None unless the link is active.")

    @classmethod
    def of(cls, preview: JoinLinkOffer | JoinLinkState) -> "JoinLinkPreviewBody":
        if isinstance(preview, JoinLinkState):
            return cls(state=preview, offer=None)
        return cls(
            state=JoinLinkState.ACTIVE,
            offer=JoinLinkOfferBody(
                project_id=str(preview.link.project_id),
                project_name=preview.project_name,
                group_name=preview.group_name,
                group_system=preview.group_system,
                made_by_name=preview.made_by,
                expires_at=preview.link.expires_at,
                holding=OfferedHoldingBody.of(preview.holding, preview.names),
                kind_words=kind_words_for(preview.holding),
            ),
        )


class JoinedBody(_Body):
    project_id: str


@join_links_router.post(
    "",
    summary="Make a link into one of a project's groups; its secret comes back once",
    status_code=HTTPStatus.CREATED,
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def make_join_link(
    body: JoinLinkRequestBody, principal: CurrentPrincipal, accounts: Accounts
) -> IssuedJoinLinkBody:
    issued = await accounts.join_links.make(
        principal,
        ProjectId.parse(body.project_id),
        JoinLinkTerms(
            group_id=GroupId.parse(body.group_id),
            lifetime=timedelta(hours=body.lifetime_hours),
            maximum_uses=body.maximum_uses,
        ),
    )
    return IssuedJoinLinkBody(
        link=JoinLinkBody.of(issued.listed, now=accounts.clock.now()), secret=issued.secret.value
    )


@join_links_router.get(
    "",
    summary="A project's join links, newest first",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_join_links(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[JoinLinkBody]:
    now = accounts.clock.now()
    links = await accounts.join_links.list_links(principal, ProjectId.parse(project_id))
    return [JoinLinkBody.of(listed, now=now) for listed in links]


@join_links_router.post(
    "/{link_id}/revoke",
    summary="Revoke a join link at once",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        409: problem_response_documentation("`illegal_state_transition`: not active any more."),
    },
)
async def revoke_join_link(link_id: str, principal: CurrentPrincipal, accounts: Accounts) -> None:
    await accounts.join_links.revoke(principal, JoinLinkId.parse(link_id))


@join_links_router.post(
    "/preview",
    summary="What a join link offers, for whoever holds its secret",
    responses=_SECRET_RESPONSES,
)
async def preview_join_link(
    body: JoinLinkSecretBody, request: Request, accounts: Accounts
) -> JoinLinkPreviewBody:
    preview = await accounts.join_links.preview(
        SecretToken(body.secret.get_secret_value()), client_address(request)
    )
    return JoinLinkPreviewBody.of(preview)


@join_links_router.post(
    "/join",
    summary="Join a link's group with the signed-in account",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        **_SECRET_RESPONSES,
        409: problem_response_documentation(
            "`illegal_state_transition`: revoked, expired or used up (`details.state`); "
            "`resource_already_exists`: in the group already."
        ),
    },
)
async def join_through_link(
    body: JoinLinkSecretBody, request: Request, principal: CurrentPrincipal, accounts: Accounts
) -> JoinedBody:
    link = await accounts.join_links.join(
        principal, SecretToken(body.secret.get_secret_value()), client_address(request)
    )
    return JoinedBody(project_id=str(link.project_id))
