"""The references a process definition makes (PG-5): the one reading of what a definition
depends on, and its one rewriting (`repinned`). Pure.

The reading follows the item's format, never a string's shape (C1-01). A text is a reference
where `VersionRef.parse` accepts it and its field says so: the field's type is `VersionRefText`
(alone or in a union, such as a tool step's tool or built-in), or the field is lineage
(`derived_from`, `kind_of`: what an item comes from, read for `EVERY` only). A declared input's
`default` names an item version only where the input takes an item, by the runtime's rule
(`declarations/item_references.py`) against the caller's data types; what it could name under
any data types is `possible_pins`, the reading a write is admitted by. Everything else, prose,
code, an artifact's `content`, a tool step's `parameters` and a text a person typed, is no
dependency, whatever it looks like (ADR-0032 D8). Floating `item` selectors
(`FloatingItemSelector`) resolve through `current`.

Each caller states its purpose: what a run executes (`RUN`: the versions a run reads, an
upgrade's currentness and pin moves, the items a term change reaches, a derivation's walk and
moves), or every exact version including lineage (`EVERY`: discovery's reverse references, the
process graph's closure, the seed's own repin).
"""

from __future__ import annotations

import typing
from collections.abc import Iterator, Mapping
from enum import StrEnum
from types import UnionType
from typing import TYPE_CHECKING, Final, override

from pydantic import BaseModel, JsonValue

from dmw.content.process.declarations.item_references import (
    listed_references,
    named_version,
    picked_reference,
)
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.definition_values import FloatingItemSelector
from dmw.kernel.errors import DmwError
from dmw.kernel.reference_texts import VersionRefText
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.datatypes.type_model import TypeModel

type _Path = tuple[str | int, ...]

_VERSION_REFERENCE: Final = typing.get_args(VersionRefText)[1]
"""The validator a reference field's type carries (`kernel/reference_texts.py`): the one way a
field says it holds an exact item version."""
_LINEAGE_FIELDS: Final = frozenset({"derived_from", "kind_of"})
"""Where an item names the version it was derived from (P-16) or is a more specific kind of
(P-19): what it comes from, not what it runs."""
_DEFAULT: Final = "default"


class ReferencePurpose(StrEnum):
    """Which exact references a reading names."""

    EVERY = "every"
    """Every exact version a definition names, lineage included."""
    RUN = "run"
    """What a run executes: lineage (`derived_from`, `kind_of`) left out, so a derivation moves
    a consumer's pins without rewriting where it comes from (PK-12)."""


def structured_references(
    content: BaseModel,
    current: Mapping[str, str],
    *,
    purpose: ReferencePurpose,
    types: TypeModel,
) -> Iterator[tuple[str, str]]:
    """Each `(path, <id>@<version>)` the item names for `purpose`: its exact references, and
    its floating `item` selectors as `current` resolves them (none without it). `types` are
    the data types a declared input's default is read against."""
    for path, reference in _references(content, current, purpose=purpose, types=types):
        yield _path_text(path), reference


def repinned[Content: BaseModel](
    content: Content,
    pins: Mapping[str, str],
    *,
    purpose: ReferencePurpose,
    types: TypeModel,
) -> Content:
    """`content` with each exact reference `structured_references` reads for `purpose`
    replaced as `pins` maps it; everything else keeps its value, a text that only looks like a
    version among it."""
    moves = [
        (path, pins[reference])
        for path, reference in _references(content, {}, purpose=purpose, types=types)
        if reference in pins and pins[reference] != reference
    ]
    if not moves:
        return content
    fields = content.model_dump(mode="json", by_alias=True)
    for path, moved in moves:
        _set(fields, path, moved)
    return type(content).model_validate(fields)


