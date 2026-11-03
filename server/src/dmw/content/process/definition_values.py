"""Values the process definitions share: keys, references and item selectors (W-4, W-5).

References are their kernel text forms, checked on validation, so a definition file holds
exactly what a person reads: `<item id>@<blob id>` for a pinned version.
"""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import Field, StringConstraints

from dmw.content.domain.item_values import ContentModel, ItemName
from dmw.kernel.ids import ItemId
from dmw.kernel.reference_texts import ItemIdText, ThreadEntryRefText, VersionRefText
from dmw.kernel.refs import VersionRef

__all__ = [
    "DefinitionModel",
    "DefinitionText",
    "FloatingItemSelector",
    "ItemIdText",
    "ItemName",
    "ItemSelector",
    "KeyName",
    "LocalName",
    "OneLineText",
    "OptionalOneLineText",
    "PinnedItemSelector",
    "RoleItemSelector",
    "RoleName",
    "ThreadEntryRefText",
    "VersionRefText",
    "is_unset",
]

KEY_NAME_LENGTH: Final = 63
"""The most characters a key name has."""
KEY_NAME_PATTERN: Final = rf"^[a-z][a-z0-9_]{{0,{KEY_NAME_LENGTH - 1}}}$"


class DefinitionModel(ContentModel):
    """Base of every definition model: immutable, unknown fields are errors."""


KeyName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
"""A key inside a definition: a placeholder, input slot, step key, label key or tool."""

LocalName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
"""A name on the host's PC: a skill server or an agent skill."""

DefinitionText = Annotated[str, StringConstraints(max_length=20_000)]
"""Free text for people: a description, instructions or a guideline."""


def is_unset(value: object) -> bool:
    """Fields added to a format after its first release are left out of every dump when
    unset, so files written before them keep their bytes."""
    return value is None


OneLineText = Annotated[
    str, StringConstraints(min_length=1, max_length=1000, pattern=r"^[^\r\n]+$")
]
"""One line for people, such as a prompt's description: it fits a header line."""
OptionalOneLineText = Annotated[OneLineText | None, Field(exclude_if=is_unset)]


class FloatingItemSelector(DefinitionModel):
    """The item as of the Thread's bound content version, resolved when a step is
    prepared; the turn records what it resolved to."""

    item: ItemIdText

    @property
    def item_id(self) -> ItemId:
        return ItemId.parse(self.item)


class PinnedItemSelector(DefinitionModel):
    """Exactly one item version."""

    version: VersionRefText

    @property
    def item_id(self) -> ItemId:
        return self.reference.item_id

    @property
    def reference(self) -> VersionRef:
        return VersionRef.parse(self.version)


RoleName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
"""A named data slot a library item reads, such as `corpus_description` (PG-5)."""


class RoleItemSelector(DefinitionModel):
    """The item the Thread's project binds to this role in its bindings artifact, as of
    the Thread's bound content version (process-governance.md PG-5); the turn records
    what it resolved to. How a library item reads project data without naming an ID."""

    role: RoleName


type ItemSelector = FloatingItemSelector | PinnedItemSelector | RoleItemSelector
"""Names a content item in one of three explicit ways (W-4, PG-5): `{"item": …}` floats,
`{"version": …}` is pinned, `{"role": …}` floats through the project's bindings."""
