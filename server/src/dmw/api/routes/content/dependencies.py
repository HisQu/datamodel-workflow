"""FastAPI dependencies of the content routes, and their permission checks.

Module B checks no permissions itself; these routes ask module A first (architecture
§4.3). No `from __future__ import annotations`: FastAPI reads these annotations at runtime.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated, Final, Protocol

from fastapi import Depends, Request

from dmw.accounts import (
    Action,
    ItemKindName,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.api.content_negotiation import RequestLanguage, request_language
from dmw.api.content_reads import ContentReads
from dmw.api.merge_rules import second_reviewer_required
from dmw.api.problem_responses import problem_response_documentation, storage_low_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.content.public.corpus import CORPUS_CURATION_KIND
from dmw.content.public.project import ItemLocation
from dmw.content.public.reviews import ReviewDecisionKind, ReviewRefusal, SecondReviewerRequired
from dmw.content.public.services import PinAdmission
from dmw.kernel.config import ChangeKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId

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
    """Who calls, what they may do, and the content module they call."""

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
        (reviews.md R-3, built provisionally); otherwise `PERMISSION_DENIED`."""
        change_set, project_id = await self.readable_change_set(change_set_id)
        touched = await self.content.project_change_sets.touched_items(change_set)
        if not await self.coverage_of(project_id, touched):
            await self.require(Action.PROPOSE_CHANGE, project_id)
        return change_set

    async def require_corpus_curation(self, project_id: ProjectId, corpus_id: CollectionId) -> None:
        """Return if the caller curates the corpus (Q-30); otherwise `PERMISSION_DENIED`."""
        await self.accounts.access.require(
            self.principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def curates_corpus(self, project_id: ProjectId, corpus_id: CollectionId) -> bool:
        return await self.accounts.access.can(
            self.principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def merges_corpus_change(self, change_set_id: ChangeSetId) -> bool:
        """Whether the caller may merge this corpus change set alone: they curate its corpus,
        or they opened it, may propose changes in its project, and module A's rule for an
        author's own work counts it (`own_work_rule`; Johannes, 14 Dec, "Frictionless by
        default": "the people in the project are trusted ... curation is a necessary exactra
        setting for projects that don#T trust their memebers"). The Reviews page's merge and
        an import Run's merge both ask this."""
        record, corpus = await self.content.corpus_change_sets.corpus_change_set(change_set_id)
        project_id, corpus_id = corpus.project_id, corpus.collection_id
        if await self.curates_corpus(project_id, corpus_id):
            return True
        user = self.principal.user_id
        if record.opened_by != user or not await self.accounts.access.can(
            self.principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
        ):
            return False
        counts = await self.accounts.project_settings.own_work_rule(project_id)
        corpus_item = ItemId.parse(str(corpus_id))
        return counts(user, ChangeKind.CORPUS, ItemKindName(CORPUS_CURATION_KIND), corpus_item)

    async def second_reviewer_required(self, project_id: ProjectId) -> SecondReviewerRequired:
        """Whether an author's own coverage of an item whose change is of a class needs a
        curator other than the change set's authors (reviews.md R-2; ADR-0028-D1, D3): module
        A answers per author and item from the project's merge rules, their column, the
        member count and the item's other curators (ST-2). The caller has checked
        `read_project` in the project."""
        return await second_reviewer_required(self.accounts.project_settings, project_id)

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

    async def own_work(
        self, project_id: ProjectId, change_set_id: ChangeSetId | None
    ) -> frozenset[ItemLocation]:
        """The touched items the caller covers as an author of the change set without
        curating them: their own work, which the row of each item's class lets them merge
        themselves (ADR-0028 amendment of 14 Dec). Module B classes the items; module A
        answers for each. Nothing for a caller who may not propose changes here. Only a
        person's merge asks it: a review route's caller or the person whose answer a review
        step merges by."""
        if change_set_id is None:
            return frozenset()
        user = self.principal.user_id
        change_sets = self.content.project_change_sets
        if user not in await change_sets.authors(change_set_id) or not (
            await self.accounts.access.can(
                self.principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
            )
        ):
            return frozenset()
        own = await change_sets.own_work(change_set_id)
        if not own:
            return frozenset()
        counts = await self.accounts.project_settings.own_work_rule(project_id)
        return frozenset(
            item
            for item, kind in own.items()
            if counts(user, kind, ItemKindName(item.kind.value), item.item_id)
        )

    async def covered_for_decision(
        self,
        project_id: ProjectId,
        touched: Sequence[ItemLocation],
        kind: ReviewDecisionKind,
        change_set_id: ChangeSetId | None,
    ) -> frozenset[ItemLocation]:
        """The touched items the caller covers for a review decision of `kind`: what they
        curate, and for a merge also their own routine work in `change_set_id` (`own_work`),
        which no approval records; `PERMISSION_DENIED` if none. Scrapping a change set that
        touches nothing needs `propose_change` instead. The review routes and a Thread's
        review step both ask this (ADR-0026-D7)."""
        if not touched and kind is ReviewDecisionKind.SCRAP:
            await self.require(Action.PROPOSE_CHANGE, project_id)
            return frozenset()
        covered = await self.coverage_of(project_id, touched)
        if kind is ReviewDecisionKind.MERGE:
            own = await self.own_work(project_id, change_set_id)
            covered |= own.intersection(touched)
        if not covered:
            # The refusal the review's own decision serves (`review_actions`), so the web words it
            # as it words that one, not as a missing grant (audit C2).
            refusal = ReviewRefusal.CURATES_NONE
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not review change here: you curate none of the items it changes.",
                details={
                    "action": Action.REVIEW_CHANGE.value,
                    "resource_kind": "item",
                    "refusal": refusal.value,
                    "concern": refusal.concern.value,
                },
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
