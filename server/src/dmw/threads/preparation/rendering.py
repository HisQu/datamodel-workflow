"""Selector rendering, version 1 of every kind: pure functions from values read at exact
versions to text (workflows.md W-4, invariant 3).

The same selector kind and version over the same content versions and subject always
renders the same text: a change here needs a new selector version. Each renderer returns
its reduction ladder, level 0 first; compaction picks a level (W-9).

- `subject_text`: the subject's text; `numbered_segments` prefixes each leaf segment with
  its path (`[subentry.2] …`) so the agent can cite it; version 2 puts a unit's context (a
  subentry's head, `Segment.context_of`) before it, which the agent may cite too. No
  reductions.
- `label_list`: one block per label; drops examples, then guidelines.
- `ontology_terms`: term cards (or Turtle); drops definitions, then all but IRI and label.
- `competency_questions`: a numbered list; drops SPARQL, then all but the first ones.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import (
    ExampleInclusion,
    ItemValue,
    OntologyTermFilter,
    SegmentTypeScope,
    SubjectRendering,
    ValueKind,
)
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import readable_json_text
from dmw.kernel.refs import SegmentPath, SegmentStep
from dmw.threads.domain.turn_entries import ChangeSetResult, InstanceDataSet, ToolValueOutput

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.public.corpus import CorpusDocument, Segment
    from dmw.content.public.process import LabelListContent, LabelListSelector, SubjectTextSelector
    from dmw.content.public.project import CompetencyQuestionContent, OntologyTerm
    from dmw.threads.domain.turn_entries import Annotation, StructuredOutput

SUBJECT_CONTEXT_VERSION: Final = 2
"""The first `subject_text` version that renders a unit after its context (#104)."""
QUESTIONS_KEPT_AT_LAST_LEVEL: Final = 20
TERM_CARD_LEVELS: Final = 3


def subject_text(
    document: CorpusDocument,
    subject_segment: Segment,
    subject_path: tuple[SegmentStep, ...],
    selector: SubjectTextSelector,
    *,
    with_context: bool = True,
) -> str:
    """The subject (the whole document, or one segment) as the selector renders it; from
    version 2, a unit (a subentry) after its context (its head, `rendered_context`) unless
    `with_context` is false, as a selection that shows that context already asks."""
    if isinstance(selector.scope, SegmentTypeScope):
        scoped = _segments_of_type(subject_segment, subject_path, selector.scope.segment_type)
    else:
        scoped = [(subject_segment, subject_path)]
    parts = [_render_segment(document, segment, path, selector.render) for segment, path in scoped]
    text = "\n\n".join(part for part in parts if part)
    if subject_path and selector.render is SubjectRendering.PLAIN and text:
        text = f"[{SegmentPath(subject_path)}] {text}"
    context = rendered_context(document, subject_path, selector) if with_context else None
    segment = document.root_segment.descendant(context) if context is not None else None
    if segment is None or not text:
        return text
    # The context's whole text on one line under its own path, whatever segments it holds, so
    # nothing of it (a petitioner's name) falls between its children.
    separator = "\n\n" if selector.render is SubjectRendering.PLAIN else "\n"
    return f"[{context}] {document.text_of(segment).strip()}{separator}{text}"


def rendered_context(
    document: CorpusDocument, subject_path: tuple[SegmentStep, ...], selector: SubjectTextSelector
) -> SegmentPath | None:
    """The context `subject_text` renders before a unit subject: from version 2, the segment
    that leads it (`Segment.context_of`); `None` for any other subject or version."""
    if not subject_path or selector.version < SUBJECT_CONTEXT_VERSION:
        return None
    return document.root_segment.context_of(SegmentPath(subject_path))


def _segments_of_type(
    segment: Segment, path: tuple[SegmentStep, ...], segment_type: str
) -> list[tuple[Segment, tuple[SegmentStep, ...]]]:
    if path and segment.segment_type == segment_type:
        return [(segment, path)]
    found: list[tuple[Segment, tuple[SegmentStep, ...]]] = []
    for child in segment.children:
        child_path = (*path, child.step)
        if child.segment_type == segment_type:
            found.append((child, child_path))
        else:
            found.extend(_segments_of_type(child, child_path, segment_type))
    return found


def numbered_document_text(document: CorpusDocument) -> str:
    """A whole document as the source writes it, each leaf segment after its path, as
    `numbered_segments` renders a subject."""
    return _render_segment(document, document.root_segment, (), SubjectRendering.NUMBERED_SEGMENTS)


def _render_segment(
    document: CorpusDocument,
    segment: Segment,
    path: tuple[SegmentStep, ...],
    rendering: SubjectRendering,
) -> str:
    if rendering is SubjectRendering.PLAIN:
        return document.text_of(segment)
    leaves = _leaves(segment, path)
    if not leaves:
        return document.text_of(segment)
    return "\n".join(
        f"[{SegmentPath(leaf_path)}] {document.text_of(leaf).strip()}" for leaf, leaf_path in leaves
    )


def _leaves(
    segment: Segment, path: tuple[SegmentStep, ...]
) -> list[tuple[Segment, tuple[SegmentStep, ...]]]:
    if not segment.children:
        return [(segment, path)] if path else []
    leaves: list[tuple[Segment, tuple[SegmentStep, ...]]] = []
    for child in segment.children:
        leaves.extend(_leaves(child, (*path, child.step)))
    return leaves


def label_list_levels(
    labels: LabelListContent, selector: LabelListSelector, subject: str | None
) -> tuple[str, ...]:
    """Level 0 as the selector asks; 1 without examples; 2 without guidelines."""
    folded_subject = subject.casefold() if subject is not None else ""

    def render(*, examples: bool, guidelines: bool) -> str:
        blocks: list[str] = []
        for label in labels.labels:
            lines = [f"- {label.key} ({label.name}): {label.description}".rstrip()]
            if guidelines and selector.include_guidelines and label.guidelines:
                lines.append(f"  Guidelines: {label.guidelines}")
            kept = _examples(label.examples, selector.include_examples, folded_subject)
            if examples and kept:
                lines.append(f"  Examples: {'; '.join(kept)}")
            blocks.append("\n".join(lines))
        return "\n".join(blocks)

    return (
        render(examples=True, guidelines=True),
        render(examples=False, guidelines=True),
        render(examples=False, guidelines=False),
    )


def _examples(
    examples: Sequence[str], inclusion: ExampleInclusion, folded_subject: str
) -> list[str]:
    match inclusion:
        case ExampleInclusion.ALL:
            return list(examples)
        case ExampleInclusion.NONE:
            return []
        case ExampleInclusion.MATCHING_SUBJECT:
            return [example for example in examples if example.casefold() in folded_subject]


def filtered_terms(
    terms: Sequence[OntologyTerm], term_filter: OntologyTermFilter, subject: str | None
) -> list[OntologyTerm]:
    if term_filter is OntologyTermFilter.ALL:
        return list(terms)
    folded_subject = subject.casefold() if subject is not None else ""
    return [
        term
        for term in terms
        if any(label.text.casefold() in folded_subject for label in term.labels)
    ]


def term_card_levels(terms: Sequence[OntologyTerm]) -> tuple[str, ...]:
    """Level 0 full cards; 1 without definitions; 2 IRI and labels only."""
    return tuple(
        "\n".join(_term_card(term, level) for term in terms) for level in range(TERM_CARD_LEVELS)
    )


def _term_card(term: OntologyTerm, level: int) -> str:
    labels = ", ".join(
        f'"{label.text}"@{label.language}' if label.language else f'"{label.text}"'
        for label in term.labels
    )
    lines = [f"- <{term.iri}> ({term.kind.value}) {labels}".rstrip()]
    if level == 0 and term.definition:
        lines.append(f"  Definition: {term.definition}")
    if level <= 1:
        for name, values in (
            ("Parents", term.parents),
            ("Domain", term.domain),
            ("Range", term.range),
        ):
            if values:
                lines.append(f"  {name}: {', '.join(f'<{value}>' for value in values)}")
    return "\n".join(lines)


def competency_question_levels(
    questions: Sequence[tuple[str, CompetencyQuestionContent]], *, include_sparql: bool
) -> tuple[str, ...]:
    """Each question with its reference; level 0 as asked, with SPARQL its query and what it
    must give; 1 without them; 2 only the first questions."""

    def render(selected: Sequence[tuple[str, CompetencyQuestionContent]], *, sparql: bool) -> str:
        lines: list[str] = []
        for index, (reference, question) in enumerate(selected, start=1):
            tags = f" (tags: {', '.join(question.tags)})" if question.tags else ""
            lines.append(f"{index}. {question.question} [{reference}]{tags}")
            if sparql and question.sparql:
                lines.append(f"   SPARQL: {question.sparql}")
                lines.append(f"   Expected: {_expected_text(question)}")
        return "\n".join(lines)

    return (
        render(questions, sparql=include_sparql),
        render(questions, sparql=False),
        render(questions[:QUESTIONS_KEPT_AT_LAST_LEVEL], sparql=False),
    )


def _expected_text(question: CompetencyQuestionContent) -> str:
    """What the question's check compares, on one line; without it the question is not
    checked (H-01)."""
    if question.expected_result is None:
        return "nothing yet, so the question is not checked"
    expected = question.expected_result.model_dump_json()
    if question.test_data is None:
        return expected
    return f"{expected} on test data {question.test_data}"


def text_unit(reference: str, text: str) -> JsonValue:
    """One `text_units` unit: a reference, its text and the text's SHA-256."""
    return {
        "unit": reference,
        "text": text,
        "text_sha256": sha256_digest(text.encode()),
        "source_map": [],
    }


def item_text(item: ItemValue) -> str:
    """An item as a prompt reads it (`item@1`): a Markdown artifact's Markdown, a prompt's
    or skill's text, otherwise its content as JSON."""
    content = item.content
    if isinstance(content, dict):
        for field in ("content", "text", "body", "turtle"):
            if isinstance(content.get(field), str):
                return str(content[field])
    return readable_json_text(content)


def structured_output_text(output: StructuredOutput) -> str:
    """An earlier step's structured output as a later prompt reads it."""
    if isinstance(output, ChangeSetResult):
        return f"Change set {output.change_set_id} at commit {output.head}."
    if isinstance(output, ToolValueOutput):
        if output.value_kind is ValueKind.TEXT_UNITS and isinstance(output.value, list):
            return "\n\n".join(
                f"[{unit['unit']}] {unit.get('text', '')}"
                if isinstance(unit.get("unit"), str)
                else str(unit.get("text", ""))
                for unit in output.value
                if isinstance(unit, dict)
            )
        if isinstance(output.value, str):
            return output.value
        return readable_json_text(output.value)
    if isinstance(output, InstanceDataSet):
        lines = [f"Instance data about document {output.document} against model {output.model}:"]
        for number, statement in enumerate(output.statements, start=1):
            lines.append(f"Statement {number}:")
            lines.extend(f"  {triple}" for triple in statement.triples)
            lines.extend(
                f'  evidence [{span.segment.partition("#")[2]}] "{span.quote}"'
                for span in statement.evidence
            )
        return "\n".join(lines)
    return "\n".join(
        (
            f"Annotations of document {output.document} with label list {output.label_list}:",
            *annotation_lines(output.annotations, notes=True),
        )
    )


def annotation_lines(annotations: Sequence[Annotation], *, notes: bool) -> list[str]:
    """One line per annotation, `- [segment path] "quote" → label`, with its note if asked."""
    lines: list[str] = []
    for annotation in annotations:
        path = annotation.segment.partition("#")[2]
        note = f" ({annotation.note})" if notes and annotation.note else ""
        lines.append(f'- [{path}] "{annotation.quote}" → {annotation.label}{note}')
    return lines
