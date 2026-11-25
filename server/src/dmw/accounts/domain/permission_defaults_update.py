"""The permission defaults of 25 Nov reach existing projects (G): where nobody set it by
hand, the merge rules' `process` row moves from `only_without_other_curator` to `allowed`,
so members merge their own routine process work (F-A).

Johannes's decision G of 25 Nov 15:16, recorded verbatim in
docs/sources/johannes-intent-2026-10-27-frontend.md: the new defaults apply to existing
projects, every one of them, unless someone set the value by hand.

A value counts as set by hand when any record of the history holds another value in that
column: a person's change, or an installation default someone changed before the project
copied it. Each column moves on its own.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.kernel.config import ChangeKind, SelfMerge

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts.domain.project_settings import ProjectSettings

MIGRATION_NAME: Final = "permission_defaults_2026_11_25"
"""Its mark in the permission migrations, once it ran to its end."""

REASON: Final = (
    "Johannes's decision of 25 Nov (G): the new permission defaults apply to existing projects "
    "unless someone set them by hand. Members merge their own routine process work (F-A)."
)

_OLD: Final = SelfMerge.ONLY_WITHOUT_OTHER_CURATOR
_NEW: Final = SelfMerge.ALLOWED


def updated_settings(history: Sequence[ProjectSettings]) -> ProjectSettings | None:
    """The newest of `history`, the rules in recorded order, with each column of its
    `process` row that every record left at the old default moved to the new one; None
    where nothing moves."""
    if not history:
        return None
    rows = [settings.merge_rules[ChangeKind.PROCESS] for settings in history]
    current = rows[-1]
    contributor = _NEW if all(row.contributor is _OLD for row in rows) else current.contributor
    administrator = (
        _NEW
        if all(row.project_administrator is _OLD for row in rows)
        else current.project_administrator
    )
    moved = replace(current, contributor=contributor, project_administrator=administrator)
    if moved == current:
        return None
    newest = history[-1]
    return replace(newest, merge_rules={**newest.merge_rules, ChangeKind.PROCESS: moved})
