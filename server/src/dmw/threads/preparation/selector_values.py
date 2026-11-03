"""Selectors rendered as values for tool inputs (processes.md P-6 step 1).

Each selector version that has a value rendering (`SELECTORS`) reads what it
names at the Thread's exact bindings, like its text rendering, and gives a value of its
kind with every reference it read:

- `subject_text@1` → `text_units`: the subject, or each of its segments of the scope's
  type, as one unit whose `unit` is its reference.
- `label_list@1` and `item@1` → `item`: `{ref, kind, content}`.
- `ontology_terms@2` → `term_cards`, with the annotation properties the selector names;
  `@3` adds those of the `dmw-term-properties/1` artifact it names, at the bindings.
- `few_shot_examples@1` (tagged or pinned) → `text_units`: one unit per example, so a
  similarity search can rank them (`few_shot_examples.py`).
- `competency_questions@1` → `text_units`: one unit per question, `unit` its version and
  `text` the question, so a tool can match candidates to them (G-C1).
- `source_version@1` → `source_version`: the bound source commit with its selected paths,
  frozen so the connector can check the commit ID (`source_inputs/versions.py`).
- `reference_vocabularies@1` → `text_units`: the bound reference vocabularies, each as ordered
  parts `<artifact version>#part-<n>` of at most a unit (`frozen_scopes/vocabulary_parts.py`),
  frozen by reference like accepted data, whose Turtle module B gives again at read time.
- `accepted_instance_data@1` → `text_units`: module D's accepted instance data of the
  project, one unit per statement (K-9), frozen like a source scope so it goes by reference
  whatever its size (`frozen_scopes/service.py`), with each result read; `@2` only that on
  the Thread's subject document version, its statements with their evidence there.
- `derived_records@1` → `text_units`: records of a complete set for the subject's document
  and the documents the items of another input come from, one `record` unit per document,
  frozen by reference (`frozen_scopes/records.py`); rendered after the step's other inputs
  (`records`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.public.corpus import CorpusDocumentsSelector, DerivedRecordsSelector
from dmw.content.public.process import (
    TERM_PROPERTIES_SCHEMA,
    AcceptedInstanceDataSelector,
    CompetencyQuestionsSelector,
    FewShotExamplesSelector,
    ItemValueSelector,
    LabelListSelector,
    OntologyTermsSelector,
    RankedExamples,
    ReferenceVocabulariesSelector,
    SegmentTypeScope,
    SelectorKind,
    SourceScopeSelector,
    SourceVersionSelector,
    SubjectTextSelector,
    TermProperties,
    ValueKind,
    artifact_content_as,
)
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentPath, SegmentRef
from dmw.threads.preparation.few_shot_examples import FewShotExampleReader, example_units
from dmw.threads.preparation.rendering import filtered_terms, text_unit
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.step_catalogue.catalogue import SELECTORS

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.corpus import Segment
    from dmw.content.public.process import Selector
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import SegmentStep
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.frozen_scopes.service import SourceInputs
    from dmw.threads.preparation.selector_reads import Subject


@dataclass(frozen=True, slots=True)
class RenderedValue:
    kind: ValueKind
    value: JsonValue
    references_read: tuple[str, ...]


@final
class SelectorValueReader:
    __slots__ = ("_content", "_examples", "_source_inputs")

    def __init__(self, content: ContentModule, source_inputs: SourceInputs | None = None) -> None:
        self._content = content
        self._examples = FewShotExampleReader(content)
        self._source_inputs = source_inputs

    async def render(  # noqa: PLR0911, PLR0912 - one case per selector kind
        self,
        selector: Selector,
        bindings: ThreadBindings,
        subject: Subject | None,
        *,
        project_id: ProjectId,
    ) -> RenderedValue:
        entry = SELECTORS.get((SelectorKind(selector.kind), selector.version))
        kind = entry.value_kind if entry is not None else None
        if kind is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                f"Selector '{selector.kind}' version {selector.version} renders no value.",
                details={"selector_kind": selector.kind, "selector_version": selector.version},
            )
        version = CollectionVersionRef.parse(bindings.content_version)
        match selector:
            case SourceScopeSelector() | SourceVersionSelector():
                return await self._frozen(kind, selector, bindings)
            case CorpusDocumentsSelector():
                return await self._corpus_documents(kind, selector, bindings)
            case SubjectTextSelector():
                if selector.scope == "selection" and subject is not None:
                    entries = await SelectorReader(self._content).selection(bindings)
                    return RenderedValue(
                        ValueKind.TEXT_UNITS,
                        [text_unit(entry.reference, entry.text) for entry in entries],
                        tuple(entry.reference for entry in entries),
                    )
                return _text_units(selector, subject)
            case LabelListSelector():
                item = await self._content.process_items.item_value(version, selector.label_list)
                if item.kind is not ProjectItemKind.LABEL_LIST:
                    raise _wrong_item(ProjectItemKind.LABEL_LIST)
                return RenderedValue(kind, item.model_dump(mode="json"), (str(item.ref),))
            case ItemValueSelector():
                item = await self._content.process_items.item_value(version, selector.item)
                return RenderedValue(kind, item.model_dump(mode="json"), (str(item.ref),))
            case OntologyTermsSelector():
                return await self._term_cards(version, selector, subject)
            case AcceptedInstanceDataSelector():
                return await self._accepted_instance_data(
                    kind, selector, bindings, subject, project_id
                )
            case ReferenceVocabulariesSelector():
                return await self._reference_vocabularies(kind, bindings)
            case DerivedRecordsSelector():
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "Derived records are read for a tool step's other inputs only.",
                    details={"selector_kind": selector.kind},
                )
            case CompetencyQuestionsSelector():
                questions = await SelectorReader(self._content).questions(version, selector)
                return RenderedValue(
                    kind,
                    [text_unit(reference, content.question) for reference, content in questions],
                    tuple(reference for reference, _ in questions),
                )
            case FewShotExamplesSelector(examples=RankedExamples()):
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "A ranking feeds few-shot examples to agent steps only.",
                    details={"selector_kind": selector.kind},
                )
            case FewShotExamplesSelector():
                examples = await self._examples.examples(version, selector, None)
                return RenderedValue(
                    kind,
                    example_units(examples),
                    tuple(str(example.reference) for example in examples),
                )
            case _:
                raise DmwError(ErrorCode.DEFINITION_INVALID, "This selector renders no value.")

    async def records(
        self,
        selector: DerivedRecordsSelector,
        bindings: ThreadBindings,
        subject: Subject | None,
        items: JsonValue,
    ) -> RenderedValue:
        """The derived records the subject's document and the items of `items` read,
        frozen by reference (`derived_records@1`). `items` is the step's input
        `documents_of` as the step rendered it: `item_refs`, `text_units`, or a frozen scope
        of them; `None` when that input has no value."""
        if self._source_inputs is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Source input delivery is unavailable.")
        references = await self._source_inputs.unit_references(items)
        frozen, read = await self._source_inputs.freeze_records(
            selector.record_kind,
            references,
            subject.document_reference if subject is not None else None,
            bindings,
        )
        return RenderedValue(ValueKind.TEXT_UNITS, frozen.model_dump(mode="json"), read)

    async def _accepted_instance_data(
        self,
        kind: ValueKind,
        selector: AcceptedInstanceDataSelector,
        bindings: ThreadBindings,
        subject: Subject | None,
        project_id: ProjectId,
    ) -> RenderedValue:
        """Module D's accepted statements, frozen: by reference, whatever their size."""
        if self._source_inputs is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Source input delivery is unavailable.")
        if selector.version == 1:
            frozen, results = await self._source_inputs.freeze_accepted(project_id, None, bindings)
            return RenderedValue(kind, frozen.model_dump(mode="json"), results)
        if subject is None:
            raise _no_subject()
        document = subject.document_reference
        frozen, results = await self._source_inputs.freeze_accepted(project_id, document, bindings)
        return RenderedValue(kind, frozen.model_dump(mode="json"), (str(document), *results))

    async def _corpus_documents(
        self, kind: ValueKind, selector: CorpusDocumentsSelector, bindings: ThreadBindings
    ) -> RenderedValue:
        """The bound corpus version as its document files, frozen by reference (F162)."""
        if self._source_inputs is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Source input delivery is unavailable.")
        frozen = await self._source_inputs.freeze_documents(selector, bindings)
        read = (
            bindings.content_version,
            *((bindings.corpus_version,) if bindings.corpus_version else ()),
        )
        return RenderedValue(kind, frozen.model_dump(mode="json"), read)

    async def _reference_vocabularies(
        self, kind: ValueKind, bindings: ThreadBindings
    ) -> RenderedValue:
        """The bound reference vocabularies, frozen: by reference, whatever their size."""
        if self._source_inputs is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Source input delivery is unavailable.")
        frozen, references = await self._source_inputs.freeze_vocabularies(bindings)
        return RenderedValue(kind, frozen.model_dump(mode="json"), references)

    async def _frozen(
        self,
        kind: ValueKind,
        selector: SourceScopeSelector | SourceVersionSelector,
        bindings: ThreadBindings,
    ) -> RenderedValue:
        """A source scope or version, frozen so the connector reads exactly it (P-6)."""
        if self._source_inputs is None:
            raise DmwError(ErrorCode.DEFINITION_INVALID, "Source input delivery is unavailable.")
        if isinstance(selector, SourceScopeSelector):
            frozen = await self._source_inputs.freeze(selector, bindings)
            references = (bindings.content_version,) + (
                (bindings.corpus_version,) if bindings.corpus_version else ()
            )
            return RenderedValue(kind, frozen.model_dump(mode="json"), references)
        if bindings.source_version is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "The step reads the Thread's source version, but the Thread binds none.",
                details={"selector_kind": selector.kind},
            )
        version = await self._source_inputs.freeze_version(
            CollectionVersionRef.parse(bindings.source_version), selector.paths
        )
        return RenderedValue(kind, version.model_dump(mode="json"), (bindings.source_version,))

    async def _term_cards(
        self,
        version: CollectionVersionRef,
        selector: OntologyTermsSelector,
        subject: Subject | None,
    ) -> RenderedValue:
        process_items = self._content.process_items
        modules = [
            (
                await process_items.resolve_item(version, module, ProjectItemKind.ONTOLOGY_MODULE)
            ).item_id
            for module in selector.modules
        ]
        listing = await self._content.ontology.terms(
            version, term_kinds=frozenset(selector.term_kinds), modules=modules or None
        )
        terms = filtered_terms(
            listing.terms, selector.filter, subject.text if subject is not None else None
        )
        properties, properties_read = await self._annotation_properties(version, selector)
        cards = await self._content.ontology.term_cards_of_terms(
            version, terms, annotation_properties=properties, modules=modules or None
        )
        references = (
            str(version),
            *(str(module.reference) for module in listing.modules),
            *properties_read,
        )
        return RenderedValue(ValueKind.TERM_CARDS, list(cards), references)

    async def _annotation_properties(
        self, version: CollectionVersionRef, selector: OntologyTermsSelector
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The selector's own annotation properties, then those of the artifact it names;
        and the artifact version read, if any."""
        if selector.annotation_properties_from is None:
            return selector.annotation_properties, ()
        process_items = self._content.process_items
        reference = await process_items.resolve_item(
            version, selector.annotation_properties_from, ProjectItemKind.ARTIFACT
        )
        bound = artifact_content_as(
            await process_items.open_artifact(reference), TERM_PROPERTIES_SCHEMA, TermProperties
        )
        return (*selector.annotation_properties, *bound.properties), (str(reference),)


def _text_units(selector: SubjectTextSelector, subject: Subject | None) -> RenderedValue:
    if subject is None:
        raise _no_subject()
    if isinstance(selector.scope, SegmentTypeScope):
        found = segments_of_type(subject.segment, subject.path, selector.scope.segment_type)
        units = [
            text_unit(
                str(
                    SegmentRef(document=subject.document_reference, segment_path=SegmentPath(path))
                ),
                subject.document.text_of(segment),
            )
            for segment, path in found
        ]
    else:
        units = [text_unit(subject.reference, subject.text)]
    return RenderedValue(ValueKind.TEXT_UNITS, units, (subject.reference,))


def segments_of_type(
    segment: Segment, path: tuple[SegmentStep, ...], segment_type: str
) -> list[tuple[Segment, tuple[SegmentStep, ...]]]:
    found: list[tuple[Segment, tuple[SegmentStep, ...]]] = []
    if path and segment.segment_type == segment_type:
        found.append((segment, path))
    for child in segment.children:
        child_path = (*path, child.step)
        found.extend(segments_of_type(child, child_path, segment_type))
    return found


def _no_subject() -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "The step reads the Thread's subject, but the Thread binds none.",
        details={"resource_kind": "subject"},
    )


def _wrong_item(kind: ProjectItemKind) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"The selector names no {kind.value.replace('_', ' ')}.",
        details={"resource_kind": "item", "item_kind": kind.value},
    )
