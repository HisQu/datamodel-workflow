"""Admit human structured output through the agent's model and source checks (T-8).

The reviewed value freezes the model and allowed document versions, including a
carried revision supplied as a correction base. No latest-version lookup is used.
A person gives offsets where an agent gives an occurrence: the offsets pick the
occurrence, and the agent's anchoring checks it, so each span is reported once.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, VersionRef
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet, ToolValueOutput
from dmw.threads.services.output_checks.annotations import AnnotationDraft, anchor_annotations
from dmw.threads.services.output_checks.instance_data_submission import model_problems
from dmw.threads.services.output_checks.selection_anchoring import SelectionAnchors

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import Annotation, InstanceEvidence, StructuredOutput
    from dmw.threads.services.output_checks.span_anchoring import AnchoredSpan

_MISPLACED: Final = "The quote does not occur at the supplied offsets in the segment."


async def check_human_output(
    content: ContentModule,
    request: HumanStepRequestedPayload,
    result: StructuredOutput,
    *,
    maximum_items: int,
) -> StructuredOutput:
    """The checked result; `maximum_items` bounds statements or annotations as it does
    an agent's submission. It names only versions the step's `request` showed, compared
    before any is opened, so any other version gets that one refusal."""
    if not isinstance(result, InstanceDataSet | AnnotationSet):
        return result
    if unasked := reviewed_result_problems(request, result):
        raise _invalid([{"index": None, "reason": reason} for reason in unasked])
    if isinstance(result, InstanceDataSet) and not 1 <= len(result.statements) <= maximum_items:
        raise _invalid([{"index": None, "reason": f"Between 1 and {maximum_items} statements."}])
    if isinstance(result, AnnotationSet) and len(result.annotations) > maximum_items:
        raise _invalid([{"index": None, "reason": f"At most {maximum_items} annotations."}])
    sources = await _sources(content, result)
    problems: list[JsonValue] = []
    if isinstance(result, InstanceDataSet):
        for index, statement in enumerate(result.statements):
            for span in statement.evidence:
                anchored = _anchored_evidence(sources, span)
                reason = anchored if isinstance(anchored, str) else _misplaced(span, anchored)
                if reason is not None:
                    problems.append({"index": index, "reason": f"Evidence: {reason}"})
        checked = await content.instance_data.check(
            CollectionVersionRef.parse(result.model),
            prefixes="",
            statements=["\n".join(statement.triples) for statement in result.statements],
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
        problems.extend(await _annotation_problems(content, sources, result))
    if problems:
        raise _invalid(problems)
    return result


def reviewed_result_problems(
    request: HumanStepRequestedPayload, result: StructuredOutput | None
) -> list[str]:
    """What keeps `result` from confirming or editing the result `request` shows: a tool's
    value is confirmed as it is; an edit keeps the kind and versions, or the change set,
    whose head a saved edit moves. Opens nothing."""
    problems: list[str] = []
    reviewed_input = request.reviewed_input()
    reviewed = reviewed_input.value if reviewed_input is not None else None
    if result is None:
        problems.append("A review answer confirms or edits the reviewed result.")
    elif reviewed is None:
        problems.append("The review input has no structured result to confirm or edit.")
    elif isinstance(reviewed, ToolValueOutput):
        # A tool's value, such as a release request, is confirmed as it is; the step
        # that made it is where it changes.
        if (
            not isinstance(result, ToolValueOutput)
            or result.value_kind is not reviewed.value_kind
            or result.value != reviewed.value
            or result.digest != reviewed.digest
        ):
            problems.append("A reviewed value is confirmed as it is, not edited.")
    elif (
        result.output_kind != reviewed.output_kind
        or getattr(result, "document", None) != getattr(reviewed, "document", None)
        or getattr(result, "label_list", None) != getattr(reviewed, "label_list", None)
        or getattr(result, "model", None) != getattr(reviewed, "model", None)
        or getattr(result, "documents", None) != getattr(reviewed, "documents", None)
        or getattr(result, "change_set_id", None) != getattr(reviewed, "change_set_id", None)
        or getattr(result, "collection", None) != getattr(reviewed, "collection", None)
    ):
        problems.append("The edited result must keep the reviewed result's kind and versions.")
    return problems


async def annotation_set_problems(
    content: ContentModule, result: AnnotationSet
) -> Sequence[JsonValue]:
    """What keeps a recorded annotation set from fitting, as `{index, reason}` items: the
    checks a person's edit passes, so a check step and admission never disagree."""
    return await _annotation_problems(content, await _sources(content, result), result)


