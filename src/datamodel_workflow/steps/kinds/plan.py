"""Plans preserve bound questions and account for every supplied annotation."""

from pydantic import BaseModel
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.datamodel.design.proposals import (
    CQProposal,
    PlanProposal,
    parse_plan,
)
from datamodel_workflow.steps.registry import InputPort, ResultCodec, StepSpec
from datamodel_workflow.steps.models import StepFrame


def parse(raw: str, frame: StepFrame) -> tuple[BaseModel | None, tuple[Issue, ...]]:
    return parse_plan(raw)


def annotation_ids(draft: AnnotationDraft) -> tuple[str, ...]:
    sections = (
        ("header", draft.header),
        *((f"subentry_{i + 1}", entries) for i, entries in enumerate(draft.subentries)),
    )
    return tuple(
        f"{section}.entity_{i + 1}"
        for section, entries in sections
        for i, _ in enumerate(entries)
    )


def coverage_message(expected: tuple[str, ...], actual: tuple[str, ...]) -> str:
    """Name the exact IDs so a correction round can fix them."""
    parts = [
        "account for each annotation exactly once by its ID",
        f"expected: {', '.join(expected) or 'none'}",
    ]
    missing = [item for item in expected if item not in actual]
    unknown = sorted({item for item in actual if item not in expected})
    repeated = sorted({item for item in actual if actual.count(item) > 1})
    for label, items in (
        ("missing", missing),
        ("unknown", unknown),
        ("repeated", repeated),
    ):
        if items:
            parts.append(f"{label}: {', '.join(items)}")
    return "; ".join(parts)


async def check(value: BaseModel, frame: StepFrame) -> StageReport:
    plan = PlanProposal.model_validate(value)
    issues: list[Issue] = []
    if (
        "cqs" in frame.inputs
        and plan.questions != frame.value("cqs", CQProposal).questions
    ):
        issues.append(
            Issue(
                code="cq_questions_changed",
                location="questions",
                message="plan must preserve bound questions; revise them in a CQ step",
            )
        )
    if "annotations" in frame.inputs:
        expected = annotation_ids(frame.value("annotations", AnnotationDraft))
        accounts = plan.annotation_accounting
        actual = tuple(item.annotation_id for item in accounts)
        if len(actual) != len(set(actual)) or set(actual) != set(expected):
            issues.append(
                Issue(
                    code="plan.annotation_coverage",
                    location="annotation_accounting",
                    message=coverage_message(expected, actual),
                )
            )
        if any(not item.reason.strip() for item in accounts):
            issues.append(
                Issue(
                    code="plan.annotation_reason",
                    location="annotation_accounting",
                    message="each used or omitted annotation needs a reason",
                )
            )
    return StageReport(valid=not issues, issues=tuple(issues))


SPEC = StepSpec(
    "plan",
    "ai",
    {
        "annotations": InputPort(("annotations",)),
        "cqs": InputPort(("cqs",)),
        "prior_model": InputPort(("model",)),
    },
    ("sources", "ontology", "policy", "instruction", "examples", "guidelines"),
    ResultCodec("plan", PlanProposal, "urn:dmw:Plan"),
    check,
    parse=parse,
)
