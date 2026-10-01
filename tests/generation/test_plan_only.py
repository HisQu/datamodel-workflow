"""Plan completion retains its exact questions without granting model authority."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import (
    modelling_execution,
    modelling_instruction,
    modelling_reuse,
)
from datamodel_workflow.generation.limits import RunLimits

from datamodel_workflow.generation.execution import ProviderExecution

import json

import pytest
from gta.completion import CompletionService, MockAdapter

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.extraction.draft_bundle import candidate_from_modelling
from datamodel_workflow.generation.modelling import (
    PriorModellingProposal,
    SelectedCQs,
    prepare_modelling,
    renderable_modelling_stage_messages,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
    selected_artifact_proposal,
    selected_proposals,
)
from datamodel_workflow.generation.pipelines import terminal_artifact_stage_id
from datamodel_workflow.generation.stages.modelling import CQProposal, PlanProposal
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.validation.models import ValidationPolicy
from tests.support.extraction import (
    PROMPT as EXTRACTION_PROMPT,
    SOURCE as EXTRACTION_SOURCE,
)
from tests.support.modelling import SOURCE, modelling_inputs, plan_response
from tests.support.modelling_actions import completion_response
from tests.support.plan import plan_only_recipe


@pytest.mark.asyncio
async def test_plan_only_output_roundtrip_and_model_authority_denial() -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=plan_only_recipe(), source=SOURCE
    )
    preview = renderable_modelling_stage_messages(prepared)
    adapter = MockAdapter([completion_response(plan_response())])
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    saved = ModellingOutput.model_validate_json(output.model_dump_json())
    assert saved.kind == "plan" and saved.status == "proposed"
    assert saved.selected_artifact_stage_id == terminal_artifact_stage_id(
        prepared.prompt_yaml, "plan"
    )
    assert adapter.requests[0].messages == preview[0][2]
    assert len(adapter.requests) == 1 and len(saved.stages) == 1
    assert saved.stages[0].proposal_kind == "plan" and saved.stages[0].candidate is None
    expected = PlanProposal.model_validate_json(plan_response())
    assert selected_artifact_proposal(prepared, saved) == expected
    assert (
        not {
            "selected_cq_stage_id",
            "selected_plan_stage_id",
            "selected_model_stage_id",
        }
        & saved.model_dump().keys()
    )
    original = saved.model_dump_json()
    with pytest.raises(InvalidRequest) as failure:
        selected_proposals(prepared, saved)
    assert failure.value.code == ("modelling.model_output_required")
    with pytest.raises(InvalidRequest) as denied:
        candidate_from_modelling(
            prepared,
            saved,
            prompt_source=EXTRACTION_SOURCE,
            prompt_text=EXTRACTION_PROMPT,
            policy=ValidationPolicy(
                require_reviewed=False, require_shapes=True, scope="document"
            ),
            model_draft=ModellingDraftRef(
                model_thread_id="plan", draft_item_id="draft", draft_revision=1
            ),
        )
    assert denied.value.code == "extraction.draft.model_proposal_required"
    assert saved.model_dump_json() == original
    assert selected_artifact_proposal(prepared, saved) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        {"selected_artifact_stage_id": "other"},
        {"selected_model_stage_id": "invented"},
        {"input_sha256": "0" * 64},
        {"prompt_sha256": "0" * 64},
        {"kind": "tbox"},
    ],
)
async def test_independent_plan_selection_rejects_changed_identity(change) -> None:
    prepared = prepare_modelling(
        modelling_inputs(), prompt_yaml=plan_only_recipe(), source=SOURCE
    )
    adapter = MockAdapter([completion_response(plan_response())])
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    expected = selected_artifact_proposal(prepared, output)
    assert isinstance(expected, PlanProposal)
    original = output.model_dump_json()
    with pytest.raises(
        InvalidRequest if "kind" in change else IntegrityViolation
    ) as failure:
        selected_artifact_proposal(prepared, output.model_copy(update=change))
    assert failure.value.code == (
        "recipe.terminal_artifact_kind_mismatch"
        if "kind" in change
        else "integrity_violation"
    )
    assert output.model_dump_json() == original
    assert selected_artifact_proposal(prepared, output) == expected


@pytest.mark.asyncio
async def test_plan_correction_records_question_diff_and_exact_prior() -> None:
    plan = PlanProposal.model_validate_json(plan_response())
    prior = PriorModellingProposal(
        artifact_ref="thread/draft/1",
        artifact_kind="plan",
        artifact=plan,
    )
    prepared = prepare_modelling(
        modelling_inputs(
            instruction=modelling_instruction(
                prior_proposal=prior, correction="Ask which named people petitioned."
            )
        ),
        prompt_yaml=plan_only_recipe(),
        source=SOURCE,
    )
    rendered = str(renderable_modelling_stage_messages(prepared))
    assert "thread/draft/1" in rendered and "Who petitioned?" in rendered
    assert "Ask which named people petitioned." in rendered
    revised = json.loads(plan_response())
    revised["questions"][0]["question"] = "Which named people petitioned?"
    adapter = MockAdapter([completion_response(json.dumps(revised))])
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    assert [(change.kind, change.question_id) for change in output.cq_changes] == [
        ("revised", "q1")
    ]
    assert output.cq_changes[0].previous == plan.questions[0]
    assert (
        selected_artifact_proposal(prepared, output).questions[0].question
        == revised["questions"][0]["question"]
    )
    assert (
        prior.question_proposal == plan and prior.plan is None and prior.model is None
    )
    assert (
        "artifact_kind"
        not in PriorModellingProposal(artifact_ref="historical").model_dump()
    )


@pytest.mark.asyncio
async def test_terminal_plan_preserves_explicitly_selected_cq_questions() -> None:
    plan = PlanProposal.model_validate_json(plan_response())
    cqs = CQProposal(questions=plan.questions)
    selected = SelectedCQs(
        thread_id="questions",
        decision_item_id="decision",
        result_sha256=json_sha256(cqs.model_dump(mode="json")),
        proposal=cqs,
    )
    prepared = prepare_modelling(
        modelling_inputs(
            reuse=modelling_reuse(selected_cqs=selected),
            execution=modelling_execution(
                limits=RunLimits(
                    **{**modelling_execution().limits.model_dump(), "feedback_limit": 1}
                )
            ),
        ),
        prompt_yaml=plan_only_recipe(selected_cqs=True),
        source=SOURCE,
    )
    changed = json.loads(plan_response())
    changed["questions"][0]["question"] = "An unauthorized new question?"
    adapter = MockAdapter(
        [completion_response(json.dumps(changed)), completion_response(plan_response())]
    )
    output = encode_modelling_result(
        prepared,
        await run_modelling(
            prepared,
            execution=ProviderExecution(CompletionService(adapter)),
            bounded_executor=run_bounded,
        ),
    )
    assert len(adapter.requests) == 2
    assert output.stages[0].rounds[0].report.issues[0].code == "cq_questions_changed"
    assert (
        selected_artifact_proposal(prepared, output).questions
        == selected.proposal.questions
    )
