"""HTTP routes of the HTML pages tool turns rendered (value kind `html_page`, processes.md
P-7): a project's pages, newest first, and one page.

A page is a tool's work, so the browser runs it only sandboxed: its own content policy
puts it in a unique origin that may run its inline scripts and styles and load nothing,
and only this app may frame it. The web app opens it from the output entry of its Run, in a
tab of its own, where the same policy holds. No `from __future__ import annotations`: FastAPI
reads route annotations at runtime.
"""

from datetime import datetime
from typing import Annotated, Final, Self

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action
from dmw.api.routes.threads.dependencies import THREAD_RESPONSES, Caller
from dmw.kernel.ids import ItemId, ProjectId, ThreadId
from dmw.threads import HtmlPageFilter, HtmlPageListing

DEFAULT_PAGE: Final = 20
HTML_PAGE_CONTENT_SECURITY_POLICY: Final = (
    "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'self'"
)
"""Unique origin, inline scripts and styles only, no requests, framed only by the app."""

html_pages_router = APIRouter(tags=["threads"])


class HtmlPageBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    thread_id: str
    entry_number: int
    """The `step_output` entry that names the page."""
    output: str
    title: str
    content_version: str
    """The project content version the tool turn read."""
    workflow: str | None
    subject: str | None
    """The document or segment the page's Thread worked on, if any."""
    sha256: str
    size_bytes: int
    recorded_at: datetime

    @classmethod
    def of(cls, listing: HtmlPageListing) -> Self:
        return cls(
            thread_id=str(listing.thread_id),
            entry_number=listing.entry_number,
            output=listing.output,
            title=listing.title,
            content_version=listing.content_version,
            workflow=listing.workflow,
            subject=listing.subject,
            sha256=listing.sha256,
            size_bytes=listing.size_bytes,
            recorded_at=listing.recorded_at,
        )


@html_pages_router.get(
    "/projects/{project_id}/html-pages",
    summary="The HTML pages the project's tool turns rendered, newest first",
    responses=THREAD_RESPONSES,
)
async def list_html_pages(  # noqa: PLR0913, PLR0917 - path, four filters, page size, caller
    project_id: str,
    caller: Caller,
    content_version: Annotated[str | None, Query(min_length=3, max_length=200)] = None,
    workflow: Annotated[
        str | None,
        Query(
            min_length=3,
            max_length=200,
            description="Only pages a Thread of this Workflow version made.",
        ),
    ] = None,
    output: Annotated[
        str | None,
        Query(min_length=1, max_length=100, description="Only pages of this tool output."),
    ] = None,
    document: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Only pages whose Thread worked on a version of this document (item ID).",
        ),
    ] = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE,
) -> list[HtmlPageBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    listings = await caller.threads.reads.html_pages(
        project,
        HtmlPageFilter(
            content_version=content_version,
            workflow=workflow,
            output=output,
            document=str(ItemId.parse(document)) if document is not None else None,
        ),
        reader=caller.principal.user_id,
        limit=limit,
    )
    return [HtmlPageBody.of(listing) for listing in listings]


@html_pages_router.get(
    "/threads/{thread_id}/entries/{entry_number}/html-page",
    summary="The HTML page an output entry names, shown under its own sandboxing policy",
    responses={
        **THREAD_RESPONSES,
        200: {"description": "The page.", "content": {"text/html": {}}},
    },
    response_class=Response,
)
async def read_html_page(thread_id: str, entry_number: int, caller: Caller) -> Response:
    thread = await caller.thread(ThreadId.parse(thread_id), Action.READ_PROJECT)
    page = await caller.threads.reads.html_page(thread.thread_id, entry_number)
    return Response(
        content=page.html.encode(),
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Security-Policy": HTML_PAGE_CONTENT_SECURITY_POLICY,
            "X-Frame-Options": "SAMEORIGIN",
            "Cache-Control": "private, no-cache",
            "ETag": f'"{page.listing.sha256}"',
        },
    )
