"""A modelling-mode capture's unaligned term (AL-2): the library's label triggers bound for a
fictional project, then a fictional module patched with a term the alignment checks must catch."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    PatchRdfItem,
    ProcessItemVersion,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.rdf_vocabularies import RDFS
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView
    from tests.api.companion_captures_setup import CaptureWorld


async def _bind_label_triggers(world: CaptureWorld) -> None:
    """Use the real library AL-2 shape with a fictional project's label trigger role."""
    content = world.resources.content
    project = ProjectId.parse(world.api.project_id)
    version = await content.project_content.latest_version(project)
    listing = await content.project_content.list_items(version, offset=0, limit=100)
    binding = next(item for item in listing.items if item.name == "Fictional bindings")
    stored = await content.project_content.open_item(binding.reference)
    assert isinstance(stored, ProcessItemVersion)
    assert isinstance(stored.content, ArtifactContent)
    body = stored.content.model_dump(mode="json")
    data = body["content"]
    assert isinstance(data, dict)
    roles = data["roles"]
    assert isinstance(roles, dict)
    properties = ItemId.generate()
    roles["term_properties"] = str(properties)
    actor = UserId.parse(world.historians[0].user_id)
    change = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Bind fictional label triggers",
        actor=actor,
        edits=(
            CreateItem(
                ArtifactContent.model_validate(
                    {
                        "kind": "artifact",
                        "name": "Fictional term properties",
                        "description": "Label triggers for the fictional alignment check.",
                        "media_type": "application/json",
                        "schema": "dmw-term-properties/1",
                        "derived_from": [],
                        "content": {"roles": {"trigger": [RDFS["label"].value]}},
                    }
                ),
                item_id=properties,
            ),
            ReplaceItem(
                binding.item_id, ArtifactContent.model_validate(body), binding.reference.version
            ),
        ),
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        change.record.change_set_id,
        reviewed_head=change.diff.head,
        actor=actor,
        reason="Fictional test setup.",
    )


async def propose_unaligned_term(world: CaptureWorld, turtle: str) -> ChangeSetView:
    """CP-5 cannot map an undeclared subject; B's explicit module patch can."""
    await _bind_label_triggers(world)
    reference = await world.module_reference()
    return await world.resources.content.project_change_sets.propose_change_set(
        project_id=ProjectId.parse(world.api.project_id),
        title="New unaligned fictional term",
        actor=UserId.parse(world.historians[0].user_id),
        edits=(
            PatchRdfItem(
                ProjectItemKind.ONTOLOGY_MODULE, reference.item_id, reference.version, turtle, ""
            ),
        ),
        admit_pins=admit_any_pins,
    )
