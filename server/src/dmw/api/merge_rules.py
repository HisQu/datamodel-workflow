"""Module A's self-merge fact in module B's terms, for the content routes and the MCP tools
alike (ADR-0028-D1, D3; accounts.md ST-2; reviews.md R-2)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from dmw.accounts import ItemKindName

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.public.reviews import SecondReviewerRequired
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.ids import ItemId, ProjectId, UserId


class MergeRules(Protocol):
    """Module A's self-merge fact, per author and item."""

    async def second_reviewer_rule(
        self, project_id: ProjectId
    ) -> Callable[[UserId, ChangeKind, ItemKindName, ItemId], bool]: ...


async def second_reviewer_required(
    rules: MergeRules, project_id: ProjectId
) -> SecondReviewerRequired:
    """Module A's answer for the project: whether an author's own coverage of an item whose
    change is of a class needs a curator other than the change set's authors. Module B names
    the item kinds; module A only compares them."""
    rule = await rules.second_reviewer_rule(project_id)
    return lambda author, kind, item: rule(
        author, kind, ItemKindName(item.kind.value), item.item_id
    )
