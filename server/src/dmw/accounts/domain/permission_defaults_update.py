"""New permission defaults reach existing projects: where nobody set a value by hand, a
merge-rules row moves from its old default to its new one (ADR-0028 amendments of 25 Nov and
14 Dec). Each move runs once, under its own mark.

25 Nov (G): the `process` row moves to `allowed`, so members merge their own routine process
work (F-A). Johannes's decision G of 25 Nov 15:16, recorded verbatim in
docs/sources/johannes-intent-2026-10-27-frontend.md: the new defaults apply to existing
projects, every one of them, unless someone set the value by hand.

14 Dec: the `data_model`, `executable` and `governance` rows move to `allowed`, so members
merge their own work of every class. Johannes, 14 Dec 13:18 and 13:20, verbatim: "Everyone must
be able  to create their tools and sahre them within a project, the people in the project are
trusted and maintainaers can share it and people can take tools as wished, curation is a
necessary exactra setting for projects that don#T trust their memebers, we don't want these
blockers!" and "So no we do not want the extra approve step, i think i said that now so many
times that i am sick and tireed of having to repeat it over and over we want frictionless
working environments, people can aleady set usage of their PC and select that they opt in and
out of tools under their preferences i assume".

A value counts as set by hand when any record of the history holds another value in that
column: a person's change, or an installation default someone changed before the project
copied it. Each column of each row moves on its own.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.kernel.config import ChangeKind, SelfMerge

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts.domain.project_settings import MergeRule, ProjectSettings


@dataclass(frozen=True, slots=True)
class DefaultsMove:
    """One move of new defaults: `rows` go from `old` to `new` where nobody set them by hand."""

    name: str
    """Its mark in the permission migrations, once it ran to its end."""
    reason: str
    """The reason each rules record it writes carries."""
    rows: tuple[ChangeKind, ...]
    old: SelfMerge
    new: SelfMerge


DEFAULTS_MOVES: Final = (
    DefaultsMove(
        name="permission_defaults_2026_11_25",
        reason=(
            "Johannes's decision of 25 Nov (G): the new permission defaults apply to existing "
            "projects unless someone set them by hand. Members merge their own routine process "
            "work (F-A)."
        ),
        rows=(ChangeKind.PROCESS,),
        old=SelfMerge.ONLY_WITHOUT_OTHER_CURATOR,
        new=SelfMerge.ALLOWED,
    ),
    DefaultsMove(
        name="permission_defaults_2026_12_14",
        reason=(
            'Johannes\'s decision of 14 Dec: "the people in the project are trusted"; '
            '"we do not want the extra approve step". Members merge their own work of every '
            "class; a project that wants review sets a row stricter."
        ),
        rows=(ChangeKind.DATA_MODEL, ChangeKind.EXECUTABLE, ChangeKind.GOVERNANCE),
        old=SelfMerge.ONLY_WHEN_ALONE,
        new=SelfMerge.ALLOWED,
    ),
)
"""In the order they were decided; each runs once, the newer after the older."""


@dataclass(frozen=True, slots=True)
class DefaultsUpdate:
    """What one move does to one history: the rules to record, or None where nothing moves;
    the rows it moved, and the rows it left because a column was set by hand."""

    settings: ProjectSettings | None
    moved: frozenset[ChangeKind]
    kept: frozenset[ChangeKind]


def updated_settings(history: Sequence[ProjectSettings], move: DefaultsMove) -> DefaultsUpdate:
    """The newest of `history`, the rules in recorded order, with each column of `move`'s rows
    that every record left at the old default moved to the new one."""
    if not history:
        return DefaultsUpdate(settings=None, moved=frozenset(), kept=frozenset())
    newest = history[-1]
    rules = dict(newest.merge_rules)
    moved: set[ChangeKind] = set()
    kept: set[ChangeKind] = set()
    for row in move.rows:
        rows = [settings.merge_rules[row] for settings in history]
        current = rows[-1]
        contributor = _moved([rule.contributor for rule in rows], move, current.contributor)
        administrator = _moved(
            [rule.project_administrator for rule in rows], move, current.project_administrator
        )
        updated: MergeRule = replace(
            current, contributor=contributor, project_administrator=administrator
        )
        if updated != current:
            rules[row] = updated
            moved.add(row)
        if updated.contributor is not move.new or updated.project_administrator is not move.new:
            kept.add(row)
    settings = replace(newest, merge_rules=rules) if moved else None
    return DefaultsUpdate(settings=settings, moved=frozenset(moved), kept=frozenset(kept))


def _moved(column: Sequence[SelfMerge], move: DefaultsMove, current: SelfMerge) -> SelfMerge:
    return move.new if all(value is move.old for value in column) else current
