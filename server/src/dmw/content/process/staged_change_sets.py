"""A tool's `change_set` output: a staged revision of a change set (workflow-design-proposal.md
0.4, "Draft the questions", G-C1; and G2, `save_annotations`).

It names the change set and the head the tool read, and the item edits it stages, in the
one edit shape the HTTP routes and `propose_change_set` take (`ItemEditBody`). Naming no
change set, it stages a new one under a `title`. The tool merges nothing and commits
nothing: DMW commits the edits on that change set as one new revision, or proposes the new
one, through module B's edit path, which checks the new head again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Self

from pydantic import Field, TypeAdapter, ValidationError, model_validator

from dmw.content.domain.item_values import ItemName
from dmw.content.process.definition_values import DefinitionModel
from dmw.content.process.value_kinds import ValueKind, value_problems
from dmw.content.project.edit_bodies import ItemEditBody
from dmw.kernel.reference_texts import GitObjectIdText

if TYPE_CHECKING:
    from pydantic import JsonValue


class StagedChangeSetValue(DefinitionModel):
    change_set_id: str | None = Field(default=None, min_length=1, max_length=100)
    head: GitObjectIdText | None = None
    """The head the tool was given and read; the edits apply there."""
    title: ItemName | None = None
    """The title of a new change set; only when the revision names none."""
    edits: tuple[ItemEditBody, ...]
    """None leaves the change set as it is; the tool's output size bounds them."""

    @model_validator(mode="after")
    def _names_a_change_set_or_a_title(self) -> Self:
        if (self.change_set_id is None) != (self.head is None):
            message = "a change set is named by its change_set_id and head together"
            raise ValueError(message)
        if (self.change_set_id is None) != (self.title is not None):
            message = "a new change set needs a title, and only a new one takes it"
            raise ValueError(message)
        return self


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