def possible_pins(content: BaseModel, *, purpose: ReferencePurpose) -> Iterator[tuple[str, str]]:
    """Each `(path, <id>@<version>)` the item could name for `purpose`, whatever data types it
    is read with: its exact references, and in each declared default every value a type could
    make an item reference (C1-01 item 4). A type can change after the item is written, so a
    write is admitted by this reading, never by today's types. The path is named as a
    definition problem names a field (`steps.0.step`)."""
    for path, reference in _references(content, {}, purpose=purpose, types=None):
        yield ".".join(str(step) for step in path), reference


def floating_items(content: BaseModel) -> frozenset[str]:
    """The item IDs the item's floating `item` selectors name: what it reads as of a content
    version (W-5)."""
    return frozenset(
        text
        for _path, text in _references(
            content, _EVERY_ITEM, purpose=ReferencePurpose.RUN, types=None, exact=False
        )
        if "@" not in text
    )


def _references(
    content: BaseModel,
    current: Mapping[str, str],
    *,
    purpose: ReferencePurpose,
    types: TypeModel | None,
    exact: bool = True,
) -> Iterator[tuple[_Path, str]]:
    walk = _Walk(current=current, purpose=purpose, types=types, exact=exact)
    yield from walk.model(content, ())


class _Walk:
    __slots__ = ("current", "exact", "purpose", "types")

    def __init__(
        self,
        *,
        current: Mapping[str, str],
        purpose: ReferencePurpose,
        types: TypeModel | None,
        exact: bool,
    ) -> None:
        self.current = current
        self.purpose = purpose
        self.types = types
        self.exact = exact

    def model(self, value: BaseModel, path: _Path) -> Iterator[tuple[_Path, str]]:
        if isinstance(value, FloatingItemSelector):
            if value.item in self.current:
                yield (*path, "item"), self.current[value.item]
            return
        for name, field in type(value).model_fields.items():
            child = (*path, field.alias or name)
            field_value = getattr(value, name)
            if name in _LINEAGE_FIELDS:
                if self.exact and self.purpose is ReferencePurpose.EVERY:
                    yield from _lineage(field_value, child)
                continue
            yield from self.value(field_value, field.annotation, tuple(field.metadata), child)
        if isinstance(value, InputDeclaration) and self.exact:
            at = (*path, _DEFAULT)
            if self.types is None:
                yield from _possible_default_references(value, at)
            else:
                yield from _default_references(value, self.types, at)

    def value(
        self, value: object, annotation: object, metadata: tuple[object, ...], path: _Path
    ) -> Iterator[tuple[_Path, str]]:
        if isinstance(value, BaseModel):
            yield from self.model(value, path)
        elif isinstance(value, str):
            if self.exact and _names_versions(annotation, metadata) and _is_version(value):
                yield path, value
        elif annotation is JsonValue:
            return  # opaque: a value, never a dependency
        elif isinstance(value, tuple | list):
            element = _element(annotation, value, 0)
            for index, item in enumerate(value):
                yield from self.value(item, element, (), (*path, index))
        elif isinstance(value, dict):
            element = _element(annotation, value, 1)
            for key, item in value.items():
                yield from self.value(item, element, (), (*path, str(key)))


def _lineage(value: object, path: _Path) -> Iterator[tuple[_Path, str]]:
    """The exact versions a lineage field names; a Thread entry or segment it names is no
    item version."""
    if isinstance(value, str) and _is_version(value):
        yield path, value
    elif isinstance(value, tuple | list):
        for index, item in enumerate(value):
            if isinstance(item, str) and _is_version(item):
                yield (*path, index), item


def _default_references(
    declaration: InputDeclaration, types: TypeModel, path: _Path
) -> Iterator[tuple[_Path, str]]:
    """The item versions a declared default names, as a run reads it in the input's place
    (`picked_reference`, `listed_references`): at the text, or at an item value's `ref`."""
    default = declaration.default
    picked = picked_reference(declaration, default, types)
    if picked is not None:
        yield ((*path, "ref") if isinstance(default, dict) else path), str(picked)
        return
    listed = listed_references(declaration, default, types)
    if listed is None or not isinstance(default, list):
        return
    for index, (element, named) in enumerate(zip(default, listed, strict=True)):
        if named is not None:
            at = (*path, index, "ref") if isinstance(element, dict) else (*path, index)
            yield at, str(named)


