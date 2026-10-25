"""Admit human structured output through the agent's model and source checks (T-8).

The reviewed value freezes the model and allowed document versions, including a
carried revision supplied as a correction base. No latest-version lookup is used.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from dmw.threads.services.output_checks.annotations import anchor_annotations as _anchor
from dmw.threads.services.output_checks.instance_data_submission import model_problems
from dmw.threads.services.output_checks.selection_anchoring import SelectionAnchors
from dmw.threads.services.output_checks.span_anchoring import anchor_span

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocument
    from dmw.threads.domain.turn_entries import Annotation, InstanceEvidence, StructuredOutput


async def check_human_output(content: ContentModule, result: StructuredOutput) -> StructuredOutput:
    if not isinstance(result, InstanceDataSet | AnnotationSet):
        return result
    documents = {
        reference: (await content.corpora.open_document(VersionRef.parse(reference))).document
        for reference in result.documents or (result.document,)
    }
    problems: list[JsonValue] = []
    if isinstance(result, InstanceDataSet):
        if not result.statements:
            problems.append({"index": None, "reason": "At least one statement is required."})
        for index, statement in enumerate(result.statements):
            problems.extend(
                {"index": index, "reason": reason}
                for span in statement.evidence
                if isinstance(reason := _span_check(documents, span), str)
            )
        checked = await content.instance_data.check(
            CollectionVersionRef.parse(result.model),
            prefixes="",
            statements=["\n".join(statement.triples) for statement in result.statements],
        )
        if checked.report is not None and any(
            check.status is CheckStatus.CANNOT_RUN for check in checked.report.results
        ):
            # An engine that could not run says nothing about the answer: the person, or
            # the companion delivery sweep, tries again.
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The model checks could not run; nothing was recorded. Try again.",
            )
        problems.extend(model_problems(checked))
        result = result.model_copy(
            update={
                "statements": tuple(
                    statement.model_copy(update={"triples": triples})
                    for statement, triples in zip(
                        result.statements, checked.statements, strict=True
                    )
                )
            }
        )
    else:
        labels = (
            await content.process_items.open_label_list(VersionRef.parse(result.label_list))
        ).label_keys()
        drafts: list[AnnotationDraft] = []
        for index, annotation in enumerate(result.annotations):
            checked_span = _span_check(documents, annotation)
            if isinstance(checked_span, str):
                problems.append({"index": index, "reason": checked_span})
            reference = SegmentRef.parse(annotation.segment)
            drafts.append(
                AnnotationDraft(
                    segment_path=str(reference.segment_path),
                    quote=annotation.quote,
                    occurrence=checked_span if isinstance(checked_span, int) else 1,
                    label=annotation.label,
                    note=annotation.note,
                    document=str(reference.document),
                )
            )
        default = VersionRef.parse(result.document)
        sources = SelectionAnchors(
            default, {VersionRef.parse(key): value for key, value in documents.items()}, (), None
        )
        _, annotation_problems = _anchor(
            next(iter(documents.values())), default, drafts, labels, scope=None, sources=sources
        )
        problems.extend(annotation_problems)
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The answer is invalid; nothing was recorded. Correct the listed items.",
            details={"problems": problems},
        )
    return result


def _span_check(
    documents: dict[str, CorpusDocument], span: InstanceEvidence | Annotation
) -> int | str:
    reference = SegmentRef.parse(span.segment)
    document = documents.get(str(reference.document))
    if document is None:
        return "Evidence names a document outside the reviewed source versions."
    segment = document.root_segment.descendant(reference.segment_path)
    if segment is None:
        return "The document version has no segment at this path."
    # Recover the occurrence named by the human's offsets, then use the same
    # anchoring function as agent submissions. Count overlapping occurrences too.
    text = document.text_of(segment)
    position = -1
    occurrence = 0
    while position < span.start - segment.start:
        position = text.find(span.quote, position + 1)
        if position < 0:
            return "The quote does not occur at the supplied offsets in the segment."
        occurrence += 1
    anchored = anchor_span(
        document,
        reference.document,
        segment_path=str(reference.segment_path),
        quote=span.quote,
        occurrence=max(1, occurrence),
        scope=None,
    )
    if isinstance(anchored, str):
        return anchored
    if anchored.start != span.start or anchored.end != span.end:
        return "The quote does not match the supplied offsets in the segment."
    return max(1, occurrence)
