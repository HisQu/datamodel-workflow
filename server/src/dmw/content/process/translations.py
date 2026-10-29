"""A process item's name and description in more languages (processes.md P-21, F123; built
provisionally, awaiting acceptance). The item's own `name` and `description` are its source
text; a translation gives both in one other language, stated in the process graph as
language-tagged `schema:name` and `schema:description`, and a listing shows the one a
person's language asks for. Pure."""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    is_unset,
)

MAXIMUM_TRANSLATIONS: Final = 20

LanguageTag = Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(?:-[A-Z]{2})?$")]
"""A BCP 47 language, such as `de` or `de-AT`."""


class Translation(DefinitionModel):
    name: ItemName
    description: DefinitionText


Translations = Annotated[
    dict[LanguageTag, Translation] | None,
    Field(max_length=MAXIMUM_TRANSLATIONS, exclude_if=is_unset),
]
"""The `translations` field, by language; `None` is left out of the file, so files written
before it keep their bytes."""


def translated(
    name: str,
    description: str,
    translations: dict[str, Translation] | None,
    language: str | None,
) -> tuple[str, str]:
    """The name and description in `language` where the item has it, else its own."""
    found = None if translations is None or language is None else translations.get(language)
    return (name, description) if found is None else (found.name, found.description)
