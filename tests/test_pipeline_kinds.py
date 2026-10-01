"""Kind contracts cover source fidelity, accounting and explicit acceptance."""

import pytest
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.generation.context import AnnotationDraft, AnnotationEntity
from datamodel_workflow.generation.stages.modelling import (
    AnnotationAccounting,
    PlanProposal,
    ProposedQuestion,
)
from datamodel_workflow.pipeline.kinds import annotate, plan, accept
from datamodel_workflow.pipeline.kinds.context import SourcesContext, GuidelinesContext
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.pipeline.models import HumanInput
from datamodel_workflow.pipeline.registry import StepFrame, StepServices


def bounded(function, arguments, *, kwargs=None, **options):
    return function(*arguments, **(kwargs or {}))


def frame(inputs=None, context=None, services=None):
    return StepFrame(inputs or {}, context or {}, services or StepServices(bounded))


def test_catalogue_contains_every_contract_kind_and_checks():
    assert set(REGISTRY.specs) == {
        "annotate",
        "cq",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
        "verify_abox",
        "ai_review",
        "extract",
        "map",
        "review",
        "edit",
        "decide",
        "accept",
    }
    assert all(spec.output.check is spec.check for spec in REGISTRY.specs.values())
    assert REGISTRY.get("map").output == REGISTRY.get("extract").output


@pytest.mark.asyncio
async def test_annotation_values_and_labels_match_exact_source():
    text = "Alice petitioned"
    document = document_reference(
        project_id="test", corpus_id="test", document_id="one", revision="r1", text=text
    )
    source = SourceDocument(
        source_id="one",
        document=document,
        text=text,
        segments=(
            segment_reference(
                document=document,
                segment_id="header",
                text=text,
                start=0,
                end=len(text),
            ),
        ),
    )
    context = {
        "sources": SourcesContext(documents=(source,), header_text=text).model_dump(
            mode="json"
        ),
        "guidelines": GuidelinesContext(allowed_labels=("Person",)).model_dump(
            mode="json"
        ),
    }
    bad = AnnotationDraft(
        header=(AnnotationEntity(type="Person", value="Bob"),), subentries=()
    )
    report = await annotate.check(bad, frame(context=context))
    assert not report.valid
    assert "missing_exact_span" in {issue.code for issue in report.issues}


@pytest.mark.asyncio
async def test_plan_accounts_for_every_annotation_once_with_reason():
    annotation = AnnotationDraft(
        header=(AnnotationEntity(type="Person", value="Alice"),), subentries=()
    )
    result = REGISTRY.codec("annotations").encode(
        "annotate", annotation, StageReport(valid=True)
    )
    question = ProposedQuestion(
        id="who", question="Who petitioned?", rationale="Identify petitioner"
    )
    proposal = PlanProposal(summary="Interpret petitioner", questions=(question,))
    bound = frame({"annotations": result})
    assert not (await plan.check(proposal, bound)).valid
    accounted = proposal.model_copy(
        update={
            "annotation_accounting": (
                AnnotationAccounting(
                    annotation_id="header.entity_1",
                    disposition="used",
                    reason="Petitioner",
                ),
            )
        }
    )
    assert (await plan.check(accounted, bound)).valid
    duplicate = accounted.model_copy(
        update={"annotation_accounting": accounted.annotation_accounting * 2}
    )
    assert not (await plan.check(duplicate, bound)).valid


@pytest.mark.asyncio
async def test_acceptance_cannot_fake_service_or_accept_invalid_result():
    proposal = PlanProposal(
        summary="Plan",
        questions=(
            ProposedQuestion(id="who", question="Who?", rationale="Identify actor"),
        ),
    )
    request = HumanInput(
        step_id="accept",
        actor_id="historian",
        reason="Reviewed",
        payload={"operation_id": "op"},
    )
    context = {"human": request.model_dump(mode="json")}
    target = REGISTRY.codec("plan").encode("plan", proposal, StageReport(valid=True))
    with pytest.raises(IntegrityViolation):
        await accept.produce(frame({"target": target}, context))
    invalid = target.model_copy(update={"report": StageReport(valid=False)})
    with pytest.raises(InvalidRequest) as rejected:
        await accept.produce(frame({"target": invalid}, context))
    assert rejected.value.code == "pipeline.accept_invalid"
