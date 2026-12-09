"""Spec: every class of change has its own self-merge row (ADR-0028-D1 to D3, accepted by
Johannes on 26 Oct; reviews.md R-2). An author's own coverage of an item counts by the row of
that item's class in the author's column: alone in the project it counts under
`only_when_alone`, in a team it does not and the refusal names the class, a loosened row lets
it count again, and a second curator's coverage always counts. A routine class never restricts
a curator: the `process` row decides only work an author doesn't curate. Module A reads the
row (`item_needs_second_reviewer`), module B applies it per item (`review_restrictions`)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts.domain.project_settings import MergeRule, ProjectSettings
from dmw.accounts.domain.project_settings import item_needs_second_reviewer as row_says
from dmw.content.project.item_kinds import ItemLocation, ProjectItemKind
from dmw.content.reviews.rules import (
    approvals_missing,
    counted_coverage,
    review_restrictions,
    uncovered_items,
)
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.errors import ErrorCode
from dmw.kernel.ids import ItemId, UserId
from dmw.kernel.refs import GitObjectId
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content.reviews.rules import ReviewRestrictions

AUTHOR: Final = UserId.generate()
OTHER_CURATOR: Final = UserId.generate()
ITEM: Final = ItemLocation(ProjectItemKind.ONTOLOGY_MODULE, ItemId.generate())
HEAD: Final = GitObjectId.parse("a" * 40)
LOOSE: Final = MergeRule(contributor=SelfMerge.ALLOWED, project_administrator=SelfMerge.ALLOWED)
CLASSES: Final = (ChangeKind.DATA_MODEL, ChangeKind.EXECUTABLE, ChangeKind.GOVERNANCE)
"""The classes module B gives a project change set's items (ADR-0028-D2) whose rows decide a
curating author's own coverage."""
ROUTINE: Final = (ChangeKind.EDITORIAL, ChangeKind.PROCESS)


def _settings(tmp_path: Path, kind: ChangeKind, value: SelfMerge) -> ProjectSettings:
    shipped = ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )
    row = MergeRule(contributor=value, project_administrator=value)
    return replace(shipped, merge_rules={**shipped.merge_rules, kind: row})


def _restrictions(settings: ProjectSettings, kind: ChangeKind, members: int) -> ReviewRestrictions:
    return review_restrictions(
        {AUTHOR},
        {ITEM: kind},
        lambda _author, change, _item: row_says(
            settings,
            change,
            administrator=False,
            member_count=members,
            other_curator=members > 1,
        ),
    )


@pytest.mark.parametrize("kind", CLASSES)
def test_an_author_alone_covers_their_own_item(tmp_path: Path, kind: ChangeKind) -> None:
    restrictions = _restrictions(_settings(tmp_path, kind, SelfMerge.ONLY_WHEN_ALONE), kind, 1)

    assert counted_coverage(frozenset({ITEM}), AUTHOR, restrictions=restrictions) == {ITEM}


@pytest.mark.parametrize("kind", CLASSES)
def test_in_a_team_the_author_needs_another_curator_and_is_told_which_class(
    tmp_path: Path, kind: ChangeKind
) -> None:
    restrictions = _restrictions(_settings(tmp_path, kind, SelfMerge.ONLY_WHEN_ALONE), kind, 2)
    own = counted_coverage(frozenset({ITEM}), AUTHOR, restrictions=restrictions)

    assert own == frozenset()
    left = uncovered_items((ITEM,), (), HEAD, merger_covered=own, restrictions=restrictions)
    refusal = approvals_missing(left, restrictions=restrictions)
    assert refusal.code is ErrorCode.REVIEW_APPROVALS_MISSING
    assert f"a {kind.value} change" in refusal.message
    assert refusal.details["second_reviewer_kinds"] == {str(ITEM.item_id): kind.value}
    # Another curator's coverage counts.
    other = counted_coverage(frozenset({ITEM}), OTHER_CURATOR, restrictions=restrictions)
    assert other == {ITEM}


@pytest.mark.parametrize("kind", CLASSES)
def test_a_loosened_row_lets_the_author_cover_it_in_a_team(
    tmp_path: Path, kind: ChangeKind
) -> None:
    restrictions = _restrictions(_settings(tmp_path, kind, SelfMerge.ALLOWED), kind, 2)

    assert counted_coverage(frozenset({ITEM}), AUTHOR, restrictions=restrictions) == {ITEM}


@pytest.mark.parametrize("kind", CLASSES)
def test_only_the_items_own_class_row_decides(tmp_path: Path, kind: ChangeKind) -> None:
    """Every other row `never`: the item's own row, `allowed`, still lets its author cover
    it; and the other way round."""
    loose = _settings(tmp_path, kind, SelfMerge.ALLOWED)
    never = MergeRule(contributor=SelfMerge.NEVER, project_administrator=SelfMerge.NEVER)
    others_strict = replace(
        loose,
        merge_rules=dict.fromkeys(loose.merge_rules, never) | {kind: loose.merge_rules[kind]},
    )
    assert counted_coverage(
        frozenset({ITEM}), AUTHOR, restrictions=_restrictions(others_strict, kind, 2)
    ) == {ITEM}
    strict = _settings(tmp_path, kind, SelfMerge.NEVER)
    others_loose = replace(
        strict,
        merge_rules=dict.fromkeys(CLASSES, LOOSE) | {kind: strict.merge_rules[kind]},
    )
    assert not counted_coverage(
        frozenset({ITEM}), AUTHOR, restrictions=_restrictions(others_loose, kind, 1)
    )


@pytest.mark.parametrize("kind", ROUTINE)
def test_a_routine_row_never_keeps_a_curators_own_item(tmp_path: Path, kind: ChangeKind) -> None:
    """Keeps the live behaviour of 25 Nov (ADR-0028 amendment, F-A test 53f5e1e42); the
    reading of D3 against the amendment awaits Johannes."""
    restrictions = _restrictions(_settings(tmp_path, kind, SelfMerge.NEVER), kind, 2)

    assert counted_coverage(frozenset({ITEM}), AUTHOR, restrictions=restrictions) == {ITEM}
