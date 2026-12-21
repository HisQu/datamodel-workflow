"""Which viewer an item version's page shows it in (#287): ADR-0032 D8's rule with the operation
`show`, over the version's class (its kind's; a step's, a Workflow's or an artifact schema's
narrower one, `item_terms.version_class`) and its lineage in the core type model. The web app
renders the viewer it is named. Pure.

DMW's rows alone decide, provisionally (PRV-172): a project's own rows (role `viewers`) are a
later slice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.datatypes.presentations import (
    ItemViewer,
    Presentation,
    PresentationOperation,
    PresentationVia,
    ResolvedPresentation,
    resolve_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.item_terms import version_class
from dmw.content.process.graph.vocabulary import DMWP

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_kinds import ProjectItemKind


def item_viewer(kind: ProjectItemKind, content: ProcessContent | None) -> ResolvedPresentation:
    """The viewer a version of `kind` shows in; `content` where it is a process definition,
    whose class may be narrower than its kind's. Every item class extends `dmwp:ItemVersion`,
    whose viewer is the stored text, so there always is one."""
    version = KIND_CLASSES[kind] if content is None else version_class(content)
    found = resolve_presentation(core_types().lineage(version.value), PresentationOperation.SHOW)
    if found is not None:
        return found
    stored = Presentation(
        DMWP.term("ItemVersion").value, PresentationOperation.SHOW, ItemViewer.STORED_TEXT
    )
    return ResolvedPresentation(stored, PresentationVia.BASE, ())
