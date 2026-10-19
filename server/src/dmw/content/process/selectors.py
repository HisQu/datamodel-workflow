"""Selectors: the closed, typed set of data reads that fill a prompt's placeholders (W-4).

Each selector has a `kind` and a `version`. The version names the rendering code (module
C's), so a selector of one kind and version over the same content versions always renders
the same text (invariant 3). Module B owns these declarations; which kinds and versions
exist comes from the step catalogue port.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from dmw.content.process.definition_values import (
    DefinitionModel,
    ItemSelector,
    KeyName,
)

SelectorVersion = Annotated[int, Field(ge=1)]


class SelectorKind(StrEnum):
    SUBJECT_TEXT = "subject_text"
    LABEL_LIST = "label_list"
    ONTOLOGY_TERMS = "ontology_terms"
    COMPETENCY_QUESTIONS = "competency_questions"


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


class OntologyTermsSelector(DefinitionModel):
    """Terms of the model version; `modules` empty means every ontology module."""

    kind: Literal["ontology_terms"]
    version: SelectorVersion
    term_kinds: tuple[OntologyTermKind, ...] = Field(min_length=1)
    modules: tuple[ItemSelector, ...]
    filter: OntologyTermFilter
    render: OntologyTermRendering


class CompetencyQuestionsSelector(DefinitionModel):
    """Competency questions of the model version; `tags` empty means all."""

    kind: Literal["competency_questions"]
    version: SelectorVersion
    tags: tuple[Annotated[str, StringConstraints(min_length=1, max_length=100)], ...]
    include_sparql: bool


type Selector = Annotated[
    SubjectTextSelector | LabelListSelector | OntologyTermsSelector | CompetencyQuestionsSelector,
    Field(discriminator="kind"),
]


def item_selectors_of(selector: Selector) -> tuple[ItemSelector, ...]:
    """The content items a selector names explicitly."""
    match selector:
        case LabelListSelector(label_list=label_list):
            return (label_list,)
        case OntologyTermsSelector(modules=modules):
            return modules
        case _:
            return ()
