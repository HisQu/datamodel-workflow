"""A process item's name and description in more languages (processes.md P-21, F123; built
provisionally, awaiting acceptance). The item's own `name` and `description` are its source
text; a translation gives both in one other language, stated in the process graph as
language-tagged `schema:name` and `schema:description`, and a listing shows the one a
person's language asks for. Pure."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    is_unset,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_TRANSLATIONS: Final = 20

LanguageTag = Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(?:-[A-Z]{2})?$")]
"""A BCP 47 language, such as `de` or `de-AT`."""


class Translation(DefinitionModel):
    name: ItemName
    description: DefinitionText
    instructions: DefinitionText | None = Field(default=None, exclude_if=is_unset)


Translations = Annotated[
    dict[LanguageTag, Translation] | None,
    Field(max_length=MAXIMUM_TRANSLATIONS, exclude_if=is_unset),
]
"""The `translations` field, by language; `None` is left out of the file, so files written
before it keep their bytes."""


def translated(
    name: str,
    description: str,
    translations: Mapping[str, Translation] | None,
    language: str | None,
    instructions: str | None = None,
) -> tuple[str, str, str | None]:
    """The name and description in `language` where the item has them, else in its primary
    language (`de` for `de-AT`), else its own."""
    found = _translation(translations, language)
    return (
        (name, description, instructions)
        if found is None
        else (
            found.name,
            found.description,
            found.instructions if found.instructions is not None else instructions,
        )
    )


def translated_name(
    name: str, translations: Mapping[str, Translation] | None, language: str | None
) -> str:
    """The name in `language`, as `translated` picks it."""
    found = _translation(translations, language)
    return name if found is None else found.name


def every_text(
    name: str, description: str, translations: Mapping[str, Translation] | None
) -> tuple[str, ...]:
    """The name and description in every language the item has: what a search matches, so
    a person finds an item by the words shown to them."""
    shown = [(item.name, item.description) for item in (translations or {}).values()]
    return tuple(text for pair in [(name, description), *shown] for text in pair)


def _translation(
    translations: Mapping[str, Translation] | None, language: str | None
) -> Translation | None:
    """Language tags compare without regard to case (BCP 47): `de-at` finds `de-AT`."""
    if not translations or language is None:
        return None
    by_tag = {tag.casefold(): translation for tag, translation in translations.items()}
    asked = language.casefold()
    return by_tag.get(asked) or by_tag.get(asked.split("-", 1)[0])
