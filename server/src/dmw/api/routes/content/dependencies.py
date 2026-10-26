"""FastAPI dependencies of the content routes, and their permission checks.

Module B checks no permissions itself; these routes ask module A first (architecture
§4.3). No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Final, Protocol

from fastapi import Depends, Request

from dmw.accounts import (
    AccountsModule,
    Action,
    ItemKindName,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.content import ContentModule
from dmw.content.public.corpus import CORPUS_CURATION_KIND
from dmw.content.public.project import ItemEdit, ItemLocation
from dmw.content.public.services import ProjectChangeSetService
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId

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


async def require_pinnable_libraries(
    pins: LibraryPins,
    change_sets: ProjectChangeSetService,
    principal: Principal,
    target: ProjectId | ChangeSetId,
    edits: Sequence[ItemEdit],
) -> None:
    """Return if the principal may pin every library the edits pin anew, or at another
    version, into the project a proposal (`target` a project) or a commit (a change set)
    writes (JD-2); otherwise `PERMISSION_DENIED`. A pin the edits keep is not checked
    again. The HTTP routes and the MCP tool that propose or commit edits both admit so."""
    if isinstance(target, ChangeSetId):
        _, collection = await change_sets.project_change_set(target)
        project_id = collection.project_id
        libraries = await change_sets.pins_committed(target, edits)
    else:
        project_id = target
        libraries = await change_sets.pins_proposed(target, edits)
    if libraries:
        await pins.require_pinnable(principal, project_id, libraries)


@dataclass(frozen=True, slots=True)
class ContentCaller:
    """Who calls, what they may do, and the content module they call."""

    principal: Principal
    accounts: AccountsModule
    content: ContentModule

    async def require(self, action: Action, project_id: ProjectId) -> None:
        """Return if permitted in the project; otherwise `PERMISSION_DENIED`."""
        await self.accounts.access.require(self.principal, action, ProjectResource(project_id))

    async def require_pinnable_libraries(
        self, target: ProjectId | ChangeSetId, edits: Sequence[ItemEdit]
    ) -> None:
        """`require_pinnable_libraries` for the caller."""
        await require_pinnable_libraries(
            self.accounts.project_settings,
            self.content.project_change_sets,
            self.principal,
            target,
            edits,
        )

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
        R-2): module A answers from the project's rule and its member count (ST-2). The
        caller has checked `read_project` in the project."""
        return await self.accounts.project_settings.executable_items_need_second_reviewer(
            project_id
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

    async def curation_grants_for(
        self, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> tuple[str, ...]:
        """The IDs of the caller's curator assignments that cover any of `items` now, for
        a review decision to keep (Q-67)."""
        grants: set[str] = set()
        for item in items:
            assignments = await self.accounts.access.covering_assignments(
                self.principal, _item_resource(project_id, item)
            )
            grants.update(str(assignment) for assignment in assignments)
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
