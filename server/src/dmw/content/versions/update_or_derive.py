"""Update a Workflow, or save a new one derived from it (F33, ADR-0033 D4). Pure.

Built provisionally, awaiting acceptance. "Update <W> to 1.3.0" makes a new version of the
same Workflow, for everyone after review. "Save as a new Workflow derived from <W> 1.2.0"
makes a new item at 1.0.0 whose `derived_from` names the exact source version (P-18).
Update is the default when the person curates the Workflow and its purpose stays; derive
is the default for a library Workflow, one they don't curate, or a change that alters what
it does, which DMW reads from a proposed major bump. Either way the run continues as a
branch (T-10).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.versions.semantic_versions import VersionBump

if TYPE_CHECKING:
    from dmw.content.versions.semantic_versions import SemanticVersion


class WorkflowEdit(StrEnum):
    UPDATE = "update"
    DERIVE = "derive"


class UpdateUnavailable(StrEnum):
    """Why "Update" can't be chosen here."""

    LIBRARY = "library"
    """A library's Workflow is updated in the library's own project."""


@dataclass(frozen=True, slots=True)
class WorkflowEditChoice:
    default: WorkflowEdit
    current: SemanticVersion | None
    """The label of the version the run uses: "derived from <W> 1.2.0"; None if it has none."""
    updated: SemanticVersion | None
    """"Update <W> to 1.3.0": the Workflow's newest label, bumped; None if it has none."""
    update_unavailable: UpdateUnavailable | None


def workflow_edit_choice(
    current: SemanticVersion | None,
    newest: SemanticVersion | None,
    bump: VersionBump,
    *,
    own: bool,
    curates: bool,
) -> WorkflowEditChoice:
    """The two named actions and which one is the default. `current` labels the version the
    run uses; `newest` is the Workflow's label on the main branch now, which an update bumps.
    `own`: the Workflow is the project's own, not a pinned library's; `curates`: the person
    curates it."""
    keeps_purpose = bump is not VersionBump.MAJOR
    default = WorkflowEdit.UPDATE if own and curates and keeps_purpose else WorkflowEdit.DERIVE
    return WorkflowEditChoice(
        default=default,
        current=current,
        updated=newest.after(bump) if newest is not None else None,
        update_unavailable=None if own else UpdateUnavailable.LIBRARY,
    )
