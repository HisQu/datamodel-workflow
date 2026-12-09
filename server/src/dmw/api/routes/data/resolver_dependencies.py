"""Resolver authentication: HTML sign-in handoff, ordinary machine authentication."""

from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, Request, Response
from fastapi.responses import RedirectResponse

from dmw.api.browser_sessions import Door, Turned, enter
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import Accounts
from dmw.api.routes.data.browser_identifiers import prefers_html
from dmw.api.routes.data.dependencies import DataCaller, Knowledge


async def resolver_caller(
    request: Request, accounts: Accounts, knowledge: Knowledge
) -> DataCaller | Response:
    """The caller of an issued IRI. A browser page (HTML) is a browser entry: it may be opened
    from elsewhere, and then goes to the sign-in page (the browser-session table); every other
    caller is an API request."""
    html = prefers_html(request.headers.get("accept", ""))
    entered = await enter(request, accounts, Door.BROWSER_ENTRY if html else Door.API)
    if isinstance(entered, Turned):
        if entered.to_sign_in_page:
            target = quote(request.url.path, safe="")
            return RedirectResponse(
                f"/login?resolver_login={target}", status_code=303, headers={"Vary": "Accept"}
            )
        raise entered.refusal()
    return DataCaller(
        principal=entered.authenticated.principal,
        accounts=accounts,
        knowledge=knowledge,
        threads=application_resources(request).threads,
        content=application_resources(request).content,
    )


ResolverCaller = Annotated[DataCaller | Response, Depends(resolver_caller)]
