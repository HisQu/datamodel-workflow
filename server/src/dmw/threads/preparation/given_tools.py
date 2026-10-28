"""The tool versions a turn's agent may run itself through DMW's `run_tool` (W2-6,
processes.md P-9, P-10).

A turn may run the tools its step names in `tools.item_tools`, the tools its skills
bundle, and the tools the messages it answers give it ("Add… a tool", a `tool` mention).
The turn freezes them as `item_tools`, its note names them, and its DMW tools gain
`run_tool`; the MCP endpoint runs only these.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    BundledTool,
    EnumParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
)
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.message_entries import MessagePayload, ToolMention

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.process import AgentStepDefinition, ToolInterface, ToolParameter
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.preparation.turn_builder import TurnPlan
    from dmw.threads.protocol.turns import TurnTools

RUN_TOOL: Final = "run_tool"


@dataclass(frozen=True, slots=True)
class GivenTool:
    """A tool version the turn's agent may run, as its note names it."""

    reference: VersionRef
    name: str
    description: str
    takes: str
    """Its declared inputs and parameters, so the agent can call it (`run_tool`'s input)."""


async def step_item_tools(
    content: ContentModule, step: AgentStepDefinition
) -> tuple[VersionRef, ...]:
    """The tool versions the step lets its agent run: its own `tools.item_tools`, then
    the tools its skills bundle, which their Tools section says to run with `run_tool`."""
    tools = [VersionRef.parse(tool) for tool in step.tools.item_tools]
    for use in step.skills:
        skill = await content.process_items.open_skill(VersionRef.parse(use.skill))
        tools.extend(
            VersionRef.parse(bundled.tool)
            for bundled in skill.files
            if isinstance(bundled, BundledTool)
        )
    return tuple(tools)


async def turn_item_tools(
    content: ContentModule,
    tools: TurnTools,
    step_tools: Sequence[VersionRef],
    path: Sequence[ThreadEntry],
    plan: TurnPlan,
) -> tuple[TurnTools, tuple[GivenTool, ...]]:
    """The turn's DMW tools, with `run_tool` if it may run a tool, and each tool version it
    may run, once: its step's, then the ones the messages it answers give it."""
    references = (*step_tools, *mentioned_tools(path, (message.number for message in plan.covers)))
    given: list[GivenTool] = []
    for reference in dict.fromkeys(references):
        tool = await content.process_items.open_tool(reference)
        given.append(
            GivenTool(
                reference=reference,
                name=tool.name,
                description=tool.description,
                takes=interface_text(tool.interface()),
            )
        )
    return with_run_tool(tools, given), tuple(given)


def interface_text(interface: ToolInterface) -> str:
    """`inputs: units (text_units, required); parameters: case_sensitive (boolean, default
    false)`, or `no inputs or parameters`."""
    inputs = [
        f"{name} ({', '.join(kind.value for kind in declared.accepts)}"
        f"{', required' if declared.required else ''})"
        for name, declared in sorted(interface.inputs.items())
    ]
    parameters = [
        f"{name} ({', '.join(_parameter_facts(declared))})"
        for name, declared in sorted(interface.parameters.items())
    ]
    parts = [
        f"{label}: {'; '.join(names)}"
        for label, names in (("inputs", inputs), ("parameters", parameters))
        if names
    ]
    return ", ".join(parts) or "no inputs or parameters"


def _parameter_facts(parameter: ToolParameter) -> list[str]:
    """What the header declares of a parameter, so a value the agent builds fits it: its
    type, choices, bounds or pattern, and default."""
    facts: list[str] = [parameter.type]
    match parameter:
        case EnumParameter(values=values):
            facts.append("one of " + " | ".join(compact_json_text(value) for value in values))
        case (
            IntegerParameter(minimum=minimum, maximum=maximum)
            | NumberParameter(minimum=minimum, maximum=maximum)
        ):
            facts.extend(
                f"{label} {bound}"
                for label, bound in (("at least", minimum), ("at most", maximum))
                if bound is not None
            )
        case StringParameter(pattern=str() as pattern):
            facts.append(f"matching {pattern}")
        case _:
            pass
    if parameter.default is not None:
        facts.append(f"default {compact_json_text(parameter.default)}")
    return facts


def mentioned_tools(path: Sequence[ThreadEntry], numbers: Iterable[int]) -> tuple[VersionRef, ...]:
    """The tools the messages `numbers` give the agent, in their order."""
    wanted = frozenset(numbers)
    return tuple(
        VersionRef.parse(mention.tool)
        for entry in path
        if entry.number in wanted and isinstance(entry.payload, MessagePayload)
        for mention in entry.payload.mentions
        if isinstance(mention, ToolMention)
    )


def with_run_tool(tools: TurnTools, given: Sequence[GivenTool]) -> TurnTools:
    """`tools`, with `run_tool` among the DMW tools when the turn may run a tool."""
    if not given or RUN_TOOL in tools.dmw:
        return tools
    return tools.model_copy(update={"dmw": [*tools.dmw, RUN_TOOL]})


def given_tools_line(given: Sequence[GivenTool]) -> str | None:
    """The turn note's line on the tools the agent may run; `None` when there are none."""
    if not given:
        return None
    return "\n".join(
        (
            f"Tools you may run in this turn with the DMW tool {RUN_TOOL}, never in a shell: "
            '{"tool": <reference>, "parameters": {…}, "inputs": {…}}.',
            *(
                f"- {tool.name} ({tool.reference}): {tool.description} Takes {tool.takes}."
                for tool in given
            ),
        )
    )
