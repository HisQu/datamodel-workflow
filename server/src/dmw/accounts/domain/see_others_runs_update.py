"""See others' Runs reaches existing groups, so nothing changes where nobody switches it off.

Before the permission, View let a person read every Run of the project. A group that gives
View now also gives See others' Runs, and an inclusion that switches View on in a project
switches it on there too. A Curators starter group gains it as well, as a new one is made
with it: curators review others' work. Any other group without View gains nothing: a project
permission counts only with View. Built provisionally, awaiting acceptance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.permission_sets import Grant, Override, Permission, SystemGroup

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.permission_sets import GrantSet

MIGRATION_NAME: Final = "see_others_runs_2026_12_09"
"""Its mark in the permission migrations, once it ran to its end."""

REASON: Final = (
    "See others' Runs is a new permission: whoever could view the project keeps seeing every "
    "Run in it until someone switches it off."
)

_VIEW: Final = Grant(Permission.VIEW)
_SEE_OTHERS_RUNS: Final = Grant(Permission.SEE_OTHERS_RUNS)


def grants_seeing_others_runs(grants: GrantSet, system: SystemGroup | None) -> GrantSet | None:
    """The group's own set with See others' Runs beside View, or in a Curators starter group;
    None where nothing moves."""
    if _SEE_OTHERS_RUNS in grants or (_VIEW not in grants and system is not SystemGroup.CURATORS):
        return None
    return grants | {_SEE_OTHERS_RUNS}


def overrides_seeing_others_runs(
    overrides: Mapping[Grant, Override],
) -> Mapping[Grant, Override] | None:
    """A project's overrides of a group with See others' Runs on where View is switched on
    there; None where nothing moves."""
    if overrides.get(_VIEW) is not Override.ON or _SEE_OTHERS_RUNS in overrides:
        return None
    return {**overrides, _SEE_OTHERS_RUNS: Override.ON}
