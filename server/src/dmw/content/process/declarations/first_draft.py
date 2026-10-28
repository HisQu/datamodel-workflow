"""ADR-0032's first-draft declaration shape, read as today's (built provisionally, awaiting
acceptance). The first draft, built overnight on 27 Oct (P4), stored a declared input's data
`kinds` with an optional `segment_type` and `item_kind`, and a declared output's `kind` with
its `item_kinds`. The revision the same day stores type references instead: `accepts` and
`produces`. Files of that first day keep their bytes; `definition_files` reads them through
`declarations_of_first_draft`. Pure.

The old kind names map to type references by the rules the runtime already uses: a stored
short name by `TypeRef.of_stored`, an item kind by `item_class`, a Thread binding and a tool
parameter's scalar by their base type.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType, parameter_base
from dmw.content.process.datatypes.type_model import item_class
from dmw.content.process.datatypes.type_refs import TypeRef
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
        _reference(
            str(kind),
            segment_type=segment_type if isinstance(segment_type, str) else None,
            item_kinds=(str(item_kind),) if item_kind is not None else (),
        )
        for kind in kinds
    ]
    return rest


def _output(declaration: JsonValue) -> JsonValue:
    if not isinstance(declaration, dict) or "kind" not in declaration:
        return declaration
    item_kinds = declaration.get("item_kinds")
    held = tuple(str(kind) for kind in item_kinds) if isinstance(item_kinds, list) else ()
    rest = {key: value for key, value in declaration.items() if key not in _FIRST_DRAFT_OUTPUT_KEYS}
    rest["produces"] = [_reference(str(declaration["kind"]), segment_type=None, item_kinds=held)]
    return rest


def _reference(kind: str, *, segment_type: str | None, item_kinds: tuple[str, ...]) -> JsonValue:
    """One first-draft kind as a type reference; an unknown name raises `ValueError`."""
    reference: TypeRef
    if kind in _BINDING_TYPES:
        base, many = _BINDING_TYPES[kind]
        facet = segment_type if base is BaseType.SEGMENT else None
        reference = TypeRef(type=base.value, many=many, segment_type=facet)
    elif kind in _SCALAR_KINDS:
        reference = TypeRef.of_base(parameter_base(kind))
    else:
        value_kind = ValueKind(kind)
        classes = tuple(item_class(ProjectItemKind(item)) for item in item_kinds)
        if value_kind is ValueKind.ITEM and len(classes) == 1:
            reference = TypeRef(type=classes[0])
        elif value_kind is ValueKind.CHANGE_SET and classes:
            reference = TypeRef(type=BaseType.CHANGE_SET.value, holds=classes)
        else:
            reference = TypeRef.of_stored(value_kind)
    return reference.model_dump(mode="json")
