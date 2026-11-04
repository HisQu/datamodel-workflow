"""Artifacts built from what a change set changes that nobody keeps up to date (ADR-0044):
one finding each, at level `check`, as possible duplicates are. A maintained item is not
named here: its rebuild runs in the change set and the merge waits for it (reviews.md R-3).
An agent's or a person's artifact is shown so its producer can be run again after the merge.
Synchronous: reads the head's artifacts through the version store."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.conflicts.model import ConflictFinding, ConflictLevel, FindingItem, FindingKind
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files, read_item_version
from dmw.content.services.process.project_libraries import read_bindings
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


def derived_source_findings(
    store: VersionStore, head: GitObjectId, touched: Sequence[ItemLocation], codec: ItemFileCodec
) -> tuple[ConflictFinding, ...]:
    """Each artifact at `head`, not maintained and not touched itself, whose `derived_from`
    names an item the change set touches."""
    changed = {location.item_id for location in touched}
    if not changed:
        return ()
    bindings = read_bindings(store, head)
    maintained = set() if bindings is None else set(bindings.bindings.maintained_targets())
    findings: list[ConflictFinding] = []
    for item_file in list_item_files(store, head):
        location = item_file.location
        if (
            location.kind is not ProjectItemKind.ARTIFACT
            or location.item_id in changed | maintained
        ):
            continue
        reference = VersionRef(item_id=location.item_id, version=item_file.file.blob)
        item = read_item_version(store, reference, codec)
        if not isinstance(item, ProcessItemVersion) or not isinstance(
            item.content, ArtifactContent
        ):
            continue
        if not _sources(item.content) & changed:
            continue
        findings.append(
            ConflictFinding(
                level=ConflictLevel.CHECK,
                kind=FindingKind.DERIVED_SOURCE_CHANGED,
                item=FindingItem(
                    ProjectItemKind.ARTIFACT, location.item_id, item.content.name, reference
                ),
                term=None,
                term_change_kinds=(),
                renamed_to=None,
                via=None,
                check_id=None,
            )
        )
    return tuple(findings)


def _sources(artifact: ArtifactContent) -> set[ItemId]:
    """The items whose versions the artifact names as built from; content versions and
    segments name no item."""
    items: set[ItemId] = set()
    for source in artifact.derived_from:
        try:
            items.add(VersionRef.parse(source).item_id)
        except DmwError:
            continue
    return items
