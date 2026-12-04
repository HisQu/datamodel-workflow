"""Runs `builtin:check_annotations@1`, step 3 of Annotation mode (workflow-design-proposal.md
0.4): the annotation set its input holds, checked by the validator every submission passes
(`output_checks.human.annotation_set_problems`, W-6), as a `check_report`. It reads only, so
it is run again after a stop. Overlapping spans pass (0.8 O2, built provisionally, awaiting
acceptance)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import ValueKind
from dmw.kernel.checks import CheckStatus, FindingSeverity
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.turn_entries import AnnotationSet
from dmw.threads.preparation.rendering import annotation_lines
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_ANNOTATIONS_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.output_checks.human import annotation_set_problems

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload

_RESULT_KIND: Final = "annotations"
"""The report's one result: spans and labels together, as the validator checks them."""


async def annotation_check_outputs(
    content: ContentModule, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    checked = request.run.inputs.get(CHECKED_ANNOTATIONS_INPUT)
    if checked is None:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "check_annotations reads an annotation set from its input.",
            details={"input": CHECKED_ANNOTATIONS_INPUT},
        )
    report = await annotation_check_report(content, checked.value)
    return {
        CHECK_REPORT_OUTPUT: ToolValue(
            kind=ValueKind.CHECK_REPORT, value=report, digest=tool_value_digest(report)
        )
    }


async def annotation_check_report(content: ContentModule, value: JsonValue) -> JsonValue:
    """The set's check as a `check_report`: it passes when every annotation fits; each
    problem is a finding that names its span."""
    annotation_set = AnnotationSet.stored(value)
    findings = [
        _finding(annotation_set, problem)
        for problem in await annotation_set_problems(content, annotation_set)
    ]
    status = (CheckStatus.FAILED if findings else CheckStatus.PASSED).value
    count = len(annotation_set.annotations)
    return {
        "status": status,
        "document": annotation_set.document,
        "label_list": annotation_set.label_list,
        "annotation_count": count,
        "results": [
            {
                "check_id": _RESULT_KIND,
                "kind": _RESULT_KIND,
                "status": status,
                "title": "Spans and labels",
                "summary": (
                    f"{len(findings)} problem(s) in {count} annotation(s)."
                    if findings
                    else f"All {count} annotation(s) fit their source and label list."
                ),
                "cannot_run_reason": None,
                "finding_count": len(findings),
                "findings": findings,
                "rule_set": None,
            }
        ],
    }


def _finding(annotation_set: AnnotationSet, problem: JsonValue) -> JsonValue:
    """A validator problem, `{index, reason}`, as a finding on the span it names."""
    index = problem.get("index") if isinstance(problem, dict) else None
    reason = str(problem.get("reason", "")) if isinstance(problem, dict) else str(problem)
    annotations = annotation_set.annotations
    annotation = (
        annotations[index] if isinstance(index, int) and 0 <= index < len(annotations) else None
    )
    if annotation is None:
        message, focus = reason, None
    else:
        [line] = annotation_lines([annotation], notes=False)
        message, focus = f"{line.removeprefix('- ')}: {reason}", annotation.segment
    return {
        "message": message,
        "severity": FindingSeverity.VIOLATION.value,
        "focus": focus,
        "rule": None,
    }
