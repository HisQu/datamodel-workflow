"""What a review changed in an agent's output, and the output itself, as text for the agent
(F105). Pure and deterministic: the talk's input is rendered from recorded outputs, never
summarised by a model (processes.md E-3), so the same review always gives the same text.

Annotations are compared by span (segment, start, end): a span only the reviewer has was
added, one only the agent has was removed, and one both have with another label or note was
changed. Instance data is compared by statement (its triples). Any other output is shown
whole, as the reviewer left it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import readable_json_text
from dmw.kernel.refs import SegmentRef
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.threads.domain.turn_entries import Annotation, InstanceStatement, StructuredOutput

UNCHANGED: Final = "None: the reviewer kept your result as it was."

type _Span = tuple[str, int, int]


def review_changes(original: StructuredOutput | None, reviewed: StructuredOutput | None) -> str:
    """The changes from `original`, the agent's output, to `reviewed`, the reviewer's; a
    `reviewed` of `None` changed nothing."""
    if reviewed is None or reviewed == original:
        return UNCHANGED
    if isinstance(original, AnnotationSet) and isinstance(reviewed, AnnotationSet):
        lines = _annotation_changes(original.annotations, reviewed.annotations, reviewed.document)
    elif isinstance(original, InstanceDataSet) and isinstance(reviewed, InstanceDataSet):
        lines = _statement_changes(original.statements, reviewed.statements)
    else:
        return f"The reviewer's result, in full:\n{rendered_output(reviewed)}"
    return "\n".join(lines) if lines else UNCHANGED


def rendered_output(output: StructuredOutput | None) -> str:
    """A submitted result as the agent reads it back."""
    if output is None:
        return "(none submitted)"
    if isinstance(output, AnnotationSet):
        marks = (_annotation(annotation, output.document) for annotation in output.annotations)
        return "\n".join(marks) or "(none)"
    if isinstance(output, InstanceDataSet):
        return "\n".join(_statement(statement) for statement in output.statements) or "(none)"
    return readable_json_text(output.model_dump(mode="json"))


def _annotation_changes(
    original: Iterable[Annotation], reviewed: Iterable[Annotation], document: str
) -> list[str]:
    before = {_span(annotation): annotation for annotation in original}
    after = {_span(annotation): annotation for annotation in reviewed}
    lines = [
        f"- removed: {_annotation(before[span], document)}"
        for span in sorted(before.keys() - after)
    ]
    lines.extend(
        f"- added: {_annotation(after[span], document)}" for span in sorted(after.keys() - before)
    )
    for span in sorted(before.keys() & after.keys()):
        old, new = before[span], after[span]
        if old.label != new.label or old.note != new.note:
            lines.append(
                f"- changed: {_annotation(old, document)}\n  now: {_annotation(new, document)}"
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


def _span(annotation: Annotation) -> _Span:
    return (annotation.segment, annotation.start, annotation.end)


def _annotation(annotation: Annotation, document: str) -> str:
    """Its segment by path, as the agent's prompt numbers them; by full reference when it
    is in another document of a selection (W-15)."""
    segment = SegmentRef.parse(annotation.segment)
    where = str(segment.segment_path) if str(segment.document) == document else str(segment)
    note = f" ({annotation.note})" if annotation.note else ""
    return f'[{where}] "{annotation.quote}" -> {annotation.label}{note}'


def _statement(statement: InstanceStatement) -> str:
    evidence = "; ".join(f'"{span.quote}"' for span in statement.evidence)
    note = f" ({statement.note})" if statement.note else ""
    return f"{' '.join(statement.triples)} evidence: {evidence}{note}"
