"""Who may decide or merge a change set, and which items they cover: module A's rules applied
to module B's facts (reviews.md R-1 to R-3; ADR-0026-D7; ADR-0028). The one owner of that
answer on the server: the content routes ask it for their caller, module C's review step and
its people ports for an acting person. Module B checks no permissions and module A knows no
change sets, so this composition is where the two meet (architecture §4.3). The rules
themselves stay pure in module A (`accounts/domain/project_settings.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts import Action, ItemKindName, ItemResource, ProjectResource
from dmw.api.merge_rules import second_reviewer_required
from dmw.content.public.corpus import CORPUS_CURATION_KIND
from dmw.content.public.reviews import ReviewDecisionKind, ReviewRefusal
from dmw.kernel.config import ChangeKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts import AccountsModule, Principal
    from dmw.content import ContentModule
    from dmw.content.public.project import ItemLocation
    from dmw.content.public.reviews import SecondReviewerRequired
    from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId


@final
class ReviewAuthority:
    """The review-authority policy: curator coverage, own work under the merge rules, the
    corpus "merge alone" rule, the second-reviewer rule and the refusal. Each answer is for one
    `principal`, whom the caller has authenticated or found active."""

    __slots__ = ("_accounts", "_content")

    def __init__(self, accounts: AccountsModule, content: ContentModule) -> None:
        self._accounts = accounts
        self._content = content

    async def require_corpus_curation(
        self, principal: Principal, project_id: ProjectId, corpus_id: CollectionId
    ) -> None:
        """Return if the principal curates the corpus (Q-30); otherwise `PERMISSION_DENIED`."""
        await self._accounts.access.require(
            principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def curates_corpus(
        self, principal: Principal, project_id: ProjectId, corpus_id: CollectionId
    ) -> bool:
        """Whether the principal curates the corpus (Q-30)."""
        return await self._accounts.access.can(
            principal, Action.REVIEW_CHANGE, _corpus_resource(project_id, corpus_id)
        )

    async def merges_corpus_change(self, principal: Principal, change_set_id: ChangeSetId) -> bool:
        """Whether the principal may merge this corpus change set alone: they curate its corpus,
        or they opened it, may propose changes in its project, and module A's rule for an
        author's own work counts it (`own_work_rule`; Johannes, 14 Dec, "Frictionless by
        default": "the people in the project are trusted ... curation is a necessary exactra
        setting for projects that don#T trust their memebers"). The Reviews page's merge and
        an import Run's merge both ask this."""
        record, corpus = await self._content.corpus_change_sets.corpus_change_set(change_set_id)
        project_id, corpus_id = corpus.project_id, corpus.collection_id
        if await self.curates_corpus(principal, project_id, corpus_id):
            return True
        if record.opened_by != principal.user_id:
            return False
        return await self._own_corpus_work(principal, project_id, corpus_id)

    async def require_corpus_import_binding(
        self, principal: Principal, project_id: ProjectId, corpus_id: CollectionId
    ) -> None:
        """Return if the principal may bind a custom import Workflow to the corpus
        (rule.dmw-product-defaults): they curate it, or the corpus row of the merge rules lets
        them change it alone, as for merging their own import (`merges_corpus_change`).
        Otherwise `PERMISSION_DENIED`, as a corpus curator's refusal."""
        if not await self._own_corpus_work(principal, project_id, corpus_id):
            await self.require_corpus_curation(principal, project_id, corpus_id)

    async def maintains_source(
        self, principal: Principal, project_id: ProjectId, source_id: CollectionId
    ) -> bool:
        """Whether the principal moves the hosted source's `main` themselves (ADR-0022;
        rule.dmw-product-defaults): a project administrator or a curator of the project,
        as before, or, for every corpus that follows the source, a curator of that corpus or
        someone the corpus row of the merge rules lets change it alone. A source no corpus
        follows is judged as a corpus of its own. The Git host asks this per push."""
        if await self._curates_in_project(principal, project_id):
            return True
        fed = await self._content.source_connections.corpora_fed(source_id) or (source_id,)
        for corpus_id in fed:
            if not (
                await self.curates_corpus(principal, project_id, corpus_id)
                or await self._own_corpus_work(principal, project_id, corpus_id)
            ):
                return False
        return True

    async def _curates_in_project(self, principal: Principal, project_id: ProjectId) -> bool:
        """A project administrator or a curator of any item kind in the project (Q-122)."""
        if await self._accounts.access.can(
            principal, Action.MANAGE_CURATORS, ProjectResource(project_id)
        ):
            return True
        curators = await self._accounts.curators.kind_curators(project_id)
        return any(principal.user_id in users for users in curators.values())

    async def _own_corpus_work(
        self, principal: Principal, project_id: ProjectId, corpus_id: CollectionId
    ) -> bool:
        """Whether the principal, who may propose changes in the project, changes the corpus
        alone by module A's rule for an author's own work in the corpus row (`own_work_rule`)."""
        if not await self._accounts.access.can(
            principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
        ):
            return False
        counts = await self._accounts.project_settings.own_work_rule(project_id)
        corpus_item = ItemId.parse(str(corpus_id))
        return counts(
            principal.user_id, ChangeKind.CORPUS, ItemKindName(CORPUS_CURATION_KIND), corpus_item
        )

    async def second_reviewer_required(self, project_id: ProjectId) -> SecondReviewerRequired:
        """Whether an author's own coverage of an item whose change is of a class needs a
        curator other than the change set's authors (reviews.md R-2; ADR-0028-D1, D3): module
        A answers per author and item from the project's merge rules, their column, the
        member count and the item's other curators (ST-2). The caller has checked
        `read_project` in the project."""
        return await second_reviewer_required(self._accounts.project_settings, project_id)

    async def coverage_of(
        self, principal: Principal, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> frozenset[ItemLocation]:
        """The items the principal curates (FR-ACCESS-3). Module B names the item kinds;
        module A only compares them."""
        covered: set[ItemLocation] = set()
        for item in items:
            if await self._accounts.access.can(
                principal, Action.REVIEW_CHANGE, _item_resource(project_id, item)
            ):
                covered.add(item)
        return frozenset(covered)

    async def own_work(
        self, principal: Principal, project_id: ProjectId, change_set_id: ChangeSetId | None
    ) -> frozenset[ItemLocation]:
        """The touched items the principal covers as an author of the change set without
        curating them: their own work, which the row of each item's class lets them merge
        themselves (ADR-0028 amendment of 14 Dec). Module B classes the items; module A
        answers for each. Nothing for a principal who may not propose changes here. Only a
        person's merge asks it: a review route's caller or the person whose answer a review
        step merges by."""
        if change_set_id is None:
            return frozenset()
        user = principal.user_id
        change_sets = self._content.project_change_sets
        if user not in await change_sets.authors(change_set_id) or not (
            await self._accounts.access.can(
                principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
            )
        ):
            return frozenset()
        own = await change_sets.own_work(change_set_id)
        if not own:
            return frozenset()
        counts = await self._accounts.project_settings.own_work_rule(project_id)
        return frozenset(
            item
            for item, kind in own.items()
            if counts(user, kind, ItemKindName(item.kind.value), item.item_id)
        )

    async def covered_for_decision(
        self,
        principal: Principal,
        project_id: ProjectId,
        touched: Sequence[ItemLocation],
        kind: ReviewDecisionKind,
        change_set_id: ChangeSetId | None,
    ) -> frozenset[ItemLocation]:
        """The touched items the principal covers for a review decision of `kind`: what they
        curate, and for a merge also their own routine work in `change_set_id` (`own_work`),
        which no approval records; `PERMISSION_DENIED` if none. Scrapping a change set that
        touches nothing needs `propose_change` instead. The review routes and a Thread's
        review step both ask this (ADR-0026-D7)."""
        if not touched and kind is ReviewDecisionKind.SCRAP:
            await self._accounts.access.require(
                principal, Action.PROPOSE_CHANGE, ProjectResource(project_id)
            )
            return frozenset()
        covered = await self.coverage_of(principal, project_id, touched)
        if kind is ReviewDecisionKind.MERGE:
            own = await self.own_work(principal, project_id, change_set_id)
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
        self, principal: Principal, project_id: ProjectId, items: Sequence[ItemLocation]
    ) -> tuple[str, ...]:
        """What covers any of `items` for the principal now, for a review decision to keep
        (Q-67): their curator assignments' IDs and their groups' curation."""
        grants: set[str] = set()
        for item in items:
            covering = await self._accounts.access.covering_grants(
                principal, _item_resource(project_id, item)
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
