"""Spec: what the merge rules answer per author and item (ADR-0028-D1 to D3 and the amendments
of 25 Nov and 14 Dec; accounts.md ST-2): a new project trusts its members with every class a
merge reads, an author's own work counts by the row of its class, and a curating author's own
coverage counts by that row in their column. Pure: no database."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import MergeRule
from dmw.accounts.domain.project_settings import item_needs_second_reviewer, own_work_counts
from dmw.kernel.config import ChangeKind, SelfMerge
from tests.accounts.test_project_settings import _shipped_project_defaults, _with_executable

if TYPE_CHECKING:
    from pathlib import Path

CURATOR_RESTRICTING_KINDS = (ChangeKind.DATA_MODEL, ChangeKind.EXECUTABLE, ChangeKind.GOVERNANCE)
"""The classes module B gives a project change set's items (ADR-0028-D2) whose rows decide a
curating author's own coverage; the routine ones never do, which keeps the live behaviour of
25 Nov (ADR-0028 amendment, F-A test 53f5e1e42); the reading of D3 against the amendment awaits
Johannes (test_merge_rule_rows.py)."""


def test_a_new_project_trusts_its_members_with_every_class_a_merge_reads(tmp_path: Path) -> None:
    """ADR-0028 amendment of 14 Dec (Johannes, 14 Dec 13:18, 13:20: "we do not want the extra
    approve step"): every row a merge reads lets an author's own work count, in both columns."""
    defaults = _shipped_project_defaults(tmp_path)
    for kind in (
        ChangeKind.EDITORIAL,
        ChangeKind.PROCESS,
        ChangeKind.DATA_MODEL,
        ChangeKind.EXECUTABLE,
        ChangeKind.GOVERNANCE,
    ):
        assert defaults.merge_rules[kind] == MergeRule(
            contributor=SelfMerge.ALLOWED, project_administrator=SelfMerge.ALLOWED
        ), kind


@pytest.mark.parametrize(
    ("value", "other_curator", "protected", "counts"),
    [
        (SelfMerge.ALLOWED, True, False, True),
        (SelfMerge.ALLOWED, True, True, False),
        (SelfMerge.ONLY_WITHOUT_OTHER_CURATOR, True, False, False),
        (SelfMerge.ONLY_WITHOUT_OTHER_CURATOR, False, False, True),
        (SelfMerge.NEVER, False, False, False),
    ],
)
@pytest.mark.parametrize(
    ("kind", "row"),
    [
        (ChangeKind.EDITORIAL, ChangeKind.PROCESS),
        (ChangeKind.PROCESS, ChangeKind.PROCESS),
        (ChangeKind.EXECUTABLE, ChangeKind.EXECUTABLE),
        (ChangeKind.DATA_MODEL, ChangeKind.DATA_MODEL),
        (ChangeKind.GOVERNANCE, ChangeKind.GOVERNANCE),
    ],
)
def test_own_work_counts_by_its_class_row_unless_an_item_curator_keeps_it(
    tmp_path: Path,
    kind: ChangeKind,
    row: ChangeKind,
    value: SelfMerge,
    *,
    other_curator: bool,
    protected: bool,
    counts: bool,
) -> None:
    """ADR-0028 amendments of 25 Nov and 14 Dec: the row of the change's class in the
    author's column decides, the `process` row for a routine class; every other row is set
    the other way, so only the deciding row can give the answer. An item someone else
    curates by an item-specific assignment stays theirs to decide whatever the row says."""
    settings = _shipped_project_defaults(tmp_path)
    opposite = SelfMerge.NEVER if counts else SelfMerge.ALLOWED
    rules = {
        change: MergeRule(contributor=opposite, project_administrator=SelfMerge.NEVER)
        for change in settings.merge_rules
    }
    rules[row] = MergeRule(contributor=value, project_administrator=SelfMerge.NEVER)
    settings = replace(settings, merge_rules=rules)
    assert (
        own_work_counts(
            settings,
            kind,
            administrator=False,
            member_count=2,
            other_curator=other_curator,
            protected=protected,
        )
        is counts
    )


@pytest.mark.parametrize(
    ("contributor", "administrator", "in_administrators", "member_count", "other", "required"),
    [
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ONLY_WHEN_ALONE, False, 1, False, False),
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ONLY_WHEN_ALONE, True, 2, False, True),
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ALLOWED, True, 2, True, False),
        (SelfMerge.ONLY_WHEN_ALONE, SelfMerge.ALLOWED, False, 2, True, True),
        (SelfMerge.ALLOWED, SelfMerge.NEVER, False, 3, True, False),
        (SelfMerge.ALLOWED, SelfMerge.NEVER, True, 1, False, True),
        (SelfMerge.ONLY_WITHOUT_OTHER_CURATOR, SelfMerge.ALLOWED, False, 2, True, True),
        (SelfMerge.ONLY_WITHOUT_OTHER_CURATOR, SelfMerge.ALLOWED, False, 2, False, False),
    ],
)
@pytest.mark.parametrize("kind", list(CURATOR_RESTRICTING_KINDS))
def test_each_class_row_decides_self_merge_by_the_authors_column(
    tmp_path: Path,
    kind: ChangeKind,
    contributor: SelfMerge,
    administrator: SelfMerge,
    member_count: int,
    *,
    in_administrators: bool,
    other: bool,
    required: bool,
) -> None:
    """ADR-0028-D1, D3: an author's own coverage of an item whose change is of a class counts
    by that class's row, in their column, project administrator or contributor, and no other
    row decides it; `only_without_other_curator` asks whether someone else curates the item
    (`other`), so the only curator of an item covers it in a team (accounts.md ST-2)."""
    defaults = _shipped_project_defaults(tmp_path)
    settings = _with_executable(defaults, contributor, administrator, kind)
    assert (
        item_needs_second_reviewer(
            settings,
            kind,
            administrator=in_administrators,
            member_count=member_count,
            other_curator=other,
        )
        is required
    )
    # No other row decides it: every other row `never`, this one `allowed`.
    strict = MergeRule(contributor=SelfMerge.NEVER, project_administrator=SelfMerge.NEVER)
    only_this = replace(
        settings,
        merge_rules=dict.fromkeys(settings.merge_rules, strict)
        | {kind: MergeRule(contributor=SelfMerge.ALLOWED, project_administrator=SelfMerge.ALLOWED)},
    )
    assert not item_needs_second_reviewer(
        only_this,
        kind,
        administrator=in_administrators,
        member_count=member_count,
        other_curator=other,
    )
