"""Values every kind of project item uses: the base of content models and display names."""

from __future__ import annotations

import re
from functools import cache
from types import UnionType
from typing import Annotated, Final, TypeAliasType, Union, get_args, get_origin

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator


class ContentModel(BaseModel):
    """Base of item content models: immutable, and unknown fields are errors."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _empty_is_absent(cls, data: object) -> object:
        """An empty value is never checked against a pattern (the product lead, 31 Oct): in a
        field whose pattern refuses it, it counts as not given, so a required field is
        `missing` and an optional one takes its default."""
        if not isinstance(data, dict):
            return data
        # Only a field given under one key: one given under both its alias and its name already
        # fails on the extra key, and dropping either would hand the field to the other (Sol r9).
        given = ([key for key in keys if key in data] for keys in _pattern_keys(cls))
        empty = {keys[0] for keys in given if len(keys) == 1 and data[keys[0]] == ""}
        return {key: value for key, value in data.items() if key not in empty} if empty else data


@cache
def _pattern_keys(model: type[BaseModel]) -> tuple[tuple[str, ...], ...]:
    """For each field of `model` whose pattern refuses an empty string, its input keys in the
    order validation reads them: the alias, then the name where the model accepts names (Sol r7
    T1-02, r8 T1-03)."""
    by_name = bool(
        model.model_config.get("populate_by_name") or model.model_config.get("validate_by_name")
    )
    return tuple(
        (field.alias, name) if field.alias and by_name else (field.alias or name,)
        for name, field in model.model_fields.items()
        if _refuses_empty((field.annotation, *field.metadata))
    )


def _refuses_empty(parts: tuple[object, ...]) -> bool:
    """Whether a type, through aliases, `Annotated` and unions, carries a pattern that refuses
    an empty string."""
    return any(_part_refuses_empty(part) for part in parts)


def _part_refuses_empty(part: object) -> bool:
    # `StringConstraints(pattern=…)`, or a field's own `Field(pattern=…)` metadata (Sol r7, T1-01).
    pattern = None if isinstance(part, type) else getattr(part, "pattern", None)
    if isinstance(pattern, str):
        return re.fullmatch(pattern, "") is None
    if isinstance(part, TypeAliasType):
        return _refuses_empty((part.__value__,))
    if get_origin(part) is Annotated or get_origin(part) in (Union, UnionType):
        return _refuses_empty(get_args(part))
    return False


type ItemName = Annotated[
    str,
    StringConstraints(
        pattern=r"^[^\s\x00-\x1f\x7f](?:[^\x00-\x1f\x7f]{0,198}[^\s\x00-\x1f\x7f])?$"
    ),
]
"""A display name: 1 to 200 characters on one line, no surrounding whitespace."""
ITEM_NAME_MAXIMUM_LENGTH: Final = 200


def fitted_name(text: str, limit: int = ITEM_NAME_MAXIMUM_LENGTH) -> str:
    """`text` on one line, trimmed, and cut with an ellipsis to `limit` characters, so it
    fits an `ItemName` (or a title of that length)."""
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= limit else f"{one_line[: limit - 1].rstrip()}…"
