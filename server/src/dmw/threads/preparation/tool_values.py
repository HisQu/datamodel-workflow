"""The values a tool run is given, checked against its tool's header (processes.md P-6;
W2-6): each given value as one of the kinds the input accepts, every problem of a set of
given values, and an embedding tool's model. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import (
    InputSource,
    ModelLocation,
    ModelUse,
    ToolStepDefinition,
    ValueKind,
    parameter_value_problem,
    value_problems,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.tool_turns import ToolModelIdentity, ToolValue, tool_value_digest

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import StepDefinition, ToolInterface


def slots_read(definition: StepDefinition) -> Mapping[str, str]:
    """The slot each input of a tool step reads, for the inputs that read one."""
    if not isinstance(definition, ToolStepDefinition):
        return {}
    return {
        name: source.input
        for name, source in definition.inputs.items()
        if isinstance(source, InputSource)
    }


def model_identity(interface: ToolInterface, tool_text: str) -> ToolModelIdentity | None:
    """The model an embedding tool runs, or `None` for a tool that uses none; refuses
    embeddings over an API, which go through GTA once built (ADR-0020)."""
    if interface.model_use is ModelUse.NONE:
        return None
    model = interface.model
    if model is None or model.location is not ModelLocation.LOCAL:
        raise DmwError(
            ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
            "Only embedding tools that run a local model from the connector's model folder "
            "run. Embeddings over an API go through GTA, which is not built yet.",
            details={
                "tool": tool_text,
                "model_use": interface.model_use.value,
                "model_location": model.location.value if model is not None else None,
            },
        )
    return ToolModelIdentity.model_validate(model.model_dump(mode="json"))


def given_value(
    tool_input: str, accepts: tuple[ValueKind, ...], value: JsonValue
) -> tuple[ValueKind, JsonValue, int | None]:
    """A value module B resolved for a slot, as a value of the first kind the tool input
    accepts that it is; it came from no entry."""
    kind = next((kind for kind in accepts if not value_problems(kind, value)), None)
    if kind is None:
        raise DmwError(
            ErrorCode.DEFINITION_INVALID,
            f"Input '{tool_input}' got a value of no kind the tool accepts.",
            details={"input": tool_input},
        )
    return kind, value, None


def given_value_problems(
    interface: ToolInterface,
    parameters: Mapping[str, JsonValue],
    inputs: Mapping[str, JsonValue],
) -> tuple[JsonValue, ...]:
    """What keeps given values from running the tool: each wrong or missing value, by name,
    so the caller corrects them all at once."""
    problems: list[JsonValue] = []
    for name, value in sorted(parameters.items()):
        declared = interface.parameters.get(name)
        problem = (
            "the tool declares no such parameter"
            if declared is None
            else parameter_value_problem(declared, value)
        )
        if problem is not None:
            problems.append({"location": f"parameters.{name}", "problem": problem})
    for name, value in sorted(inputs.items()):
        accepted = interface.inputs.get(name)
        if accepted is None:
            problems.append(
                {"location": f"inputs.{name}", "problem": "the tool declares no such input"}
            )
        elif all(value_problems(kind, value) for kind in accepted.accepts):
            kinds = ", ".join(kind.value for kind in accepted.accepts)
            problems.append(
                {"location": f"inputs.{name}", "problem": f"the value is none of: {kinds}"}
            )
    problems.extend(
        {"location": f"inputs.{name}", "problem": "a required input has no value"}
        for name, declared in sorted(interface.inputs.items())
        if declared.required and name not in inputs
    )
    return tuple(problems)


def tool_value(kind: ValueKind, value: JsonValue) -> ToolValue:
    return ToolValue(kind=kind, value=value, digest=tool_value_digest(value))
