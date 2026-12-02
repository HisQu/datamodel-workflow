"""Declared inputs and outputs (ADR-0032 D2, D3; built provisionally, awaiting acceptance).

A step version declares what it takes and what it gives: each input has a name, the data
types it accepts (one or more type references, which are alternatives), whether it is
required, an optional default, and a label and description for forms. Each output has a
name and the types it may produce. A data type is an open class of the process ontology
or of the project's pinned ontology modules (D1, `datatypes/`). A Workflow version
declares its exposed inputs the same way, each with the step input it fills
(`destination`).

The stored fields (`declared_inputs`, `declared_outputs`) are optional and left out of the
file when unset, so versions written before them keep their bytes. Their declarations are
derived on read instead (`step_declarations.py`, `workflow_declarations.py`).

What an input fills follows from its name and types (`step_declarations.input_target`):
the step's input slot of that name (W-4), else a binding its selectors read (W-5) when it
takes only Thread bindings, else, in a tool step, the tool parameter of that name (P-2).
Selectors stay how a step reads bound data.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import AfterValidator, Field, JsonValue, model_validator

from dmw.content.process.datatypes.base_types import parameter_base
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    is_unset,
)
from dmw.content.process.tool_parameters import ToolParameter

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_DECLARED_INPUTS: Final = 60
"""Placeholder sources, slots and tool parameters together stay below this."""
MAXIMUM_DECLARED_OUTPUTS: Final = 50
DESTINATION_SEPARATOR: Final = "."
"""Between a Workflow input's flat step key and the step input it fills."""


MAXIMUM_ALTERNATIVES: Final = 10


def _distinct_types(references: tuple[TypeRef, ...]) -> tuple[TypeRef, ...]:
    if len(set(references)) != len(references):
        message = "a type is listed twice"
        raise ValueError(message)
    return references


TypeAlternatives = Annotated[
    tuple[TypeRef, ...],
    Field(min_length=1, max_length=MAXIMUM_ALTERNATIVES),
    AfterValidator(_distinct_types),
]
"""One or more type references; a value of any of them fits."""


class InputDeclaration(DefinitionModel):
    name: KeyName
    accepts: TypeAlternatives
    required: bool
    default: JsonValue = None
    """The step's default (D4), or `None`."""
    label: ItemName
    description: DefinitionText
    parameter: ToolParameter | None = Field(default=None, exclude_if=is_unset)
    """The tool parameter's contract it fills (P-2), its type, bounds, pattern or values,
    which `tools.parameter_value_problem` checks; `None` for a plain value of its type."""

    @model_validator(mode="after")
    def _the_parameter_fits_a_type(self) -> Self:
        if self.parameter is not None:
            base = parameter_base(self.parameter.type).value
            if all(reference.type != base for reference in self.accepts):
                message = (
                    f"input '{self.name}' fills a {self.parameter.type} parameter, so it "
                    f"accepts <{base}>"
                )
                raise ValueError(message)
        return self


class OutputDeclaration(DefinitionModel):
    name: KeyName
    produces: TypeAlternatives
    """What it may give: one of these, so an input it feeds must take each (D7)."""


class WorkflowInputDeclaration(InputDeclaration):
    destination: Annotated[str, Field(min_length=3, max_length=700)]
    """`<flat step key>.<step input>`: the step input this Workflow input fills. The flat
    key may itself hold dots (sub-workflows); the input name is after the last one."""

    @property
    def destination_step(self) -> str:
        return self.destination.rpartition(DESTINATION_SEPARATOR)[0]

    @property
    def destination_input(self) -> str:
        return self.destination.rpartition(DESTINATION_SEPARATOR)[2]


def _distinct_names[Declaration: InputDeclaration | OutputDeclaration](
    declarations: tuple[Declaration, ...],
) -> tuple[Declaration, ...]:
    names = [declaration.name for declaration in declarations]
    if len(set(names)) != len(names):
        message = "a declared name is used twice"
        raise ValueError(message)
    return declarations


DeclaredInputs = Annotated[
    Annotated[
        tuple[InputDeclaration, ...],
        Field(max_length=MAXIMUM_DECLARED_INPUTS),
        AfterValidator(_distinct_names),
    ]
    | None,
    Field(exclude_if=is_unset),
]
"""A step's `declared_inputs`: `None` (left out of the file) derives them on read."""
DeclaredOutputs = Annotated[
    Annotated[
        tuple[OutputDeclaration, ...],
        Field(max_length=MAXIMUM_DECLARED_OUTPUTS),
        AfterValidator(_distinct_names),
    ]
    | None,
    Field(exclude_if=is_unset),
]
"""A step's `declared_outputs`: `None` (left out of the file) derives them on read."""
DeclaredWorkflowInputs = Annotated[
    Annotated[
        tuple[WorkflowInputDeclaration, ...],
        Field(max_length=MAXIMUM_DECLARED_INPUTS),
        AfterValidator(_distinct_names),
    ]
    | None,
    Field(exclude_if=is_unset),
]
"""A Workflow's `declared_inputs`: `None` (left out of the file) derives them on read."""


def at_step(by_destination: Mapping[str, JsonValue], step_key: str) -> Mapping[str, JsonValue]:
    """The entries for one flat step's inputs, by input name. A flat key may hold dots, so
    the input is what follows the step's own key and holds none."""
    prefix = f"{step_key}{DESTINATION_SEPARATOR}"
    return MappingProxyType(
        {
            destination.removeprefix(prefix): value
            for destination, value in by_destination.items()
            if destination.startswith(prefix)
            and DESTINATION_SEPARATOR not in destination.removeprefix(prefix)
        }
    )


def as_destinations(step_key: str, by_name: Mapping[str, JsonValue]) -> Mapping[str, JsonValue]:
    """One flat step's entries by destination: `at_step` the other way round."""
    return MappingProxyType(
        {f"{step_key}{DESTINATION_SEPARATOR}{name}": value for name, value in by_name.items()}
    )
