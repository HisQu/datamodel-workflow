"""Requests for access (GS-8): ask for a permission one lacks where its refusal says so, see
one's own requests, and, for whoever may grant one, the waiting requests with the groups that
would grant each.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from http import HTTPStatus
from typing import Final, Self

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    REASON_MAXIMUM_LENGTH,
    AccessRequest,
    AccessRequestId,
    AccessRequestState,
    DecidableRequest,
    Grant,
    GroupId,
    RequestReason,
    WaitingScope,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import ProjectId

access_requests_router = APIRouter(prefix="/accounts/access-requests", tags=["accounts"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    403: problem_response_documentation(
        "`permission_denied`: requests are switched off (`reason` `access_requests_off`), or "
        "the group isn't one this person may grant the request through (`not_offered`)."
    ),
    404: problem_response_documentation("`resource_not_found`: request or project."),
    409: problem_response_documentation(
        "`resource_already_exists`: the same request is waiting already; "
        "`illegal_state_transition`: the request was decided, withdrawn or expired meanwhile."
    ),
    422: problem_response_documentation(
        "`invalid_value`: a permission already held, one asked in the wrong scope, one beyond "
        "View in a project one can't read, or one nobody here can grant."
    ),
}


class AskBody(RequestBody):
    project_id: str | None = Field(
        description="The project the permission is asked in; null for an installation one."
    )
    needs: str = Field(
        description="The permission, as a refusal's remedy names it: `view`, `propose`, or "
        "`curate:<item kind>`."
    )
    reason: str = Field(
        default="", max_length=REASON_MAXIMUM_LENGTH, description="Why, in a few words."
    )


class GrantThroughBody(RequestBody):
    group_id: str = Field(description="One of the groups the request offers this person.")


class AccessRequestBody(ResponseBody):
    id: str
    project_id: str | None
    needs: str
    reason: str
    state: AccessRequestState = Field(description="As observed now: expired once past expiry.")
    requested_at: datetime
    expires_at: datetime
    decided_at: datetime | None

    @classmethod
    def of(cls, request: AccessRequest, now: datetime) -> Self:
        return cls(
            id=str(request.id),
            project_id=None if request.project_id is None else str(request.project_id),
            needs=str(request.grant),
            reason=request.reason.text,
            state=request.observed_state(now),
            requested_at=request.requested_at,
            expires_at=request.expires_at,
            decided_at=request.decided_at,
        )


class ScopedNeedBody(ResponseBody):
    project_id: str | None = Field(description="Where it is given; null at the installation.")
    needs: str


class OfferBody(ResponseBody):
    group_id: str
    name: str
    adds: list[ScopedNeedBody] = Field(description="Everything joining the group gives them.")


class DecidableRequestBody(ResponseBody):
    request: AccessRequestBody
    requester_id: str
    requester_name: str
    offers: list[OfferBody] = Field(
        description="The groups this person may grant it through, the one that adds least first."
    )

    @classmethod
    def of(cls, decidable: DecidableRequest, now: datetime) -> Self:
        return cls(
            request=AccessRequestBody.of(decidable.request, now),
            requester_id=str(decidable.request.requester),
            requester_name=decidable.requester_name,
            offers=[
                OfferBody(
                    group_id=str(offer.group_id),
                    name=decidable.group_names[offer.group_id],
                    adds=sorted(
                        (
                            ScopedNeedBody(
                                project_id=None
                                if scoped.project_id is None
                                else str(scoped.project_id),
                                needs=str(scoped.grant),
                            )
                            for scoped in offer.adds
                        ),
                        key=lambda added: (added.project_id or "", added.needs),
                    ),
                )
                for offer in decidable.offers
            ],
        )


def _project_id(text: str | None) -> ProjectId | None:
    return None if text is None else ProjectId.parse(text)


@access_requests_router.post(
    "",
    summary="Ask for a permission one lacks",
    status_code=HTTPStatus.CREATED,
    responses=_RESPONSES,
)
async def ask_for_access(
    body: AskBody, principal: CurrentPrincipal, accounts: Accounts
) -> AccessRequestBody:
    request = await accounts.access_requests.ask(
        principal,
        _project_id(body.project_id),
        Grant.parse(body.needs),
        RequestReason(body.reason.strip()),
    )
    return AccessRequestBody.of(request, accounts.clock.now())


@access_requests_router.get(
    "/mine", summary="One's own latest requests, newest first", responses=_RESPONSES
)
async def list_own_requests(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[AccessRequestBody]:
    now = accounts.clock.now()
    return [
        AccessRequestBody.of(request, now)
        for request in await accounts.access_requests.own(principal)
    ]


@access_requests_router.get(
    "/to-decide",
    summary="The waiting requests in a project, or at the installation, that one may grant",
    responses=_RESPONSES,
)
async def list_requests_to_decide(
    principal: CurrentPrincipal, accounts: Accounts, project_id: str | None = None
) -> list[DecidableRequestBody]:
    now = accounts.clock.now()
    decidable = await accounts.access_requests.decidable(principal, _project_id(project_id))
    return [DecidableRequestBody.of(request, now) for request in decidable]


class WaitingScopeBody(ResponseBody):
    project_id: str | None = Field(description="The project; null for the installation.")
    project_name: str | None = Field(description="Its name; null for the installation.")
    waiting: int = Field(description="How many requests there this person may grant.")

    @classmethod
    def of(cls, scope: WaitingScope) -> Self:
        return cls(
            project_id=None if scope.project_id is None else str(scope.project_id),
            project_name=scope.project_name,
            waiting=scope.waiting,
        )


@access_requests_router.get(
    "/waiting",
    summary="Where requests one may grant wait: each project one can open, and the "
    "installation, with how many; the scope with the oldest request first",
    responses=_RESPONSES,
)
async def list_waiting_scopes(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[WaitingScopeBody]:
    return [
        WaitingScopeBody.of(scope)
        for scope in await accounts.access_requests.waiting_scopes(principal)
    ]


@access_requests_router.post(
    "/{request_id}/grant",
    summary="Grant a request by putting the person into one of the groups it offers",
    responses=_RESPONSES,
)
async def grant_request(
    request_id: str, body: GrantThroughBody, principal: CurrentPrincipal, accounts: Accounts
) -> AccessRequestBody:
    request = await accounts.access_requests.grant(
        principal, AccessRequestId.parse(request_id), GroupId.parse(body.group_id)
    )
    return AccessRequestBody.of(request, accounts.clock.now())


@access_requests_router.post(
    "/{request_id}/decline", summary="Turn a request down", responses=_RESPONSES
)
async def decline_request(
    request_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> AccessRequestBody:
    request = await accounts.access_requests.decline(principal, AccessRequestId.parse(request_id))
    return AccessRequestBody.of(request, accounts.clock.now())


@access_requests_router.post(
    "/{request_id}/withdraw", summary="Take one's own request back", responses=_RESPONSES
)
async def withdraw_request(
    request_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> AccessRequestBody:
    request = await accounts.access_requests.withdraw(principal, AccessRequestId.parse(request_id))
    return AccessRequestBody.of(request, accounts.clock.now())
