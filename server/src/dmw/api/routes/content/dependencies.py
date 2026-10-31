"""FastAPI dependencies of the content routes, and their permission checks.

Module B checks no permissions itself; these routes ask module A first (architecture
§4.3). No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Final, Protocol

from fastapi import Depends, Header, Request

from dmw.accounts import (
    AccountsModule,
    Action,
    ItemKindName,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.api.content_negotiation import preferred_language
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.content import ContentModule
from dmw.content.public.corpus import CORPUS_CURATION_KIND
from dmw.content.public.project import ItemLocation
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.public.services import PinAdmission
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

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
class ContentCaller:
    """Who calls, what they may do, and the content module they call."""

    principal: Principal
    accounts: AccountsModule
    content: ContentModule

    async def require(self, action: Action, project_id: ProjectId) -> None:
        """Return if permitted in the project; otherwise `PERMISSION_DENIED`."""
        await self.accounts.access.require(self.principal, action, ProjectResource(project_id))

    async def require_readable_item(self, reference: VersionRef) -> None:
        """Return if the caller may read this item version: they read its project, or a
        project they may read that may name it, through a library version its `main` pins
        (JD-2: what is pinned into a project is visible to its members). A project listed
        but not readable, such as the DMW core for a member who is no administrator (F62),
        names nothing for them. Otherwise `PERMISSION_DENIED`, as for its project."""
        record = await self.content.project_content.collection_of_item(reference.item_id)
        resource = ProjectResource(record.project_id)
        access = self.accounts.access
        if await access.can(self.principal, Action.READ_PROJECT, resource):
            return
        libraries = self.content.project_libraries
        for project in await self.accounts.projects.list_visible(self.principal):
            if project.id == record.project_id or not await access.can(
                self.principal, Action.READ_PROJECT, ProjectResource(project.id)
            ):
                continue
            if await libraries.may_reference(project.id, reference):
                return
        await self.accounts.access.require(self.principal, Action.READ_PROJECT, resource)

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

    async def model_version(
        self, project_id: ProjectId, commit: str | None
    ) -> CollectionVersionRef:
        """The project's model version with this commit ID, or its latest without one;
        `RESOURCE_NOT_FOUND` if the project content has no such commit."""
        project_content = self.content.project_content
        if commit is None:
            return await project_content.latest_version(project_id)
        record = await project_content.project_content(project_id)
        resolved = await self.content.collection_versions.resolve_version(
            record.collection_id, GitObjectId.parse(commit)
        )
        return resolved.reference

    async def require_corpus_curation(self, project_id: ProjectId, corpus_id: CollectionId) -> None:
        """Return if the caller curates the corpus (Q-30); otherwise `PERMISSION_DENIED`."""
        await self.accounts.access.require(
            self.principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def curates_corpus(self, project_id: ProjectId, corpus_id: CollectionId) -> bool:
        return await self.accounts.access.can(
            self.principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def second_reviewer_required(self, project_id: ProjectId) -> bool:
        """Whether executable items need a curator other than their author (reviews.md
        R-2): module A answers from the project's rule, its member count and who decides
        (ST-2). The caller has checked `read_project` in the project."""
        return await self.accounts.project_settings.executable_items_need_second_reviewer(
            project_id, self.principal.user_id
        )

    async def coverage_of(
        self, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> frozenset[ItemLocation]:
        """The items the caller curates (FR-ACCESS-3). Module B names the item kinds;
        module A only compares them."""
        covered: set[ItemLocation] = set()
        for item in items:
            if await self.accounts.access.can(
                self.principal, Action.REVIEW_CHANGE, _item_resource(project_id, item)
            ):
                covered.add(item)
        return frozenset(covered)

    async def covered_for_decision(
        self,
        project_id: ProjectId,
        touched: Sequence[ItemLocation],
        kind: ReviewDecisionKind,
    ) -> frozenset[ItemLocation]:
        """The touched items the caller curates, for a review decision of `kind`;
        `PERMISSION_DENIED` if none. Scrapping a change set that touches nothing needs
        `propose_change` instead. The review routes and a Thread's review step both ask
        this (ADR-0026-D7)."""
        if not touched and kind is ReviewDecisionKind.SCRAP:
            await self.require(Action.PROPOSE_CHANGE, project_id)
            return frozenset()
        covered = await self.coverage_of(project_id, touched)
        if not covered:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not review change here: you curate none of the items it changes.",
                details={"action": Action.REVIEW_CHANGE.value, "resource_kind": "item"},
            )
        return covered

    async def curation_grants_for(
        self, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> tuple[str, ...]:
        """What covers any of `items` for the caller now, for a review decision to keep
        (Q-67): their curator assignments' IDs and their groups' curation."""
        grants: set[str] = set()
        for item in items:
            covering = await self.accounts.access.covering_grants(
                self.principal, _item_resource(project_id, item)
            )
            grants.update(str(grant) for grant in covering)
        return tuple(sorted(grants))


def _corpus_resource(project_id: ProjectId, corpus_id: CollectionId) -> ItemResource:
    """A corpus as module A sees it: an item of kind `corpus` with the collection's ID."""
    return ItemResource(
        project_id=project_id,
        item_kind=ItemKindName(CORPUS_CURATION_KIND),
        item_id=ItemId.parse(str(corpus_id)),
    )


def _item_resource(project_id: ProjectId, item: ItemLocation) -> ItemResource:
    return ItemResource(
        project_id=project_id, item_kind=ItemKindName(item.kind.value), item_id=item.item_id
    )


async def content_caller(
    request: Request, principal: CurrentPrincipal, accounts: Accounts
) -> ContentCaller:
    return ContentCaller(
        principal=principal, accounts=accounts, content=application_resources(request).content
    )


Caller = Annotated[ContentCaller, Depends(content_caller)]


def request_language(accept_language: Annotated[str | None, Header()] = None) -> str | None:
    """The person's language, as the request's `Accept-Language` asks for it first: what a
    content read gives names and descriptions in (processes.md P-21)."""
    return preferred_language(accept_language)


RequestLanguage = Annotated[str | None, Depends(request_language)]
