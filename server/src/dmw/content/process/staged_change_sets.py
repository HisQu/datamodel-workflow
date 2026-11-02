"""A tool's `change_set` output: a staged revision of a change set its step was given
(workflow-design-proposal.md 0.4, "Draft the questions", G-C1).

It names the change set and the head the tool read, and the item edits it stages, in the
one edit shape the HTTP routes and `propose_change_set` take (`ItemEditBody`). The tool
merges nothing and commits nothing: DMW commits the edits on that change set as one new
revision, through module B's edit path, which checks the new head again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import Field, TypeAdapter, ValidationError

from dmw.content.process.definition_values import DefinitionModel
from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.content.project.edit_bodies import ItemEditBody
from dmw.kernel.reference_texts import GitObjectIdText

if TYPE_CHECKING:
    from pydantic import JsonValue

MAXIMUM_STAGED_EDITS: Final = 500


class StagedChangeSetValue(DefinitionModel):
    change_set_id: str = Field(min_length=1, max_length=100)
    head: GitObjectIdText
    """The head the tool was given and read; the edits apply there."""
    edits: tuple[ItemEditBody, ...] = Field(max_length=MAXIMUM_STAGED_EDITS)
    """None leaves the change set as it is."""


_STAGED: Final = TypeAdapter(StagedChangeSetValue)


def output_value_problems(kind: ValueKind, value: JsonValue) -> tuple[str, ...]:
    """Why `value` is not an output of `kind` a tool may produce; empty if it is."""
    if kind is not ValueKind.CHANGE_SET:
        return value_problems(kind, value)
    try:
        _STAGED.validate_python(value, strict=False)
    except ValidationError as error:
        return tuple(
            f"{'.'.join(str(part) for part in problem['loc']) or 'value'}: {problem['msg']}"
            for problem in error.errors(include_url=False, include_input=False)
        )
    return ()
