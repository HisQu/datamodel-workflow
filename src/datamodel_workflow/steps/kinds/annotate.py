"""Exact source annotations, using the established section parser and span check."""

from pydantic import BaseModel
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.annotation.parsing import (
    format_annotation_example,
    parse_annotation,
    validate_annotation,
)
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.core.text_references import segment_text
from datamodel_workflow.steps.registry import ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.kinds.context import GuidelinesContext, SourcesContext
from datamodel_workflow.steps.kinds.common import sources


def section_issues(text: SourcesContext) -> tuple[Issue, ...]:
    if len(text.documents) == 1:
        source = text.documents[0]
        sections = tuple(
            segment_text(segment, source.text) for segment in source.segments
        )
        if sections == (text.header_text, *text.subentry_texts):
            return ()
    return (
        Issue(
            code="pipeline.annotation_sections",
            location="sources",
            message="annotation sections must match the exact source segments",
        ),
    )


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    text = sources(frame)
    draft, issues = parse_annotation(raw, subentry_count=len(text.subentry_texts))
    checked, report = validate_annotation(
        draft,
        header_text=text.header_text,
        subentry_texts=text.subentry_texts,
        allowed_labels=frame.frozen("guidelines", GuidelinesContext).allowed_labels,
        parse_issues=(*issues, *section_issues(text)),
    )
    return checked, report.issues


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    text = sources(frame)
    _, report = validate_annotation(
        AnnotationDraft.model_validate(value),
        header_text=text.header_text,
        subentry_texts=text.subentry_texts,
        allowed_labels=frame.frozen("guidelines", GuidelinesContext).allowed_labels,
        parse_issues=section_issues(text),
    )
    return report


SPEC = StepSpec(
    "annotate",
    "ai",
    {},
    ("sources", "guidelines", "ontology", "policy", "instruction", "examples"),
    ResultCodec(
        "annotations",
        AnnotationDraft,
        "urn:dmw:Annotations",
        example_formatter=format_annotation_example,
    ),
    check,
    parse=parse,
)
