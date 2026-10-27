"""Each signed-in user's own guided connector setup state (onboarding.md OB-2).

Only the stored part: whether the person met the guide and whether they put it away. How
far the setup got is derived from `GET /connectors` and `GET /connectors/server-address`.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime

from fastapi import APIRouter

from dmw.accounts import ConnectorSetupGuide, ConnectorSetupGuideEvent, ConnectorSetupGuideState
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.responses import ResponseBody

connector_setup_router = APIRouter(prefix="/accounts/connector-setup", tags=["accounts"])

_EVENT_RESPONSES: dict[int | str, dict[str, object]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    409: problem_response_documentation(
        "`illegal_state_transition`: the guide is not in a state that allows it."
    ),
}


class ConnectorSetupGuideBody(ResponseBody):
    state: ConnectorSetupGuideState
    changed_at: datetime | None

    @classmethod
    def of(cls, guide: ConnectorSetupGuide) -> "ConnectorSetupGuideBody":
        return cls(state=guide.state, changed_at=guide.changed_at)


@connector_setup_router.get(
    "", summary="Your connector setup guide's state", responses=AUTHENTICATED_ROUTE_RESPONSES
)
async def read_connector_setup_guide(
    principal: CurrentPrincipal, accounts: Accounts
) -> ConnectorSetupGuideBody:
    return ConnectorSetupGuideBody.of(await accounts.connector_setup_guide.read(principal))


@connector_setup_router.post(
    "/introduce",
    summary="The guide opened for the first time: not_introduced → active",
    responses=_EVENT_RESPONSES,
)
async def introduce_connector_setup_guide(
    principal: CurrentPrincipal, accounts: Accounts
) -> ConnectorSetupGuideBody:
    return await _apply(principal, accounts, ConnectorSetupGuideEvent.INTRODUCE)


@connector_setup_router.post(
    "/dismiss",
    summary="Put the guide away (Not now): not_introduced or active → dismissed",
    responses=_EVENT_RESPONSES,
)
async def dismiss_connector_setup_guide(
    principal: CurrentPrincipal, accounts: Accounts
) -> ConnectorSetupGuideBody:
    return await _apply(principal, accounts, ConnectorSetupGuideEvent.DISMISS)


@connector_setup_router.post(
    "/resume",
    summary="Bring the guide back: dismissed → active",
    responses=_EVENT_RESPONSES,
)
async def resume_connector_setup_guide(
    principal: CurrentPrincipal, accounts: Accounts
) -> ConnectorSetupGuideBody:
    return await _apply(principal, accounts, ConnectorSetupGuideEvent.RESUME)


async def _apply(
    principal: CurrentPrincipal, accounts: Accounts, event: ConnectorSetupGuideEvent
) -> ConnectorSetupGuideBody:
    return ConnectorSetupGuideBody.of(await accounts.connector_setup_guide.apply(principal, event))
