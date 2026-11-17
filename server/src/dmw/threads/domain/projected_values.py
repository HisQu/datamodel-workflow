"""A value a step's attempt made, as a person reads it at a glance (C's `ProjectedValue`): on a
step's card in the Run view, in a wire's preview and in a Workflow switch. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import ValueKind
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet, ToolValueOutput
from dmw.threads.domain.values import ThreadsModel

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PartOutput

VALUE_TEXT_CHARACTERS: Final = 160
"""How much of a text a value carries: a card's line; its entry in the Run view shows it all."""
_SHOWN_AS_TEXT: Final = frozenset({ValueKind.TEXT, ValueKind.CHOICE})
"""The kinds whose value a card shows as words; any other kind it names."""


class ProjectedValue(ThreadsModel):
    """A value a step's attempt made, as a person reads it at a glance: how a text begins, or
    how many a set holds. The entry that holds it shows all of it."""

    name: str
    """The output part."""
    kind: ValueKind
    entry: int
    """The entry that holds it, where the Run view opens it."""
    text: str | None = None
    """A text's or a choice's beginning, cut to `VALUE_TEXT_CHARACTERS`."""
    count: int | None = None
    """How many a set holds: annotations, statements, text units, a list."""


def projected_value(name: str, output: PartOutput) -> ProjectedValue:
    """A value as a card names it: a text's or a choice's beginning, or a set's size; read
    from the output without rendering it. Another kind's string is an identifier, such as a
    kept memory's, never shown: its kind says what it is (Sol design review r1-F3)."""
    text: str | None = output.text if output.kind in _SHOWN_AS_TEXT else None
    count: int | None = None
    match output.structured:
        case AnnotationSet(annotations=annotations):
            count = len(annotations)
        case InstanceDataSet(statements=statements):
            count = len(statements)
        case ToolValueOutput(value=str() as value) if output.kind in _SHOWN_AS_TEXT:
            text = value
        case ToolValueOutput(value=list() as value):
            count = len(value)
        case _:
            pass
    return ProjectedValue(
        name=name,
        kind=output.kind,
        entry=output.entry,
        text=None if text is None else text[:VALUE_TEXT_CHARACTERS],
        count=count,
    )
