"""A process item's name and description in more languages (processes.md P-21, F123; built
provisionally, awaiting acceptance). The item's own `name` and `description` are its source
text; a translation gives both in one other language, stated in the process graph as
language-tagged `schema:name` and `schema:description`, and a listing shows the one a
person's language asks for. Pure."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    is_unset,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_TRANSLATIONS: Final = 20

LanguageTag = Annotated[str, StringConstraints(pattern=r"^[a-z]{2,3}(?:-[A-Z]{2})?$")]
"""A BCP 47 language, such as `de` or `de-AT`."""


class AbstractStepText(DefinitionModel):
    """An abstract step's label and description in one more language (ADR-0043 D1)."""

    label: ItemName
    description: DefinitionText


class ItemTranslation(DefinitionModel):
    """An item's name and description in one more language: what every translation gives."""

    name: ItemName
    description: DefinitionText


class Translation(ItemTranslation):
    """A Workflow's or step's texts in one more language."""

    instructions: DefinitionText | None = Field(default=None, exclude_if=is_unset)
    choice_labels: dict[KeyName, ItemName] | None = Field(default=None, exclude_if=is_unset)
    input_labels: dict[KeyName, ItemName] | None = Field(default=None, exclude_if=is_unset)
    abstract_steps: dict[KeyName, AbstractStepText] | None = Field(
        default=None, exclude_if=is_unset
    )
    """A Workflow's abstract steps, by key; only a Workflow has them."""


Translations = Annotated[
    dict[LanguageTag, Translation] | None,
    Field(max_length=MAXIMUM_TRANSLATIONS, exclude_if=is_unset),
]
"""The `translations` field, by language; `None` is left out of the file, so files written
before it keep their bytes."""


class ToolPart(StrEnum):
    """What a tool declares by name, each with an optional label and description."""

    INPUT = "input"
    SETTING = "setting"
    OUTPUT = "output"


class ToolTranslation(Translation):
    """A tool's texts in one more language: a step's (it inherits `input_labels`), and the
    descriptions of its inputs and the labels and descriptions of its settings and outputs,
    by name, so a person reads what the tool takes and gives in their language."""

    input_descriptions: dict[KeyName, DefinitionText] | None = Field(
        default=None, exclude_if=is_unset
    )
    setting_labels: dict[KeyName, ItemName] | None = Field(default=None, exclude_if=is_unset)
    setting_descriptions: dict[KeyName, DefinitionText] | None = Field(
        default=None, exclude_if=is_unset
    )
    output_labels: dict[KeyName, ItemName] | None = Field(default=None, exclude_if=is_unset)
    output_descriptions: dict[KeyName, DefinitionText] | None = Field(
        default=None, exclude_if=is_unset
    )

    def texts(self, part: ToolPart) -> tuple[Mapping[str, str], Mapping[str, str]]:
        """The labels and descriptions this translation gives one kind of part, by name."""
        labels, descriptions = {
            ToolPart.INPUT: (self.input_labels, self.input_descriptions),
            ToolPart.SETTING: (self.setting_labels, self.setting_descriptions),
            ToolPart.OUTPUT: (self.output_labels, self.output_descriptions),
        }[part]
        return labels or {}, descriptions or {}


ToolTranslations = Annotated[
    dict[LanguageTag, ToolTranslation] | None,
    Field(max_length=MAXIMUM_TRANSLATIONS, exclude_if=is_unset),
]
"""A tool's `translations` field; the same rules as `Translations`."""


class LabelListTranslation(ItemTranslation):
    """A label list's texts in one more language: the list's name and description, and each
    label's name, description and guidelines, by label key, so a reader reads the labels in
    their language. A label's key, examples and ontology terms have no language."""

    label_names: dict[KeyName, ItemName] | None = Field(default=None, exclude_if=is_unset)
    label_descriptions: dict[KeyName, DefinitionText] | None = Field(
        default=None, exclude_if=is_unset
    )
    label_guidelines: dict[KeyName, DefinitionText] | None = Field(
        default=None, exclude_if=is_unset
    )

    def label_keys(self) -> frozenset[str]:
        """Every label key this translation names."""
        return frozenset().union(
            *(
                texts or {}
                for texts in (self.label_names, self.label_descriptions, self.label_guidelines)
            )
        )


