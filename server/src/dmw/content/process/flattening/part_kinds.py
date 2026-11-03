"""A step's output parts and their kinds (W-6), which need the pinned tool for a tool step."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent

if TYPE_CHECKING:
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.flattening.plan import DefinitionReader, PartKinds
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface


def step_part_kinds(
    definition: StepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> PartKinds | None:
    """A step's output parts and the kinds each may hold; `None` if its tool does not
    resolve."""
    if not isinstance(definition, ToolStepDefinition):
        return definition.output_part_kinds()
    interface = tool_interface(definition, read, catalogue)
    if interface is None:
        return None
    return definition.output_part_kinds_for(interface.outputs)


def tool_interface(
    step: ToolStepDefinition, read: DefinitionReader, catalogue: StepCatalogue
) -> ToolInterface | None:
    """The interface of a tool step's tool: a built-in from the catalogue, an item tool
    from its pinned version; `None` if it does not resolve."""
    reference = step.tool_reference
    if isinstance(reference, BuiltinToolRef):
        return catalogue.builtin_tool(reference)
    content = read(reference)
    return content.interface() if isinstance(content, ToolContent) else None
