"""Values the process definitions share: keys, references and item selectors (W-4, W-5).

References are their kernel text forms, checked on validation, so a definition file holds
exactly what a person reads: `<item id>@<blob id>` for a pinned version.
"""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import AfterValidator, StringConstraints

from dmw.content.model.item_values import ContentModel, ItemName
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import ThreadEntryRef, VersionRef

__all__ = [
    "DefinitionModel",
    "DefinitionText",
    "FloatingItemSelector",
    "ItemIdText",
    "ItemName",
    "ItemSelector",
    "KeyName",
    "LocalName",
    "PinnedItemSelector",
    "ThreadEntryRefText",
    "VersionRefText",
]

KEY_NAME_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}$"


class DefinitionModel(ContentModel):
    """Base of every definition model: immutable, unknown fields are errors."""


KeyName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
"""A key inside a definition: a placeholder, input slot, step key, label key or tool."""

LocalName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
"""A name on the host's PC: a skill server or an agent skill."""

DefinitionText = Annotated[str, StringConstraints(max_length=20_000)]
"""Free text for people: a description, instructions or a guideline."""


def _version_reference_text(text: str) -> str:
    try:
        VersionRef.parse(text)
    except DmwError as error:
        raise ValueError(error.message) from error
    return text


def _item_id_text(text: str) -> str:
    try:
        ItemId.parse(text)
    except DmwError as error:
        raise ValueError(error.message) from error
    return text


def _thread_entry_reference_text(text: str) -> str:
    try:
        ThreadEntryRef.parse(text)
    except DmwError as error:
        raise ValueError(error.message) from error
    return text


VersionRefText = Annotated[str, AfterValidator(_version_reference_text)]
"""`<item id>@<blob id>`: one exact item version."""

ItemIdText = Annotated[str, AfterValidator(_item_id_text)]

ThreadEntryRefText = Annotated[str, AfterValidator(_thread_entry_reference_text)]
"""`<thread id>#<entry number>`."""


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


type ItemSelector = FloatingItemSelector | PinnedItemSelector
"""Names a content item in one of two explicit ways (W-4): `{"item": …}` floats,
`{"version": …}` is pinned."""
