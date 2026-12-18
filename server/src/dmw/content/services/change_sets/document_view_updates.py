"""The update a change set can make to its project's document view when the data model it
brings removes or renames terms the view names (#283; built provisionally 2026-12-18, awaiting
acceptance). Each renamed term takes its new name and each removed term leaves the list that
names it, so the merge that refused the view (DV-3) admits it. Offered only where that covers
every term the merge refuses and the result is still a document view; otherwise a person
revises the view, as the review says. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydantic import ValidationError

from dmw.content.conflicts.model import TermChangeKind
from dmw.content.process.abox_view import ABOX_VIEW_SCHEMA, AboxView
from dmw.content.process.artifacts import artifact_content_as

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.conflicts.model import TermChange
    from dmw.content.process.artifacts import ArtifactContent
    from dmw.content.services.change_sets.document_view_admission import ViewBlock
    from dmw.kernel.refs import VersionRef


class _UnfitError(Exception):
    """A removed term that is a field's only value: the view cannot just leave it out."""


@dataclass(frozen=True, slots=True)
class ViewUpdate:
    """The bound view's new version, from its version `reference`."""

    reference: VersionRef
    artifact: ArtifactContent


def view_update(
    reference: VersionRef,
    artifact: ArtifactContent,
    blocks: Sequence[ViewBlock],
    changes: Sequence[TermChange],
) -> ViewUpdate | None:
    """The update of the view `artifact` (at `reference`) that clears `blocks`, the view
    problems a merge would bring, given the merge's term `changes`; `None` when a block is
    not a term the change removes or renames, or the updated view is no valid view."""
    removed = {
        change.iri: change.renamed_to
        for change in changes
        if TermChangeKind.REMOVED in change.kinds
    }
    terms = {block.term for block in blocks if block.term is not None}
    if not blocks or any(block.term is None for block in blocks) or terms - removed.keys():
        return None
    renamed = {term: new for term in sorted(terms) if (new := removed[term]) is not None}
    dropped = frozenset(terms - renamed.keys())
    try:
        updated = artifact.model_copy(
            update={"content": _replaced(artifact.content, renamed, dropped)}
        )
        artifact_content_as(updated, ABOX_VIEW_SCHEMA, AboxView)
    except (_UnfitError, ValidationError):
        return None
    return ViewUpdate(reference=reference, artifact=updated)


def _replaced(value: JsonValue, renamed: Mapping[str, str], dropped: frozenset[str]) -> JsonValue:
    """`value` with each renamed IRI under its new name and each dropped IRI left out of the
    list that holds it; `_UnfitError` where a dropped IRI is a field's own value."""
    match value:
        case str() if value in dropped:
            raise _UnfitError
        case str():
            return renamed.get(value, value)
        case list():
            kept = [
                _replaced(entry, renamed, dropped)
                for entry in value
                if not (isinstance(entry, str) and entry in dropped)
            ]
            # A renamed term may now stand twice in one list: once is enough.
            return [entry for index, entry in enumerate(kept) if entry not in kept[:index]]
        case dict():
            return {key: _replaced(entry, renamed, dropped) for key, entry in value.items()}
        case _:
            return value