LabelListTranslations = Annotated[
    dict[LanguageTag, LabelListTranslation] | None,
    Field(max_length=MAXIMUM_TRANSLATIONS, exclude_if=is_unset),
]
"""A label list's `translations` field; the same rules as `Translations`."""


def translated_label_texts(
    key: str,
    source: tuple[str, str, str],
    translations: Mapping[str, LabelListTranslation] | None,
    language: str | None,
) -> tuple[str, str, str]:
    """A label's name, description and guidelines in `language`, as `translated` picks the
    language: each the translation's where it gives one, else the source text."""
    found = _translation(translations, language)
    if found is None:
        return source
    name, description, guidelines = source
    return (
        (found.label_names or {}).get(key, name),
        (found.label_descriptions or {}).get(key, description),
        (found.label_guidelines or {}).get(key, guidelines),
    )


def translated_part(
    part: ToolPart,
    name: str,
    source: tuple[str | None, str | None],
    translations: Mapping[str, ToolTranslation] | None,
    language: str | None,
) -> tuple[str | None, str | None]:
    """A tool part's label and description in `language`, as `translated` picks the
    language: each the translation's where it has one, else the source text."""
    found = _translation(translations, language)
    if found is None:
        return source
    labels, descriptions = found.texts(part)
    return labels.get(name, source[0]), descriptions.get(name, source[1])


def translated(
    name: str,
    description: str,
    translations: Mapping[str, Translation] | None,
    language: str | None,
    instructions: str | None = None,
) -> tuple[str, str, str | None, dict[str, str] | None, dict[str, str] | None]:
    """The name and description in `language` where the item has them, else in its primary
    language (`de` for `de-AT`), else its own."""
    found = _translation(translations, language)
    return (
        (name, description, instructions, None, None)
        if found is None
        else (
            found.name,
            found.description,
            found.instructions if found.instructions is not None else instructions,
            found.choice_labels,
            found.input_labels,
        )
    )


def translated_name(
    name: str, translations: Mapping[str, ItemTranslation] | None, language: str | None
) -> str:
    """The name in `language`, as `translated` picks it."""
    found = _translation(translations, language)
    return name if found is None else found.name


def translated_item(
    name: str,
    description: str,
    translations: Mapping[str, ItemTranslation] | None,
    language: str | None,
) -> tuple[str, str]:
    """The name and description in `language`, as `translated` picks them."""
    found = _translation(translations, language)
    return (name, description) if found is None else (found.name, found.description)


def translated_label(
    input_name: str,
    label: str,
    translations: Mapping[str, Translation] | None,
    language: str | None,
    filled: tuple[str, str, Mapping[str, Translation] | None] | None = None,
) -> str:
    """An input's label in `language`, as `translated` picks the language: the translation's
    label for it, whether the input is derived or authored; else `label`, the source text (the
    product lead, 31 Oct, replacing "authored labels win"). Every body that shows an input's
    label asks here. For a Workflow input, `filled` is the step input it fills: its name, its
    source label and its step's translations. Where the Workflow has no translation for the
    input and its label is that step input's own, the step's translation stands in, so a
    German page shows no English label a step already translates (the orchestrator's item 2
    of 3 Nov); a label the Workflow authored differently keeps its words (Sol review)."""
    step = () if filled is None or filled[1] != label else ((filled[0], filled[2]),)
    for name, texts in ((input_name, translations), *step):
        found: Translation | None = _translation(texts, language)
        translated = None if found is None else (found.input_labels or {}).get(name)
        if translated is not None:
            return translated
    return label


def every_text(
    name: str, description: str, translations: Mapping[str, Translation] | None
) -> tuple[str, ...]:
    """The name and description in every language the item has: what a search matches, so
    a person finds an item by the words shown to them."""
    shown = [(item.name, item.description) for item in (translations or {}).values()]
    return (
        *tuple(text for pair in [(name, description), *shown] for text in pair),
        *(
            label
            for item in (translations or {}).values()
            for label in (item.input_labels or {}).values()
        ),
    )


def _translation[Found: ItemTranslation](
    translations: Mapping[str, Found] | None, language: str | None
) -> Found | None:
    """Language tags compare without regard to case (BCP 47): `de-at` finds `de-AT`."""
    if not translations or language is None:
        return None
    by_tag = {tag.casefold(): translation for tag, translation in translations.items()}
    asked = language.casefold()
    return by_tag.get(asked) or by_tag.get(asked.split("-", 1)[0])
