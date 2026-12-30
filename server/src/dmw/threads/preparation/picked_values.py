"""The values given for a step run that name something of the project, read in its place: an
item by its exact version (F38), an annotation set by its version (#230)."""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

from dmw.content.public.item_reads import item_read_inputs, named_version
from dmw.content.public.process import listed_references, picked_reference
from dmw.content.public.project import picked_annotation_set
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import InputDeclaration, StepDefinition, TypeModel
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.preparation.turn_builder import TurnPlan


async def picked_values_read(  # noqa: PLR0913 - the step, then the run by keyword
    content: ContentModule,
    step: StepDefinition,
    inputs: tuple[InputDeclaration, ...],
    plan: TurnPlan,
    *,
    view: PathView,
    types: TypeModel,
) -> Mapping[str, JsonValue]:
    """The values, each version reference picked for an input of an item type (module B's
    `picked_reference`, by `types`) read as the item itself, `{ref, kind, content}` (F38:
    the web app's picker sends the reference, and the server, not the client, reads what it
    names). An annotation set picked for an annotations input is read as its annotations,
    if module B says it fits the Thread's documents (#230). A
    value that fits as given, such as text for an input that also takes text, stays; the
    version it names is asked all the same where a part of the prompt reads its item
    (`item_read_inputs`). The Run's project must hold every item named
    (`ProjectReads.picked_items`, `RESOURCE_NOT_FOUND` otherwise); any other value stays as
    given, for `step_values` to check."""
    declared = {entry.name: entry for entry in inputs}
    given = {name: value for name, value in plan.input_values.items() if name in declared}
    lists: dict[str, tuple[VersionRef | None, ...]] = {}
    single: dict[str, VersionRef] = {}
    for name, value in given.items():
        listed = listed_references(declared[name], value, types)
        if listed is not None:
            lists[name] = listed
        elif (picked := picked_reference(declared[name], value, types)) is not None:
            single[name] = picked
    of_a_part = (
        named_version(plan.input_values[name], texts_are_references=True)
        for name in item_read_inputs(step)
        if name in plan.input_values
    )
    named = [each for each in chain(*lists.values(), single.values(), of_a_part) if each]
    version = CollectionVersionRef.parse(view.bindings.content_version)
    items = await content.reads_for(plan.project_id).picked_items(named, version) if named else {}
    read: dict[str, JsonValue] = dict(plan.input_values)
    for name, value in given.items():
        if name in lists and isinstance(value, list):
            read[name] = [
                element if reference is None else items[reference].model_dump(mode="json")
                for element, reference in zip(value, lists[name], strict=True)
            ]
            continue
        if name in single:
            read[name] = items[single[name]].model_dump(mode="json")
        picked_set = picked_annotation_set(declared[name], value, types)
        if picked_set is not None:
            read[name] = await content.examples.annotation_set_value(
                version, picked_set, view.bindings.bound_documents
            )
    return read
