"""Which occurrence of its quote each mark or evidence span names in its segment (F105, E2),
as the agent names it when it submits it, so a talk's changes and draft keep two marks of the
same words apart (`review_changes`, `instance_data_draft_lines`).

Pure but for reading the exact document versions the spans anchor to.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.refs import SegmentRef, VersionRef
from dmw.threads.domain.quote_occurrences import occurrence_at
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet
from dmw.threads.preparation.review_changes import span_of

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocument
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.preparation.review_changes import Span


async def span_occurrences(
    content: ContentModule, *outputs: StructuredOutput | None
) -> dict[Span, int]:
    """Each mark's or span's quote occurrence in its segment, read from the exact document
    versions they anchor to."""
    documents: dict[VersionRef, CorpusDocument] = {}
    found: dict[Span, int] = {}
    for span, quote in (pair for output in outputs for pair in _quoted_spans(output)):
        segment_ref = SegmentRef.parse(span[0])
        if segment_ref.document not in documents:
            opened = await content.corpora.open_document(segment_ref.document)
            documents[segment_ref.document] = opened.document
        document = documents[segment_ref.document]
        segment = document.root_segment.descendant(segment_ref.segment_path)
        if segment is None:
            continue
        occurrence = occurrence_at(document.text_of(segment), quote, span[1] - segment.start)
        if occurrence is not None:
            found[span] = occurrence
    return found


def _quoted_spans(output: StructuredOutput | None) -> list[tuple[Span, str]]:
    """An output's annotation marks or instance-data evidence, each with its quote."""
    if isinstance(output, AnnotationSet):
        return [(span_of(annotation), annotation.quote) for annotation in output.annotations]
    if isinstance(output, InstanceDataSet):
        return [
            ((span.segment, span.start, span.end), span.quote)
            for statement in output.statements
            for span in statement.evidence
        ]
    return []
