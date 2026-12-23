"""Who moves a hosted source's `main` (ADR-0022; rule.dmw-product-defaults): its project's
administrators and curators, and every member who may propose changes whom the corpus row of the
merge rules lets change, alone, each corpus the source feeds. A source no corpus follows is
judged as a corpus of its own. In-memory stand-ins for modules A and B; fictional IDs."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import (
    AccountRole,
    Action,
    ItemKindName,
    ItemResource,
    Principal,
    ProjectResource,
)
from dmw.api.composition.review_authority import ReviewAuthority
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule
    from dmw.kernel.config import ChangeKind

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
SOURCE = CollectionId.generate()
LETTERS, CHARTERS = CollectionId.generate(), CollectionId.generate()
MEMBER = Principal(user_id=UserId.generate(), account_role=AccountRole.MEMBER)


@dataclass
class Project:
    """What module A answers for `MEMBER` in `PROJECT`, and the corpora the source feeds."""

    proposes: bool = True
    administers: bool = False
    curates_a_kind: bool = False
    curated_corpora: frozenset[CollectionId] = frozenset()
    alone_in: frozenset[CollectionId] = field(
        default_factory=lambda: frozenset({LETTERS, CHARTERS})
    )
    """The corpora the corpus row lets the member change alone ("allowed" by default)."""
    fed: tuple[CollectionId, ...] = (LETTERS, CHARTERS)

    def authority(self) -> ReviewAuthority:
        async def can(_principal: Principal, action: Action, resource: object) -> bool:
            if isinstance(resource, ProjectResource):
                return {Action.PROPOSE_CHANGE: self.proposes}.get(action, self.administers)
            assert isinstance(resource, ItemResource)
            assert action is Action.REVIEW_CHANGE
            return CollectionId.parse(str(resource.item_id)) in self.curated_corpora

        async def kind_curators(_project: ProjectId) -> dict[str, frozenset[UserId]]:
            return {"corpus": frozenset({MEMBER.user_id})} if self.curates_a_kind else {}

        async def own_work_rule(
            _project: ProjectId,
        ) -> Callable[[UserId, ChangeKind, ItemKindName, ItemId], bool]:
            alone = {ItemId.parse(str(corpus)) for corpus in self.alone_in}
            return lambda _user, _kind, _item_kind, item_id: item_id in alone

        async def corpora_fed(_source: CollectionId) -> tuple[CollectionId, ...]:
            return self.fed

        accounts = SimpleNamespace(
            access=SimpleNamespace(can=can),
            curators=SimpleNamespace(kind_curators=kind_curators),
            project_settings=SimpleNamespace(own_work_rule=own_work_rule),
        )
        content = SimpleNamespace(source_connections=SimpleNamespace(corpora_fed=corpora_fed))
        return ReviewAuthority(cast("AccountsModule", accounts), cast("ContentModule", content))


async def _maintains(project: Project) -> bool:
    return await project.authority().maintains_source(MEMBER, PROJECT, SOURCE)


async def test_a_member_moves_main_where_the_corpus_row_lets_them_change_every_fed_corpus() -> None:
    assert await _maintains(Project())


async def test_one_fed_corpus_kept_for_its_curators_keeps_main_unless_the_member_curates_it() -> (
    None
):
    kept = Project(alone_in=frozenset({LETTERS}))
    assert not await _maintains(kept)
    kept.curated_corpora = frozenset({CHARTERS})
    assert await _maintains(kept)


async def test_a_reader_never_moves_main_whatever_the_corpus_row_says() -> None:
    assert not await _maintains(Project(proposes=False))


async def test_a_source_no_corpus_follows_is_judged_as_a_corpus_of_its_own() -> None:
    assert not await _maintains(Project(fed=()))
    assert await _maintains(Project(fed=(), alone_in=frozenset({SOURCE})))


async def test_administrators_and_curators_move_main_as_before() -> None:
    nobody_alone = frozenset[CollectionId]()
    assert await _maintains(Project(proposes=False, administers=True, alone_in=nobody_alone))
    assert await _maintains(Project(proposes=False, curates_a_kind=True, alone_in=nobody_alone))
