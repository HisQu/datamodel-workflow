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

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from dmw.content.corpus.source_scopes import (
    MAXIMUM_COMBINED_SCOPES,
    MAXIMUM_LISTED_REFERENCES,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    RecordKind,
    SegmentsScope,
    SegmentType,
    SourceScope,
    TermsScope,
    UnionScope,
    WithoutRecordsScope,
)
from dmw.content.process.definition_values import (
    DefinitionModel,
    ItemSelector,
    KeyName,
)
from dmw.content.process.label_lists import AbsoluteIri
from dmw.content.process.term_properties import MAXIMUM_TERM_PROPERTIES
from dmw.content.versioning.ports import (
    MAXIMUM_SOURCE_PATH_LENGTH,
    SOURCE_PATH_SEGMENT,
    is_source_path,
)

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
    FEW_SHOT_EXAMPLES = "few_shot_examples"
    SOURCE_SCOPE = "source_scope"
    SOURCE_VERSION = "source_version"
    EARLIER_RESULTS = "earlier_results"
    ACCEPTED_INSTANCE_DATA = "accepted_instance_data"
    """The project's accepted instance data, for a tool input (knowledge-data.md K-9)."""
    REFERENCE_VOCABULARIES = "reference_vocabularies"
    """The reference vocabularies the project binds, for a tool input (checks.md TA-1)."""
    DERIVED_RECORDS = "derived_records"
    """Exact records of a complete set of derived records, for a tool input."""
    CORPUS_DOCUMENTS = "corpus_documents"
    """The bound corpus version as its document files, for a tool that takes the whole
    corpus (F162)."""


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
    scope: Literal["document", "selection"] | SegmentTypeScope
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


MAXIMUM_FEW_SHOT_EXAMPLES: Final = 20


class RankedExamples(DefinitionModel):
    """The examples a ranking names, best first: the step's input slot `input`, of kind
    `item_refs` (such as a `vector_query` output). Agent steps only."""

    source: Literal["ranking"]
    input: KeyName


class TaggedExamples(DefinitionModel):
    """The few-shot examples in the project's own content, at the Thread's bound version,
    that carry every one of `tags`, in creation order."""

    source: Literal["tags"]
    tags: tuple[Annotated[str, StringConstraints(min_length=1, max_length=100)], ...] = Field(
        min_length=1, max_length=20
    )


class PinnedExamples(DefinitionModel):
    """These examples, in this order."""

    source: Literal["items"]
    items: tuple[ItemSelector, ...] = Field(min_length=1, max_length=MAXIMUM_FEW_SHOT_EXAMPLES)


type ExampleSource = Annotated[
    RankedExamples | TaggedExamples | PinnedExamples, Field(discriminator="source")
]


class FewShotExamplesSelector(DefinitionModel):
    """Few-shot examples (vector-search.md V-7, Q-69). As text, each example is a block
    with its input text, its expected output graph and, if `include_notes`, its notes;
    compaction drops the notes, then examples from the end. As a tool input value, one
    `text_units` unit per example: its `VersionRef` and its input text."""

    kind: Literal["few_shot_examples"]
    version: SelectorVersion
    examples: ExampleSource
    maximum_examples: Annotated[int, Field(ge=1, le=MAXIMUM_FEW_SHOT_EXAMPLES)]
    include_notes: bool


class SourceScopeSelector(DefinitionModel):
    """Frozen, lazily read text units for a tool input (V-1)."""

    kind: Literal["source_scope"]
    version: Literal[1]
    scope: SourceScope

    @classmethod
    def for_documents(cls, documents: tuple[str, ...]) -> Self:
        """One document set, composed within the grammar's list and union bounds.

        Scope form does not affect the frozen listing or its digest.
        """
        scopes: list[SourceScope] = [
            DocumentsScope(documents=documents[n : n + MAXIMUM_LISTED_REFERENCES])
            for n in range(0, len(documents) or 1, MAXIMUM_LISTED_REFERENCES)
        ]
        while len(scopes) > 1:
            scopes = [
                UnionScope(union=tuple(scopes[n : n + MAXIMUM_COMBINED_SCOPES]))
                for n in range(0, len(scopes), MAXIMUM_COMBINED_SCOPES)
            ]
        return cls(kind="source_scope", version=1, scope=scopes[0])


def _source_path(path: str) -> str:
    if not is_source_path(path):
        message = "a source path has no '.' or '..' segment and at most 255 bytes a name"
        raise ValueError(message)
    return path


SourcePath = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=MAXIMUM_SOURCE_PATH_LENGTH,
        pattern=rf"^{SOURCE_PATH_SEGMENT}(?:/{SOURCE_PATH_SEGMENT})*$",
    ),
    AfterValidator(_source_path),
]
"""A relative path in a source repository; the rule is `versioning.ports.is_source_path`."""


class SourceVersionSelector(DefinitionModel):
    """The Thread's bound source version, as a `source_version` tool input. `paths` selects
    what the tool receives; empty: the whole commit."""

    kind: Literal["source_version"]
    version: Literal[1]
    paths: tuple[SourcePath, ...] = Field(default=(), max_length=100)


class EarlierResultsSelector(DefinitionModel):
    """Frozen results of predecessor units, for reference only (W-15 E-4)."""

    kind: Literal["earlier_results"]
    version: Literal[1]


