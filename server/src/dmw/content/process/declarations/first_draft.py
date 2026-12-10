"""ADR-0032's first-draft declaration shape, read as today's (built provisionally, awaiting
acceptance). The first draft, built overnight on 27 Oct (P4), stored a declared input's data
`kinds` with an optional `segment_type` and `item_kind`, and a declared output's `kind` with
its `item_kinds`. The revision the same day stores type references instead: `accepts` and
`produces`. Files of that first day keep their bytes; `definition_files` reads them through
`declarations_of_first_draft`. Pure.

The old kind names map to type references by the rules the runtime already uses: a stored
short name by `TypeRef.of_stored`, an item kind by `stored_kind_classes`, a Thread binding
and a tool parameter's scalar by their base type.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType, parameter_base
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.graph.item_terms import stored_kind_classes
from dmw.content.process.value_kinds import ValueKind
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

_BINDING_TYPES: Final[Mapping[str, tuple[BaseType, bool]]] = MappingProxyType(
    {
        "document": (BaseType.DOCUMENT, False),
        "segment": (BaseType.SEGMENT, False),
        "document_set": (BaseType.CORPUS_ENTRY, True),
        "corpus": (BaseType.CORPUS, False),
    }
)
"""The first draft's subject kinds: what a Thread is bound to (W-5). Its `model` kind is gone:
an LLM route is no data a step reads (F106); no seeded declaration names it."""
_SCALAR_KINDS: Final = frozenset({"string", "integer", "number", "boolean", "enum"})
_FIRST_DRAFT_INPUT_KEYS: Final = frozenset({"kinds", "segment_type", "item_kind"})
_FIRST_DRAFT_OUTPUT_KEYS: Final = frozenset({"kind", "item_kinds"})


def declarations_of_first_draft(fields: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """A step's or Workflow's fields with each first-draft declaration in today's shape; a
    declaration already in it stays as it is."""
    converted = dict(fields)
    inputs = fields.get("declared_inputs")
    if isinstance(inputs, list):
        converted["declared_inputs"] = [_input(item) for item in inputs]
    outputs = fields.get("declared_outputs")
    if isinstance(outputs, list):
        converted["declared_outputs"] = [_output(item) for item in outputs]
    return converted


def _input(declaration: JsonValue) -> JsonValue:
    if not isinstance(declaration, dict) or "kinds" not in declaration:
        return declaration
    kinds = declaration["kinds"]
    if not isinstance(kinds, list):
        message = "a first-draft input declaration has a list of kinds"
        raise ValueError(message)  # noqa: TRY004 - reported as stored content invalid
    segment_type = declaration.get("segment_type")
    item_kind = declaration.get("item_kind")
    rest = {key: value for key, value in declaration.items() if key not in _FIRST_DRAFT_INPUT_KEYS}
    rest["accepts"] = [
        reference
        for kind in kinds
        for reference in _references(
            str(kind),
            segment_type=segment_type if isinstance(segment_type, str) else None,
            item_kinds=(str(item_kind),) if item_kind is not None else (),
        )
    ]
    return rest


def _output(declaration: JsonValue) -> JsonValue:
    if not isinstance(declaration, dict) or "kind" not in declaration:
        return declaration
    item_kinds = declaration.get("item_kinds")
    held = tuple(str(kind) for kind in item_kinds) if isinstance(item_kinds, list) else ()
    rest = {key: value for key, value in declaration.items() if key not in _FIRST_DRAFT_OUTPUT_KEYS}
    rest["produces"] = list(
        _references(str(declaration["kind"]), segment_type=None, item_kinds=held)
    )
    return rest


def _references(
    kind: str, *, segment_type: str | None, item_kinds: tuple[str, ...]
) -> tuple[JsonValue, ...]:
    """One first-draft kind as type references: one, or for one item kind one per class a
    version of it may be (`stored_kind_classes`); an unknown name raises `ValueError`."""
    references: tuple[TypeRef, ...]
    if kind in _BINDING_TYPES:
        base, many = _BINDING_TYPES[kind]
        facet = segment_type if base is BaseType.SEGMENT else None
        references = (TypeRef(type=base.value, many=many, segment_type=facet),)
    elif kind in _SCALAR_KINDS:
        references = (TypeRef.of_base(parameter_base(kind)),)
    else:
        value_kind = ValueKind(kind)
        classes = tuple(
            found.value
            for item in item_kinds
            for found in stored_kind_classes(ProjectItemKind(item))
        )
        if value_kind is ValueKind.ITEM and len(item_kinds) == 1:
            references = tuple(TypeRef(type=found) for found in classes)
        elif value_kind is ValueKind.CHANGE_SET and classes:
            references = (TypeRef(type=BaseType.CHANGE_SET.value, holds=classes),)
        else:
            references = (TypeRef.of_stored(value_kind),)
    return tuple(reference.model_dump(mode="json") for reference in references)