async def _sources(
    content: ContentModule, result: InstanceDataSet | AnnotationSet
) -> SelectionAnchors:
    """The result's documents at the exact versions it names, nothing else."""
    references = [VersionRef.parse(value) for value in result.documents or (result.document,)]
    return SelectionAnchors(
        VersionRef.parse(result.document),
        {
            reference: (await content.corpora.open_document(reference)).document
            for reference in references
        },
        (),
        None,
    )


def _invalid(problems: Sequence[JsonValue]) -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The answer is invalid; nothing was recorded. Correct the listed items.",
        details={"problems": list(problems)},
    )


async def _annotation_problems(
    content: ContentModule, sources: SelectionAnchors, result: AnnotationSet
) -> Sequence[JsonValue]:
    """The agent's annotation checker reports labels, spans and duplicate marks; spans that
    only overlap pass, as in v1 (workflow-design-proposal.md 0.8 O2).
    The offsets are compared once every annotation anchored: only then
    do the anchored annotations line up with the person's by index."""
    labels = (
        await content.process_items.open_label_list(VersionRef.parse(result.label_list))
    ).label_keys()
    drafts: list[AnnotationDraft] = []
    for annotation in result.annotations:
        reference = SegmentRef.parse(annotation.segment)
        drafts.append(
            AnnotationDraft(
                segment_path=str(reference.segment_path),
                quote=annotation.quote,
                occurrence=_occurrence(sources, annotation),
                label=annotation.label,
                note=annotation.note,
                document=str(reference.document),
            )
        )
    anchored, problems = anchor_annotations(
        next(iter(sources.documents.values())),
        sources.default,
        drafts,
        labels,
        sources=sources,
    )
    if problems:
        return problems
    return [
        {"index": index, "reason": reason}
        for index, (annotation, span) in enumerate(zip(result.annotations, anchored, strict=True))
        if (reason := _misplaced(annotation, span)) is not None
    ]


def _anchored_evidence(sources: SelectionAnchors, span: InstanceEvidence) -> AnchoredSpan | str:
    reference = SegmentRef.parse(span.segment)
    return sources.anchor(
        document=str(reference.document),
        segment_path=str(reference.segment_path),
        quote=span.quote,
        occurrence=_occurrence(sources, span),
    )


def _occurrence(sources: SelectionAnchors, span: InstanceEvidence | Annotation) -> int:
    """The occurrence that starts at the span's offset, counting overlapping occurrences
    as anchoring does; else the last one before it. A source anchoring cannot open
    gets 1, and anchoring reports why."""
    reference = SegmentRef.parse(span.segment)
    document = sources.documents.get(reference.document)
    segment = None if document is None else document.root_segment.descendant(reference.segment_path)
    if document is None or segment is None:
        return 1
    text = document.text_of(segment)
    occurrence = 0
    position = text.find(span.quote)
    while 0 <= position <= span.start - segment.start:
        occurrence += 1
        position = text.find(span.quote, position + 1)
    return max(1, occurrence)


def _misplaced(
    span: InstanceEvidence | Annotation, anchored: AnchoredSpan | Annotation
) -> str | None:
    return None if (anchored.start, anchored.end) == (span.start, span.end) else _MISPLACED
