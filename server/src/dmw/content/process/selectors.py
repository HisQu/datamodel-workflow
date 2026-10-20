"""Selectors: the closed, typed set of data reads that fill a prompt's placeholders (W-4).

Each selector has a `kind` and a `version`. The version names the rendering code (module
C's), so a selector of one kind and version over the same content versions always renders
the same text (invariant 3). Module B owns these declarations; which kinds and versions
exist comes from the step catalogue port.
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    ItemSelector,
    KeyName,
)
from dmw.content.process.label_lists import AbsoluteIri
from dmw.content.process.term_properties import MAXIMUM_TERM_PROPERTIES

if TYPE_CHECKING:
    from collections.abc import Mapping

SelectorVersion = Annotated[int, Field(ge=1)]


class SelectorKind(StrEnum):
    SUBJECT_TEXT = "subject_text"
    LABEL_LIST = "label_list"
    ONTOLOGY_TERMS = "ontology_terms"
    COMPETENCY_QUESTIONS = "competency_questions"
    ITEM = "item"
    """One project item: an artifact, a label list or any other kind (processes.md P-6)."""


class SubjectRendering(StrEnum):
    PLAIN = "plain"
    NUMBERED_SEGMENTS = "numbered_segments"
    """Each leaf segment prefixed with its segment path, so the agent can cite it."""


class ExampleInclusion(StrEnum):
    ALL = "all"
    MATCHING_SUBJECT = "matching_subject"
    """Only examples whose text occurs in the subject, ignoring case."""
    NONE = "none"


class OntologyTermKind(StrEnum):
    CLASS = "class"
    OBJECT_PROPERTY = "object_property"
    DATATYPE_PROPERTY = "datatype_property"
    ANNOTATION_PROPERTY = "annotation_property"
    INDIVIDUAL = "individual"


class OntologyTermFilter(StrEnum):
    ALL = "all"
    LABELS_MATCHING_SUBJECT = "labels_matching_subject"


class OntologyTermRendering(StrEnum):
    TERM_CARDS = "term_cards"
    TURTLE = "turtle"


class SegmentTypeScope(DefinitionModel):
    """Each segment of this type, instead of the whole subject document."""

    segment_type: KeyName


class SubjectTextSelector(DefinitionModel):
    """The Thread's subject document or segment, at its exact version."""

    kind: Literal["subject_text"]
    version: SelectorVersion
    scope: Literal["document"] | SegmentTypeScope
    render: SubjectRendering


class LabelListSelector(DefinitionModel):
    kind: Literal["label_list"]
    version: SelectorVersion
    label_list: ItemSelector
    include_guidelines: bool
    include_examples: ExampleInclusion


TERM_PROPERTIES_VERSION: Final = 3
"""The first `ontology_terms` version that reads `annotation_properties_from`."""


class OntologyTermsSelector(DefinitionModel):
    """Terms of the model version; `modules` empty means every ontology module.
    `annotation_properties` (version 2) names the annotation properties each term card
    carries as a value (`term_cards`, processes.md P-6). `annotation_properties_from`
    (version 3) adds those of a project artifact of schema `dmw-term-properties/1`, so
    the step names no project's IRIs; left out of the stored file when unset, so older
    files keep their bytes."""

    kind: Literal["ontology_terms"]
    version: SelectorVersion
    term_kinds: tuple[OntologyTermKind, ...] = Field(min_length=1)
    modules: tuple[ItemSelector, ...]
    filter: OntologyTermFilter
    render: OntologyTermRendering
    annotation_properties: tuple[AbsoluteIri, ...] = Field(
        default=(), max_length=MAXIMUM_TERM_PROPERTIES
    )
    annotation_properties_from: ItemSelector | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def _properties_from_an_artifact_need_version_3(self) -> Self:
        if self.annotation_properties_from is not None and self.version < TERM_PROPERTIES_VERSION:
            message = (
                f"annotation_properties_from needs ontology_terms version "
                f"{TERM_PROPERTIES_VERSION} or later"
            )
            raise ValueError(message)
        return self


class CompetencyQuestionsSelector(DefinitionModel):
    """Competency questions of the model version; `tags` empty means all."""

    kind: Literal["competency_questions"]
    version: SelectorVersion
    tags: tuple[Annotated[str, StringConstraints(min_length=1, max_length=100)], ...]
    include_sparql: bool


class ItemValueSelector(DefinitionModel):
    """One item version, as of the Thread's bindings or pinned. As text: a Markdown
    artifact's Markdown, any other item's canonical file; as a value: `item`."""

    kind: Literal["item"]
    version: SelectorVersion
    item: ItemSelector


type Selector = Annotated[
    SubjectTextSelector
    | LabelListSelector
    | OntologyTermsSelector
    | CompetencyQuestionsSelector
    | ItemValueSelector,
    Field(discriminator="kind"),
]


SELECTOR_MODELS: Final[Mapping[SelectorKind, type[DefinitionModel]]] = MappingProxyType(
    {
        SelectorKind.SUBJECT_TEXT: SubjectTextSelector,
        SelectorKind.LABEL_LIST: LabelListSelector,
        SelectorKind.ONTOLOGY_TERMS: OntologyTermsSelector,
        SelectorKind.COMPETENCY_QUESTIONS: CompetencyQuestionsSelector,
        SelectorKind.ITEM: ItemValueSelector,
    }
)
"""The model of each selector kind: its fields are what a form asks for (authoring-ui
AU-3)."""


def item_selectors_of(selector: Selector) -> tuple[ItemSelector, ...]:
    """The content items a selector names explicitly."""
    match selector:
        case LabelListSelector(label_list=label_list):
            return (label_list,)
        case OntologyTermsSelector(modules=modules, annotation_properties_from=properties):
            return modules if properties is None else (*modules, properties)
        case ItemValueSelector(item=item):
            return (item,)
        case _:
            return ()
