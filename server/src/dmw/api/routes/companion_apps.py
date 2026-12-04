"""Captures from companion apps' save gateways (companion-proposals.md CP-3).

`POST /api/companion-apps/{app_id}/captures` takes one `dmw-companion-capture/1` with the
app's service token. The answer means "proposal recorded", not "accepted". Built
provisionally, awaiting acceptance.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Header, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import Accounts
from dmw.data import CompanionCapture
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

companion_apps_router = APIRouter(prefix="/companion-apps", tags=["companion apps"])

_BEARER: Final = "bearer"


class CaptureBody(CompanionCapture):
    """JSON represents a timestamp as text and an ordered tuple as an array."""

    captured_at: Annotated[AwareDatetime, Field(strict=False)]
    updates: Annotated[tuple[str, ...], Field(strict=False, min_length=1)]


class CaptureRecordedBody(BaseModel):
    """What the gateway passes back to the browser."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: str
    state: str
    route: str
    delivered: bool


@companion_apps_router.post(
    "/{app_id}/captures",
    summary="Record a companion app's save as a proposal (service token)",
    status_code=HTTPStatus.ACCEPTED,
    responses={
        401: problem_response_documentation("`authentication_required`: no or a wrong token."),
        403: problem_response_documentation(
            "`permission_denied`: the person is not linked, not active or not a member."
        ),
        409: problem_response_documentation("`capture_conflict`: same capture ID, other bytes."),
        422: problem_response_documentation(
            "`companion_edit_unsupported` with its reason, or `companion_publication_unknown`."
        ),
    },
)
async def record_capture(
    app_id: str,
    capture: CaptureBody,
    request: Request,
    accounts: Accounts,
    authorization: Annotated[str | None, Header()] = None,
) -> CaptureRecordedBody:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != _BEARER or not token.strip():
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED,
            "Send the companion app's service token as 'Authorization: Bearer <token>'.",
        )
    proposals = application_resources(request).companion_proposals
    if proposals is None:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "Companion proposals are not set up.")
    # `accounts` makes sure module A's storage is ready before the token is checked.
    del accounts
    submitted = await proposals.submit(app_id, token.strip(), capture)
    proposal = submitted.admission.proposal
    return CaptureRecordedBody(
        proposal_id=proposal.proposal_id,
        state=submitted.admission.state.value,
        route=proposal.route,
        delivered=submitted.delivered,
    )
