"""What a review changed in an agent's output, as text for the agent (F105). Pure and
deterministic: the talk's input is rendered from recorded outputs, never summarised by a
model (processes.md E-3), so the same review always gives the same text.

Annotations are compared mark by mark, a mark being a span (segment, start, end) with its
label, since one span may carry several labels: a mark only the reviewer has was added, one
only the agent has was removed, and one both have with another note was changed; a new
label is a removed and an added mark. Each mark names its quote's occurrence in its segment,
as the agent's `submit_annotations` names it, so two marks of the same words stay apart.
Instance data is compared by statement (its triples). Any other output is shown whole, as
the prompt renderer shows outputs (`rendering.structured_output_text`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.refs import SegmentRef
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet
from dmw.threads.preparation.rendering import structured_output_text

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.threads.domain.turn_entries import Annotation, InstanceStatement, StructuredOutput

UNCHANGED: Final = "None: the reviewer kept your result as it was."

type Span = tuple[str, int, int]
"""(segment reference, start, end) of a mark."""
type _Mark = tuple[str, int, int, str]


def review_changes(
    original: StructuredOutput | None,
    reviewed: StructuredOutput | None,
    occurrences: Mapping[Span, int],
) -> str:
    """The changes from `original`, the agent's output, to `reviewed`, the reviewer's; a
    `reviewed` of `None` changed nothing. `occurrences`: each mark's quote occurrence in its
    segment, by span."""
    if reviewed is None or reviewed == original:
        return UNCHANGED
    if isinstance(original, AnnotationSet) and isinstance(reviewed, AnnotationSet):
        lines = _annotation_changes(
            original.annotations, reviewed.annotations, reviewed.document, occurrences
        )
    elif isinstance(original, InstanceDataSet) and isinstance(reviewed, InstanceDataSet):
        lines = _statement_changes(original.statements, reviewed.statements)
    else:
        return f"The reviewer's result, in full:\n{structured_output_text(reviewed)}"
    return "\n".join(lines) if lines else UNCHANGED


def span_of(annotation: Annotation) -> Span:
    return (annotation.segment, annotation.start, annotation.end)


def _annotation_changes(
    original: Iterable[Annotation],
    reviewed: Iterable[Annotation],
    document: str,
    occurrences: Mapping[Span, int],
) -> list[str]:
    before = {_mark(annotation): annotation for annotation in original}
    after = {_mark(annotation): annotation for annotation in reviewed}

    def line(annotation: Annotation) -> str:
        return _annotation(annotation, document, occurrences.get(span_of(annotation)))

    lines = [f"- removed: {line(before[mark])}" for mark in sorted(before.keys() - after)]
    lines.extend(f"- added: {line(after[mark])}" for mark in sorted(after.keys() - before))
    lines.extend(
        f"- changed note: {line(after[mark])}"
        for mark in sorted(before.keys() & after.keys())
        if before[mark].note != after[mark].note
    )
    return lines


def _statement_changes(
    original: Iterable[InstanceStatement], reviewed: Iterable[InstanceStatement]
) -> list[str]:
    before = {statement.triples: statement for statement in original}
    after = {statement.triples: statement for statement in reviewed}
    lines = [f"- removed: {_statement(before[key])}" for key in sorted(before.keys() - after)]
    lines.extend(f"- added: {_statement(after[key])}" for key in sorted(after.keys() - before))
    lines.extend(
        f"- changed note: {_statement(after[key])}"
        for key in sorted(before.keys() & after.keys())
        if before[key].note != after[key].note
    )
    return lines


def _mark(annotation: Annotation) -> _Mark:
    return (*span_of(annotation), annotation.label)


def _annotation(annotation: Annotation, document: str, occurrence: int | None) -> str:
    """Its segment by path, as the agent's prompt numbers them, or by full reference when it
    is in another document of a selection (W-15)."""
    segment = SegmentRef.parse(annotation.segment)
    where = str(segment.segment_path) if str(segment.document) == document else str(segment)
    which = f", occurrence {occurrence}" if occurrence is not None else ""
    note = f" ({annotation.note})" if annotation.note else ""
    return f'[{where}] "{annotation.quote}"{which} → {annotation.label}{note}'


def _statement(statement: InstanceStatement) -> str:
    evidence = "; ".join(f'"{span.quote}"' for span in statement.evidence)
    note = f" ({statement.note})" if statement.note else ""
    return f"{' '.join(statement.triples)} evidence: {evidence}{note}"
