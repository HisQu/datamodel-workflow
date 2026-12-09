"""`threads_html_pages`: the HTML pages tool turns rendered (value kind `html_page`), kept
for people to read later (processes.md P-7).

The `step_output` entry is the record of the output and names the page by SHA-256; this
collection keeps the page the connector uploaded, which the server would otherwise delete
once the result is recorded, with what a list of pages needs without reading logs: the
project, the model version the turn read, the Workflow it ran in and the Thread's subject.
One document per output entry, so a result recorded twice keeps one page.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.persistence.thread_records import run_scope_query

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection, InsertOutcome
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.run_scope import RunScope

HTML_PAGES_COLLECTION_NAME: Final = "threads_html_pages"
MAXIMUM_HTML_PAGE_BYTES: Final = 12 * 1024 * 1024
"""A page is kept as one document, below MongoDB's limit of 16 MiB a document."""
_LISTED_FIELDS: Final = (
    "project_id",
    "thread_id",
    "entry_number",
    "output",
    "title",
    "content_version",
    "workflow",
    "subject",
    "sha256",
    "size_bytes",
    "recorded_at",
)


@dataclass(frozen=True, slots=True, kw_only=True)
class HtmlPageListing:
    """One kept page, without its HTML."""

    project_id: ProjectId
    thread_id: ThreadId
    entry_number: int
    """The `step_output` entry that names the page."""
    output: str
    title: str
    content_version: str
    """The project content version the turn read (`versions_used`)."""
    workflow: str | None
    """The Workflow version the Thread ran, if any."""
    sha256: str
    size_bytes: int
    recorded_at: datetime
    subject: str | None = None
    """The document or segment the turn's Thread worked on (`versions_used`), if any: a
    page of one document, such as a project's presentation of it."""


@dataclass(frozen=True, slots=True, kw_only=True)
class HtmlPageFilter:
    """Which pages a list keeps: each field given keeps only the pages recorded with that
    model version, Workflow version or output, or about any version of `document`."""

    content_version: str | None = None
    workflow: str | None = None
    output: str | None = None
    document: str | None = None
    """An item ID; a version reference starts with it and `@`."""


@dataclass(frozen=True, slots=True)
class KeptHtmlPage:
    listing: HtmlPageListing
    html: str


class StoredHtmlPage(StoredDocument):
    key: str = Field(alias="_id")
    """`<thread id>#<entry number>`: the output entry."""
    project_id: uuid.UUID
    thread_id: uuid.UUID
    entry_number: int
    output: str
    title: str
    content_version: str
    workflow: str | None
    sha256: str
    size_bytes: int
    recorded_at: datetime
    subject: str | None = None
    html: str = ""
    """Left out of a list's projection."""

    @classmethod
    def of(cls, page: KeptHtmlPage) -> StoredHtmlPage:
        listing = page.listing
        return cls(
            key=_key(listing.thread_id, listing.entry_number),
            project_id=listing.project_id.value,
            thread_id=listing.thread_id.value,
            entry_number=listing.entry_number,
            output=listing.output,
            title=listing.title,
            content_version=listing.content_version,
            workflow=listing.workflow,
            sha256=listing.sha256,
            size_bytes=listing.size_bytes,
            recorded_at=listing.recorded_at,
            subject=listing.subject,
            html=page.html,
        )

    def listing(self) -> HtmlPageListing:
        return HtmlPageListing(
            project_id=ProjectId(self.project_id),
            thread_id=ThreadId(self.thread_id),
            entry_number=self.entry_number,
            output=self.output,
            title=self.title,
            content_version=self.content_version,
            workflow=self.workflow,
            sha256=self.sha256,
            size_bytes=self.size_bytes,
            recorded_at=self.recorded_at,
            subject=self.subject,
        )


@final
class HtmlPageRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            HTML_PAGES_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="project_version_newest",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("content_version", SortDirection.ASCENDING),
                        ("recorded_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    name="project_subject_newest",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("subject", SortDirection.ASCENDING),
                        ("recorded_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    name="project_newest",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("recorded_at", SortDirection.DESCENDING),
                    ),
                ),
            ]
        )

    async def keep(self, page: KeptHtmlPage) -> InsertOutcome:
        """Keep a page; a second call for the same entry keeps the first."""
        return await self._collection.insert_one(StoredHtmlPage.of(page).to_document())

    async def newest(
        self, project_id: ProjectId, filters: HtmlPageFilter, *, runs: RunScope, limit: int
    ) -> list[HtmlPageListing]:
        """The project's pages of the Runs `runs` covers that `filters` keeps, newest first."""
        fields = {
            "content_version": filters.content_version,
            "workflow": filters.workflow,
            "output": filters.output,
        }
        query: dict[str, object] = {
            "project_id": project_id.value,
            **{field: value for field, value in fields.items() if value is not None},
        }
        if filters.document is not None:
            query["subject"] = {"$regex": f"^{re.escape(filters.document)}@"}
        found = await self._collection.find_many(
            {"$and": [query, run_scope_query(runs, run_field="thread_id")]},
            sort=(("recorded_at", SortDirection.DESCENDING), ("_id", SortDirection.DESCENDING)),
            limit=limit,
            fields=_LISTED_FIELDS,
        )
        return [StoredHtmlPage.from_document(document).listing() for document in found]

    async def find(self, thread_id: ThreadId, entry_number: int) -> KeptHtmlPage | None:
        found = await self._collection.find_one({"_id": _key(thread_id, entry_number)})
        if found is None:
            return None
        stored = StoredHtmlPage.from_document(found)
        return KeptHtmlPage(listing=stored.listing(), html=stored.html)


def _key(thread_id: ThreadId, entry_number: int) -> str:
    return f"{thread_id}#{entry_number}"
