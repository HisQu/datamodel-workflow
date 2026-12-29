"""Reading what selectors name, at the Thread's exact bindings, and rendering it
(threads.md T-4 step 1 and 3; workflows.md W-4).

Floating `ItemSelector`s become `VersionRef`s at the bound content version; every
rendering names the exact references it read. Reads go through module B's public
services only, and read only what selectors name (NFR-10).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.public.corpus import CorpusDocumentsSelector, DerivedRecordsSelector
from dmw.content.public.process import (
    AcceptedInstanceDataSelector,
    CompetencyQuestionsSelector,
    EarlierResultsSelector,
    FewShotExamplesSelector,
    ItemValueSelector,
    LabelListSelector,
    OntologyTermRendering,
    OntologyTermsSelector,
    ReferenceVocabulariesSelector,
    SourceScopeSelector,
    SourceVersionSelector,
    SubjectRendering,
    SubjectTextSelector,
)
from dmw.content.public.project import CompetencyQuestionVersion, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef
from dmw.threads.preparation.few_shot_examples import (
    FewShotExampleReader,
    example_counts,
    example_levels,
)
from dmw.threads.preparation.rendering import (
    competency_question_levels,
    filtered_terms,
    item_text,
    label_list_levels,
    rendered_context,
    subject_text,
    term_card_levels,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocument, Segment
    from dmw.content.public.process import ItemSelector, Selector
    from dmw.content.public.project import CompetencyQuestionContent
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import SegmentStep
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.preparation.earlier_results import EarlierResults
    from dmw.threads.preparation.few_shot_examples import Ranking


@dataclass(frozen=True, slots=True)
class Subject:
    """The Thread's subject at its exact version."""

    reference: str
    document_reference: VersionRef
    document: CorpusDocument
    segment: Segment
    path: tuple[SegmentStep, ...]

    @property
    def text(self) -> str:
        return self.document.text_of(self.segment)


@dataclass(frozen=True, slots=True)
class RenderedSelector:
    levels: tuple[str, ...]
    """The text at each reduction level, level 0 first."""
    references_read: tuple[str, ...]
    resolved: VersionRef | None
    """For a label list selector: the version it resolved to."""
    kept: tuple[int, ...] | None = None
    """How many of `references_read`, in order, the text at each level holds, where a level
    drops some, as few-shot examples' do; `None` where every level holds them all."""
    exempt_characters: int = 0
    """Characters of each level that name, not carry, what was read (a selection's reference
    lines): the step's token budget doesn't measure them (`compaction.compact`)."""