def _possible_default_references(
    declaration: InputDeclaration, path: _Path
) -> Iterator[tuple[_Path, str]]:
    """The versions a declared default names where its input takes items, as the runtime's rule
    reads one value or each element of a list (`named_version`), at the text or at an item
    value's `ref`."""
    default = declaration.default
    elements = list(enumerate(default)) if isinstance(default, list) else [(None, default)]
    for index, element in elements:
        named = named_version(element, texts_are_references=True)
        if named is not None:
            at = path if index is None else (*path, index)
            yield ((*at, "ref") if isinstance(element, dict) else at), str(named)


def _is_version(text: str) -> bool:
    """Whether the kernel reads `text` as an exact item version: the one syntax."""
    try:
        VersionRef.parse(text)
    except DmwError:
        return False
    return True


def _names_versions(annotation: object, metadata: tuple[object, ...]) -> bool:
    """Whether a text field of this type may hold an exact item version."""
    if any(item is _VERSION_REFERENCE for item in metadata):
        return True
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        inner, *extra = typing.get_args(annotation)
        return any(item is _VERSION_REFERENCE for item in extra) or _names_versions(inner, ())
    if origin is typing.Union or origin is UnionType:
        return any(_names_versions(member, ()) for member in typing.get_args(annotation))
    return False


def _element(annotation: object, value: object, position: int) -> object:
    """The element type of the container type `annotation` that `value` is an instance of:
    a tuple's or list's elements (`position` 0), a dict's values (1)."""
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _element(typing.get_args(annotation)[0], value, position)
    if origin is typing.Union or origin is UnionType:
        for member in typing.get_args(annotation):
            base = member
            while typing.get_origin(base) is typing.Annotated:
                base = typing.get_args(base)[0]
            member_origin = typing.get_origin(base)
            if isinstance(member_origin, type) and isinstance(value, member_origin):
                return _element(base, value, position)
        return JsonValue
    arguments = typing.get_args(annotation)
    if not arguments:
        return JsonValue
    if position == 1:
        return arguments[1] if len(arguments) > 1 else JsonValue
    return arguments[0]


def _set(fields: dict[str, JsonValue], path: _Path, moved: str) -> None:
    """Put `moved` at `path` in the dumped fields the path was read from."""
    target: JsonValue = fields
    for step in path[:-1]:
        target = _child(target, step)
    last = path[-1]
    if isinstance(target, dict) and isinstance(last, str):
        target[last] = moved
        return
    if isinstance(target, list) and isinstance(last, int):
        target[last] = moved
        return
    message = f"no field at {_path_text(path)} in the dumped item"
    raise TypeError(message)


def _child(target: JsonValue, step: str | int) -> JsonValue:
    if isinstance(target, dict) and isinstance(step, str):
        return target[step]
    if isinstance(target, list) and isinstance(step, int):
        return target[step]
    message = f"no field {step!r} in the dumped item"
    raise TypeError(message)


def _path_text(path: _Path) -> str:
    text = ""
    for step in path:
        text += f"[{step}]" if isinstance(step, int) else (f".{step}" if text else step)
    return text


class _EveryItemAsItself(Mapping[str, str]):
    """Resolves any floating ID to itself, so the one walk above names them all."""

    @override
    def __contains__(self, key: object) -> bool:
        return isinstance(key, str)

    @override
    def __getitem__(self, key: str) -> str:
        return key

    @override
    def __iter__(self) -> Iterator[str]:
        return iter(())

    @override
    def __len__(self) -> int:
        return 0


_EVERY_ITEM: Final = _EveryItemAsItself()
