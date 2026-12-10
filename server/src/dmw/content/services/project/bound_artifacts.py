"""The artifact a project binds to a role, as a content version holds it: read, or why it
can't be, so each reader decides what an unreadable binding means for it (the term alignment's
vocabularies and the upstream pins, `term_alignments`, `upstream_pins`). Synchronous.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import parse_artifact
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.process.artifacts import StoredArtifact
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.version_catalog import SearchedModules
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class UnreadableArtifact:
    """Why a named artifact could not be read, as the end of a sentence."""

    problem: str


def bound_artifact(
    context: ContentContext, version: CollectionVersionRef, role: str
) -> tuple[VersionRef, StoredArtifact] | UnreadableArtifact | None:
    """The artifact bound to `role`; `None` only if the project binds nothing to it."""
    modules = searched_modules(context, version)
    bound = modules.role_item(role, (ProjectItemKind.ARTIFACT,))
    return None if bound is None else stored_artifact(modules, bound.reference)


def stored_artifact(
    modules: SearchedModules, reference: VersionRef | None
) -> tuple[VersionRef, StoredArtifact] | UnreadableArtifact:
    """The artifact at `reference`, where the catalogue found it; `None`: it found none."""
    content = None if reference is None else modules.read_blob(reference.version)
    if reference is None or content is None:
        return UnreadableArtifact("does not exist")
    try:
        return reference, parse_artifact(content)
    except DmwError:
        return UnreadableArtifact("is not a readable artifact")
