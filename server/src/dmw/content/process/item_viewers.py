"""Which viewer an item version's page shows it in (#287): ADR-0032 D8's rule with the operation
`show`, over the version's class (its kind's; a step's, a Workflow's or an artifact schema's
narrower one, `item_terms.version_class`) and its lineage in the core type model. The web app
renders the viewer it is named. Pure.

DMW's rows alone decide (PRV-172): a project's own rows (role `viewers`) are a
later slice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.datatypes.presentations import (
    PresentationOperation,
    ResolvedPresentation,
    resolve_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.item_terms import version_class
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_kinds import ProjectItemKind


def item_viewer(kind: ProjectItemKind, content: ProcessContent | None) -> ResolvedPresentation:
    """The viewer a version of `kind` shows in; `content` where it is a process definition,
    whose class may be narrower than its kind's. Every item class extends `dmwp:ItemVersion`,
    whose viewer is the stored text; a version whose class reaches none is stored content DMW
    cannot read as an item, never shown as some text by default."""
    version = KIND_CLASSES[kind] if content is None else version_class(content)
    found = resolve_presentation(core_types().lineage(version.value), PresentationOperation.SHOW)
    if found is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A stored version names a class no item viewer shows.",
            details={"class": version.value},
        )
    return found