class AcceptedInstanceDataSelector(DefinitionModel):
    """The project's accepted instance data as it is when the step runs: of each lineage
    its accepted head, as `text_units` for a tool input, one per statement in canonical
    N-Triples, sent by reference whatever their size. Version 2 reads
    only the results on the Thread's subject document version: one document's accepted
    statements, each with its evidence (the statement annotations and their targets of
    knowledge-data K-9). The results read are recorded, so the run names exactly what it
    rendered."""

    kind: Literal["accepted_instance_data"]
    version: Literal[1, 2]


class ReferenceVocabulariesSelector(DefinitionModel):
    """The reference vocabularies the project binds to the role `reference_vocabularies` at
    the Thread's content version, as `text_units` for a tool input: each vocabulary's Turtle in
    ordered parts of at most a unit each, named `<artifact version>#part-<n>`, which the tool
    joins. Sent by reference whatever their size, so a tool needs no copy on the host's PC
    (RGC-14)."""

    kind: Literal["reference_vocabularies"]
    version: Literal[1]


class DerivedRecordsSelector(DefinitionModel):
    """Records of `record_kind` from the complete set of the Thread's bound corpus version,
    as `text_units` for a tool input: one `record` unit per document, named by the document
    version, its text the record's bytes in base64, sent by reference. The documents are the
    Thread's subject document and those the items of the step input `documents_of` come
    from (a few-shot example's source, an annotation set's document), each at the bound
    corpus version. The frozen value also says which item is which document, and which items
    were left out and why. With no complete set it holds no unit and says so, so a later
    tool can tell the person what to run (workflow design 0.4, "Embed the corpus")."""

    kind: Literal["derived_records"]
    version: Literal[1]
    record_kind: RecordKind
    documents_of: KeyName
    """The step input whose `item_refs` name the items."""


class CorpusDocumentsSelector(DefinitionModel):
    """The Thread's bound corpus version as one input for a tool that takes the whole corpus:
    its document files, one `corpus_document` unit each, sent by reference as their stored
    files, without the documents that already hold a record of `without_records` (F162;
    Johannes, 3 Nov: "a step that takes the whole corpus so i would expect a corpus fetch
    thats fast and simple"). The tool's SDK reads each file's `segments` types as text units
    (`<document>#<segment path>`), or each whole document when `segments` is `None`."""

    kind: Literal["corpus_documents"]
    version: Literal[1]
    without_records: RecordKind | None = None
    segments: Annotated[tuple[SegmentType, ...], Field(min_length=1)] | None = None

    @model_validator(mode="after")
    def _distinct_segments(self) -> Self:
        if self.segments is not None and len(set(self.segments)) != len(self.segments):
            message = "segment types are named once each"
            raise ValueError(message)
        return self


type Selector = Annotated[
    SubjectTextSelector
    | LabelListSelector
    | OntologyTermsSelector
    | CompetencyQuestionsSelector
    | ItemValueSelector
    | FewShotExamplesSelector
    | SourceScopeSelector
    | SourceVersionSelector
    | EarlierResultsSelector
    | AcceptedInstanceDataSelector
    | ReferenceVocabulariesSelector
    | DerivedRecordsSelector
    | CorpusDocumentsSelector,
    Field(discriminator="kind"),
]


SELECTOR_MODELS: Final[Mapping[SelectorKind, type[DefinitionModel]]] = MappingProxyType(
    {
        SelectorKind.SUBJECT_TEXT: SubjectTextSelector,
        SelectorKind.LABEL_LIST: LabelListSelector,
        SelectorKind.ONTOLOGY_TERMS: OntologyTermsSelector,
        SelectorKind.COMPETENCY_QUESTIONS: CompetencyQuestionsSelector,
        SelectorKind.ITEM: ItemValueSelector,
        SelectorKind.FEW_SHOT_EXAMPLES: FewShotExamplesSelector,
        SelectorKind.SOURCE_SCOPE: SourceScopeSelector,
        SelectorKind.SOURCE_VERSION: SourceVersionSelector,
        SelectorKind.EARLIER_RESULTS: EarlierResultsSelector,
        SelectorKind.ACCEPTED_INSTANCE_DATA: AcceptedInstanceDataSelector,
        SelectorKind.REFERENCE_VOCABULARIES: ReferenceVocabulariesSelector,
        SelectorKind.DERIVED_RECORDS: DerivedRecordsSelector,
        SelectorKind.CORPUS_DOCUMENTS: CorpusDocumentsSelector,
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
        case FewShotExamplesSelector(examples=PinnedExamples(items=items)):
            return items
        case SourceScopeSelector(scope=scope):
            return _scope_items(scope)
        case _:
            return ()


def _scope_items(scope: SourceScope) -> tuple[ItemSelector, ...]:  # noqa: PLR0911 - one case per scope form
    match scope:
        case TermsScope():
            return scope.terms.modules
        case SegmentsScope():
            return _scope_items(scope.segments.within)
        case WithoutRecordsScope():
            return _scope_items(scope.without_records.within)
        case UnionScope():
            return tuple(item for part in scope.union for item in _scope_items(part))
        case IntersectionScope():
            return tuple(item for part in scope.intersection for item in _scope_items(part))
        case ExceptScope():
            return tuple(item for part in scope.except_ for item in _scope_items(part))
        case _:
            return ()
