"""Resolver authentication: HTML sign-in handoff, ordinary machine authentication."""

from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, Request, Response
from fastapi.responses import RedirectResponse

from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import Accounts, presented_session
from dmw.api.routes.data.browser_identifiers import prefers_html
from dmw.api.routes.data.dependencies import DataCaller, Knowledge
from dmw.kernel.errors import DmwError, ErrorCode


async def resolver_caller(
    request: Request, accounts: Accounts, knowledge: Knowledge
) -> DataCaller | Response:
    try:
        session = await presented_session(request, accounts)
    except DmwError as error:
        if error.code is ErrorCode.AUTHENTICATION_REQUIRED and prefers_html(
            request.headers.get("accept", "")
        ):
            target = quote(request.url.path, safe="")
            return RedirectResponse(
                f"/login?resolver_login={target}", status_code=303, headers={"Vary": "Accept"}
            )
        raise
    return DataCaller(
        principal=session.authenticated.principal,
        accounts=accounts,
        knowledge=knowledge,
        threads=application_resources(request).threads,
    )


ResolverCaller = Annotated[DataCaller | Response, Depends(resolver_caller)]