@final
class SelectorReader:
    __slots__ = ("_content", "_earlier_results", "_examples")

    def __init__(
        self, content: ContentModule, earlier_results: EarlierResults | None = None
    ) -> None:
        self._earlier_results = earlier_results
        self._content = content
        self._examples = FewShotExampleReader(content)

    async def subject(self, bindings: ThreadBindings) -> Subject | None:
        if bindings.subject is None:
            return None
        if "#" in bindings.subject:
            segment_reference = SegmentRef.parse(bindings.subject)
            version = await self._content.corpora.open_document(segment_reference.document)
            segment = version.document.root_segment.descendant(segment_reference.segment_path)
            if segment is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "The Thread's subject segment does not exist in its document version.",
                    details={"resource_kind": "segment", "reference": bindings.subject},
                )
            return Subject(
                reference=bindings.subject,
                document_reference=version.reference,
                document=version.document,
                segment=segment,
                path=segment_reference.segment_path.steps,
            )
        version = await self._content.corpora.open_document(VersionRef.parse(bindings.subject))
        return Subject(
            reference=bindings.subject,
            document_reference=version.reference,
            document=version.document,
            segment=version.document.root_segment,
            path=(),
        )

    async def selection(self, bindings: ThreadBindings) -> tuple[Subject, ...]:
        entries: list[Subject] = []
        for reference in bindings.selection or ((bindings.subject,) if bindings.subject else ()):
            entry = await self.subject(bindings.model_copy(update={"subject": reference}))
            if entry is not None:
                entries.append(entry)
        return tuple(entries)

    async def render(  # noqa: PLR0911, PLR0913 - one return per selector kind; reads by keyword
        self,
        selector: Selector,
        bindings: ThreadBindings,
        subject: Subject | None,
        ranking: Ranking | None = None,
        *,
        project_id: ProjectId,
        reader: UserId,
    ) -> RenderedSelector:
        """`ranking`: the input a `few_shot_examples` selector's ranked source names;
        `project_id`: the reading Run's project, whose earlier results alone are read, for
        `reader`, the person the fill acts for."""
        content_version = CollectionVersionRef.parse(bindings.content_version)
        subject_text_or_none = subject.text if subject is not None else None
        match selector:
            case EarlierResultsSelector():
                if self._earlier_results is None:
                    raise DmwError(
                        ErrorCode.DEFINITION_INVALID, "Earlier-result reads are unavailable."
                    )
                text = await self._earlier_results.text(
                    bindings.context_outputs, project_id=project_id, reader=reader
                )
                return RenderedSelector((text,), bindings.context_outputs, None)
            case (
                SourceScopeSelector()
                | SourceVersionSelector()
                | AcceptedInstanceDataSelector()
                | ReferenceVocabulariesSelector()
                | DerivedRecordsSelector()
                | CorpusDocumentsSelector()
            ):
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    f"Selector '{selector.kind}' is a tool input; use a tool step to consume it.",
                )
            case SubjectTextSelector():
                if selector.scope == "selection" and subject is not None:
                    return selection_text(await self.selection(bindings), selector)
                if subject is None:
                    raise DmwError(
                        ErrorCode.RESOURCE_NOT_FOUND,
                        "The step reads the Thread's subject, but the Thread binds none.",
                        details={"resource_kind": "subject"},
                    )
                text = subject_text(subject.document, subject.segment, subject.path, selector)
                context = _context_reference(subject, selector)
                read = (subject.reference, *(() if context is None else (context,)))
                return RenderedSelector((text,), read, None)
            case LabelListSelector():
                reference = await self._resolve(
                    content_version, selector.label_list, ProjectItemKind.LABEL_LIST
                )
                labels = await self._content.process_items.open_label_list(reference)
                levels = label_list_levels(labels, selector, subject_text_or_none)
                return RenderedSelector(levels, (str(reference),), reference)
            case OntologyTermsSelector():
                return await self._terms(content_version, selector, subject_text_or_none)
            case CompetencyQuestionsSelector():
                return await self._questions(content_version, selector)
            case ItemValueSelector():
                item = await self._content.process_items.item_value(content_version, selector.item)
                return RenderedSelector((item_text(item),), (str(item.ref),), None)
            case FewShotExamplesSelector():
                examples = await self._examples.examples(content_version, selector, ranking)
                return RenderedSelector(
                    example_levels(examples, include_notes=selector.include_notes),
                    tuple(str(example.reference) for example in examples),
                    None,
                    example_counts(len(examples), include_notes=selector.include_notes),
                )

    async def _resolve(
        self, version: CollectionVersionRef, selector: ItemSelector, kind: ProjectItemKind
    ) -> VersionRef:
        return await self._content.process_items.resolve_item(version, selector, kind)

    async def _terms(
        self,
        version: CollectionVersionRef,
        selector: OntologyTermsSelector,
        subject: str | None,
    ) -> RenderedSelector:
        modules = [
            (await self._resolve(version, module, ProjectItemKind.ONTOLOGY_MODULE)).item_id
            for module in selector.modules
        ]
        listing = await self._content.ontology.terms(
            version, term_kinds=frozenset(selector.term_kinds), modules=modules or None
        )
        terms = filtered_terms(listing.terms, selector.filter, subject)
        levels = term_card_levels(terms)
        if selector.render is OntologyTermRendering.TURTLE and terms:
            sliced = await self._content.ontology.slice(
                version, [term.iri for term in terms], depth=0, modules=modules or None
            )
            levels = (sliced.content.turtle, *levels[1:])
        references = (str(version), *(str(module) for module in listing.modules_read))
        return RenderedSelector(levels, references, None)

    async def _questions(
        self, version: CollectionVersionRef, selector: CompetencyQuestionsSelector
    ) -> RenderedSelector:
        questions = await self.questions(version, selector)
        levels = competency_question_levels(questions, include_sparql=selector.include_sparql)
        return RenderedSelector(levels, tuple(reference for reference, _ in questions), None)

    async def questions(
        self, version: CollectionVersionRef, selector: CompetencyQuestionsSelector
    ) -> list[tuple[str, CompetencyQuestionContent]]:
        """The questions the selector names, each with its version, in listing order."""
        questions: list[tuple[str, CompetencyQuestionContent]] = []
        async for item in self._content.project_content.iter_items(version):
            if item.kind is not ProjectItemKind.COMPETENCY_QUESTION:
                continue
            opened = await self._content.project_content.open_item(item.reference)
            if not isinstance(opened, CompetencyQuestionVersion):
                continue
            if selector.tags and not set(selector.tags) & set(opened.content.tags):
                continue
            questions.append((str(item.reference), opened.content))
        return questions


def _context_reference(subject: Subject, selector: SubjectTextSelector) -> str | None:
    """The context `subject_text` renders before this subject, as the reference it reads."""
    context = rendered_context(subject.document, subject.path, selector)
    if context is None:
        return None
    return str(SegmentRef(document=subject.document_reference, segment_path=context))


def selection_text(entries: tuple[Subject, ...], selector: SubjectTextSelector) -> RenderedSelector:
    """Each entry under its heading, its segments numbered. Its document's reference stands on
    its own line, as an anchor names it, apart from the text and outside what the budget
    measures. A unit's context comes once, and not where the selection holds it as an entry."""
    numbered = selector.model_copy(update={"render": SubjectRendering.NUMBERED_SEGMENTS})
    lines = [f"Document: {entry.document_reference}\n" for entry in entries]
    selected = {
        str(SegmentRef.parse(entry.reference)) if entry.path else entry.reference
        for entry in entries
    }
    shown: list[str] = []
    blocks: list[str] = []
    for index, (entry, line) in enumerate(zip(entries, lines, strict=True), 1):
        context = _context_reference(entry, numbered)
        with_context = context is not None and context not in {*selected, *shown}
        if context is not None and with_context:
            shown.append(context)
        text = subject_text(
            entry.document, entry.segment, entry.path, numbered, with_context=with_context
        )
        blocks.append(f"## Entry {index} · {entry.document.key}\n{line}\n{text}")
    return RenderedSelector(
        ("\n\n".join(blocks),),
        (*(entry.reference for entry in entries), *shown),
        None,
        exempt_characters=sum(len(line) for line in lines),
    )
