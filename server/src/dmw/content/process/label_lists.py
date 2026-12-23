"""Label lists: the annotation labels a step may use (workflows.md W-1, FR-MODEL-7).

Each label has a key, a name, a description, guidelines, examples and linked ontology
terms; its name, description and guidelines may come in more languages (P-21). A label
list is data a step reads through a selector, never code.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
)
from dmw.content.process.lifecycle import OptionalLifecycle
from dmw.content.process.translations import (
    LabelListTranslations,
    translated_item,
    translated_label_texts,
)
from dmw.content.process.vocabulary_types import KindOf
from dmw.content.project.item_kinds import ProjectItemKind

AbsoluteIri = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$")
]
LabelExample = Annotated[str, StringConstraints(min_length=1, max_length=2000)]


class Label(DefinitionModel):
    key: KeyName
    """What annotations name; unique in the list."""
    name: ItemName
    description: DefinitionText
    guidelines: DefinitionText
    """When to use the label and when not; Markdown, may be empty."""
    examples: tuple[LabelExample, ...] = Field(max_length=200)
    """Text snippets the label applies to; `matching_subject` keeps those in the subject."""
    ontology_terms: tuple[AbsoluteIri, ...] = Field(max_length=50)
    """IRIs of the model terms the label stands for."""


class LabelListContent(DefinitionModel):
    kind: Literal["label_list"]
    name: ItemName
    description: DefinitionText
    labels: tuple[Label, ...] = Field(min_length=1)
    translations: LabelListTranslations = None
    """The list's and its labels' texts in more languages (processes.md P-21); the list's own
    are the source text."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (processes.md P-19); `None` for none."""

    @model_validator(mode="after")
    def _label_keys_are_unique_and_known(self) -> Self:
        keys = [label.key for label in self.labels]
        if len(set(keys)) != len(keys):
            message = "label keys must be unique"
            raise ValueError(message)
        for language, translation in (self.translations or {}).items():
            unknown = sorted(translation.label_keys() - set(keys))
            if unknown:
                message = f"translations.{language}: no label named {', '.join(unknown)}"
                raise ValueError(message)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.LABEL_LIST

    def label_keys(self) -> frozenset[str]:
        return frozenset(label.key for label in self.labels)

    def shown_texts(self, language: str | None) -> tuple[str, str]:
        """The list's name and description in `language` (`translated_item`)."""
        return translated_item(self.name, self.description, self.translations, language)

    def label_texts(self, language: str | None) -> dict[str, tuple[str, str, str]]:
        """Each label's name, description and guidelines in `language`, by key, in the list's
        order (`translated_label_texts`)."""
        return {
            label.key: translated_label_texts(
                label.key,
                (label.name, label.description, label.guidelines),
                self.translations,
                language,
            )
            for label in self.labels
        }
