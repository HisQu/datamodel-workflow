"""FastAPI dependencies of the content routes, and their permission checks.

Module B checks no permissions itself; these routes ask module A first (architecture
§4.3). No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Final, Protocol

from fastapi import Depends, Request

from dmw.accounts import Action, Principal, Session
from dmw.api.composition.review_authority import ReviewAuthority
from dmw.api.content_negotiation import RequestLanguage, request_language
from dmw.api.content_reads import ContentReads
from dmw.api.problem_responses import problem_response_documentation, storage_low_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentSession,
)
from dmw.content.public.project import ItemLocation
from dmw.content.public.reviews import ReviewDecisionKind, SecondReviewerRequired
from dmw.content.public.services import PinAdmission
from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId

__all__ = [
    "CONTENT_READ_RESPONSES",
    "CONTENT_WRITE_RESPONSES",
    "Caller",
    "ContentCaller",
    "LibraryPins",
    "RequestLanguage",
    "content_caller",
    "pin_admission",
    "request_language",
]

CONTENT_READ_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    400: problem_response_documentation("`invalid_identifier` or `invalid_version_reference`."),
    404: problem_response_documentation("`resource_not_found`: corpus, version or document."),
}
CONTENT_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_READ_RESPONSES,
    409: problem_response_documentation(
        "`content_version_conflict`: the corpus has a newer version; read it and retry."
    ),
    413: problem_response_documentation("`content_limit_exceeded`."),
    422: problem_response_documentation(
        "`request_validation_failed`, `corpus_import_invalid` or "
        "`segmentation_configuration_invalid`."
    ),
}
CONTENT_IMPORT_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_WRITE_RESPONSES,
    507: storage_low_documentation(),
}


class LibraryPins(Protocol):
    """Module A's admission of library pins (JD-2), as the content admissions use it."""

    async def require_pinnable(
        self, principal: Principal, project_id: ProjectId, libraries: Iterable[ProjectId]
    ) -> None:
        """Return if the principal may pin each library into the project; otherwise
        raise `PERMISSION_DENIED`."""
        ...


def pin_admission(pins: LibraryPins, principal: Principal, project_id: ProjectId) -> PinAdmission:
    """What content asks before it writes edits that pin libraries anew or at another
    version into the project (JD-2): module A's `require_pinnable` for the principal. The
    HTTP routes and the MCP tool that propose or commit edits both give it."""

    async def admit(libraries: frozenset[ProjectId]) -> None:
        await pins.require_pinnable(principal, project_id, libraries)

    return admit


@dataclass(frozen=True, slots=True)
class ContentCaller(ContentReads):
    """Who calls, what they may do, and the content module they call. Who may review is
    `ReviewAuthority`'s answer; the caller only binds it to the request's principal."""

    review_authority: ReviewAuthority
    session: Session
    """The session the request came in, as it was read once: for a grant that reads it again
    (PRV-179), and for what only the installation's own load may ask."""

    def pin_admission(self, project_id: ProjectId) -> PinAdmission:
        """`pin_admission` for the caller."""
        return pin_admission(self.accounts.project_settings, self.principal, project_id)

    async def readable_change_set(self, change_set_id: str) -> tuple[ChangeSetId, ProjectId]:
        """The change set and its project, if the caller may read that project; otherwise
        `PERMISSION_DENIED`."""
        change_set = ChangeSetId.parse(change_set_id)
        _, collection = await self.content.project_change_sets.project_change_set(change_set)
        await self.require(Action.READ_PROJECT, collection.project_id)
        return change_set, collection.project_id

    async def require_check_request(self, change_set_id: str) -> ChangeSetId:
        """The change set, if the caller may run its checks again: who proposes changes in
        its project, or curates an item it touches, whose merge an unchecked head blocks
        (reviews.md R-3); otherwise `PERMISSION_DENIED`."""
        change_set, project_id = await self.readable_change_set(change_set_id)
        touched = await self.content.project_change_sets.touched_items(change_set)
        if not await self.coverage_of(project_id, touched):
            await self.require(Action.PROPOSE_CHANGE, project_id)
        return change_set

    async def require_corpus_curation(self, project_id: ProjectId, corpus_id: CollectionId) -> None:
        await self.review_authority.require_corpus_curation(self.principal, project_id, corpus_id)

    async def curates_corpus(self, project_id: ProjectId, corpus_id: CollectionId) -> bool:
        return await self.review_authority.curates_corpus(self.principal, project_id, corpus_id)

    async def require_corpus_import_binding(
        self, project_id: ProjectId, corpus_id: CollectionId
    ) -> None:
        await self.review_authority.require_corpus_import_binding(
            self.principal, project_id, corpus_id
        )

    async def merges_corpus_change(self, change_set_id: ChangeSetId) -> bool:
        return await self.review_authority.merges_corpus_change(self.principal, change_set_id)

    async def second_reviewer_required(self, project_id: ProjectId) -> SecondReviewerRequired:
        return await self.review_authority.second_reviewer_required(project_id)

    async def coverage_of(
        self, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> frozenset[ItemLocation]:
        return await self.review_authority.coverage_of(self.principal, project_id, items)

    async def own_work(
        self, project_id: ProjectId, change_set_id: ChangeSetId | None
    ) -> frozenset[ItemLocation]:
        return await self.review_authority.own_work(self.principal, project_id, change_set_id)

    async def covered_for_decision(
        self,
        project_id: ProjectId,
        touched: Sequence[ItemLocation],
        kind: ReviewDecisionKind,
        change_set_id: ChangeSetId | None,
    ) -> frozenset[ItemLocation]:
        return await self.review_authority.covered_for_decision(
            self.principal, project_id, touched, kind, change_set_id
        )

    async def curation_grants_for(
        self, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> tuple[str, ...]:
        return await self.review_authority.curation_grants_for(self.principal, project_id, items)


async def content_caller(
    request: Request, session: CurrentSession, accounts: Accounts
) -> ContentCaller:
    resources = application_resources(request)
    return ContentCaller(
        principal=session.authenticated.principal,
        accounts=accounts,
        content=resources.content,
        review_authority=resources.review_authority,
        session=session.authenticated.session,
    )


Caller = Annotated[ContentCaller, Depends(content_caller)]
