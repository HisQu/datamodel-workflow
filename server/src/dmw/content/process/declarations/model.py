"""Declared inputs and outputs (ADR-0032 D2, D3; built provisionally, awaiting acceptance).

A step version declares what it takes and what it gives: each input has a name, the data
kinds it takes (one or more, so a slot that accepts text or annotations says so), whether
it is required, an optional default, and a label and description for forms. Each output
has a name and a kind. A Workflow version declares its exposed inputs the same way, each
with the step input it fills (`destination`).

The stored fields (`declared_inputs`, `declared_outputs`) are optional and left out of the
file when unset, so versions written before them keep their bytes. Their declarations are
derived on read instead (`step_declarations.py`, `workflow_declarations.py`).

What an input fills follows from its name and kinds (`step_declarations.input_target`):
the step's input slot of that name (W-4), else, for a scalar, the tool parameter of that
name (P-2), else a binding its selectors read (W-5). Selectors stay how a step reads bound data.
"""

from __future__ import annotations

from typing import Annotated, Final, Self

from pydantic import AfterValidator, Field, JsonValue, model_validator

from dmw.content.corpus.source_scopes import SegmentType
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    is_unset,
)
from dmw.content.process.tools import ToolParameter
from dmw.content.process.value_kinds import DataKind, ScalarDataKind, SubjectDataKind, ValueKind
from dmw.content.project.item_kinds import ProjectItemKind

MAXIMUM_DECLARED_INPUTS: Final = 60
"""Placeholder sources, slots and tool parameters together stay below this."""
MAXIMUM_DECLARED_OUTPUTS: Final = 50
DESTINATION_SEPARATOR: Final = "."
"""Between a Workflow input's flat step key and the step input it fills."""


class InputDeclaration(DefinitionModel):
    name: KeyName
    kinds: tuple[DataKind, ...] = Field(min_length=1, max_length=10)
    """One or more: the input takes a value of any of these kinds."""
    required: bool
    default: JsonValue = None
    """The step's default (D4), or `None`."""
    label: ItemName
    description: DefinitionText
    segment_type: SegmentType | None = None
    """With `segment`: the segment type it takes; `None` takes any."""
    item_kind: ProjectItemKind | None = None
    """With `item`: the item kind it takes; `None` takes any."""
    parameter: ToolParameter | None = Field(default=None, exclude_if=is_unset)
    """With a scalar kind: the tool parameter's contract it fills (P-2), its type, bounds,
    pattern or values, which `tools.parameter_value_problem` checks; `None` for a plain
    scalar of its kind."""

    @model_validator(mode="after")
    def _qualifiers_fit_the_kinds(self) -> Self:
        if len(set(self.kinds)) != len(self.kinds):
            message = f"input '{self.name}' lists a kind twice"
            raise ValueError(message)
        parameter_kind = None if self.parameter is None else ScalarDataKind(self.parameter.type)
        for qualifier, kind in (
            (self.segment_type, SubjectDataKind.SEGMENT),
            (self.item_kind, ValueKind.ITEM),
            (self.parameter, parameter_kind),
        ):
            if qualifier is not None and kind not in self.kinds:
                message = f"input '{self.name}' qualifies the kind '{kind}', which it does not take"
                raise ValueError(message)
        return self


class OutputDeclaration(DefinitionModel):
    name: KeyName
    kind: DataKind
    item_kinds: tuple[ProjectItemKind, ...] = Field(
        default=(), max_length=20, exclude_if=lambda value: not value
    )
    """With `item` or `change_set`: the item kinds it may hold; empty: any or unknown."""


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
