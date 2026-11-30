"""Resolver authentication: HTML sign-in handoff, ordinary machine authentication."""

from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, Request, Response
from fastapi.responses import RedirectResponse

from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import Accounts, entry_session, presented_session
from dmw.api.routes.data.browser_identifiers import prefers_html
from dmw.api.routes.data.dependencies import DataCaller, Knowledge


async def resolver_caller(
    request: Request, accounts: Accounts, knowledge: Knowledge
) -> DataCaller | Response:
    """The caller of an issued IRI. A browser page (HTML) may open one on its own, from
    elsewhere: naming no session of its own, it goes to the sign-in page, which asks before it
    continues as the account signed in there; naming another session than the cookie's, it is
    refused. Every other caller authenticates as for any API request."""
    if prefers_html(request.headers.get("accept", "")):
        session = await entry_session(request, accounts)
        if session is None:
            target = quote(request.url.path, safe="")
            return RedirectResponse(
                f"/login?resolver_login={target}", status_code=303, headers={"Vary": "Accept"}
            )
    else:
        session = await presented_session(request, accounts)
    return DataCaller(
        principal=session.authenticated.principal,
        accounts=accounts,
        knowledge=knowledge,
        threads=application_resources(request).threads,
    )


ResolverCaller = Annotated[DataCaller | Response, Depends(resolver_caller)]
